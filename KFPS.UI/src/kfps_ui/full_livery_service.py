from __future__ import annotations

import os
import json
import time
from datetime import datetime
from pathlib import Path
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import psutil
from PySide6.QtCore import QObject, Property, QTimer, Qt, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from tools.livery import (
    PACKAGE_COMPILER_REVISION,
    compatibility_decision,
)
from tools.livery.vehicle_assets import (
    discover_fh6_game_folder,
)
from tools.livery.fh6_save_installer import FullLiveryInstallError, manifest_identity, validate_destination_snapshot

from .app_paths import AppPaths
from .experimental.full_livery.catalog import FullLiveryCatalog
from .experimental.full_livery.diagnostics import export_diagnostic_bundle
from .experimental.full_livery.feature_gate import FullLiveryFeatureGate
from .experimental.full_livery.paths import FullLiveryPaths
from .experimental.full_livery.protocol import write_json_atomic
from .experimental.full_livery.resource_policy import LiveryMemoryBudget
from .experimental.full_livery.selection import package_action, saved_action
from .experimental.full_livery.thumbnails import source_grid_row
from .experimental.full_livery.supervisor import (
    FullLiveryInspectorSupervisor,
    FullLiveryTaskSupervisor,
)
from .log_service import LogService
from .lifecycle import discard_queued_events
from .livery_library import LiveryLibraryFilter, source_details
from .models import DictListModel
from .qt_utils import safe_file_part
from .workspace_diagnostics import operation as diagnostic_operation, record
from .garage_index import log_body_launch


class FullLiveryService(QObject):
    changed = Signal()
    sourceSearchChanged = Signal()
    packageSearchChanged = Signal()
    installConfirmationReady = Signal()
    packageStudioModelReady = Signal(str, "QVariantMap", str)
    _resultReady = Signal(object)
    _meshResultReady = Signal(object)

    SOURCE_ROLES = (
        "title", "path", "carId", "modelCode", "placementCount",
        "modified", "detail", "hasHeader", "exportable", "privacyDetail",
        "thumbnailUrl", "searchText", "available",
    )
    PACKAGE_ROLES = (
        "title", "path", "carId", "modelCode", "placementCount", "portableMesh",
        "created", "detail", "available",
    )
    DECISION_ROLES = ("action", "item", "detail")

    def __init__(self, paths: AppPaths, log: LogService, supporter=None, demo: bool = False, parent=None, *, experiment_paths=None):
        super().__init__(parent)
        self._closed = False
        self.paths = paths
        self.log = log
        # Retained for compatibility with launchers from the supporter-gated prototype.
        del supporter
        self._experiment_paths = experiment_paths or FullLiveryPaths.for_app(paths)
        self._experiment_paths.ensure()
        try:
            app_version = (paths.app_root / "VERSION").read_text(encoding="utf-8").strip()
        except OSError:
            app_version = ""
        self._gate = FullLiveryFeatureGate.resolve(
            demo=demo,
            qualification_file=self._experiment_paths.qualification_file,
            app_version=app_version,
        )
        self._package_root = self._experiment_paths.package_root
        self._settings_file = self._experiment_paths.settings_file
        self._settings = self._load_settings()
        self._game_folder = self._resolve_initial_game_folder()
        if self._game_folder and self._settings.get("fh6_game_folder") != self._game_folder:
            self._settings["fh6_game_folder"] = self._game_folder
            self._save_settings()
        self._save_root = str(self._settings.get("fh6_save_root") or "")
        self._active = False
        self._package_preview_only = False
        self._resume_after_cancel = False
        self._running = False
        self._status = "Experimental · " + self._gate.stage.title()
        self._summary = self._gate.describe()
        self._package_add_error = ""
        self._open_package_error = ""
        self._install_confirmation = None
        self._install_confirmation_serial = 0
        self._install_task_destination = None
        self._selected_source = ""
        self._active_source_preview = ""
        self._active_source_fingerprint = ""
        self._source_fingerprints: dict[str, str] = {}
        self._source_privacy: dict[str, dict[str, Any]] = {}
        self._source_cars: list[dict[str, Any]] = [{"label": "All cars", "value": 0}]
        self._selected_package = str(self._settings.get("last_package") or "")
        self._browsed_package = ""
        self._package_details: dict[str, dict[str, Any]] = {}
        self._package_cars: list[dict[str, Any]] = [{"label": "All cars", "value": 0}]
        self._viewer_url = ""
        # Legacy High was 2x, now Standard. Never upgrade an old preference to 4x.
        self._viewer_quality = 2 if self._settings.get("viewer_vinyl_quality") == "high" else 1
        self._viewer_wheels_visible = self._settings.get("viewer_wheels_visible") is not False
        self._current_manifest: dict[str, Any] = {}
        self._garage_preview = None
        self._preview_evidence: dict[str, Any] = {}
        self._sources = DictListModel(self.SOURCE_ROLES, self)
        self._source_grid = LiveryLibraryFilter(self)
        self._source_grid.searchChanged.connect(self.sourceSearchChanged)
        self._source_grid.setSourceModel(self._sources)
        self._packages = DictListModel(self.PACKAGE_ROLES, self)
        self._package_grid = LiveryLibraryFilter(self)
        self._package_grid.setSortOrder("title")
        self._package_grid.searchChanged.connect(self.packageSearchChanged)
        self._package_grid.setSourceModel(self._packages)
        self._decisions = DictListModel(self.DECISION_ROLES, self)
        self._selection_serial = 0
        self._source_preview_serial = 0
        self._mesh_serial = 0
        self._model_launch = None
        self._model_decision = {}
        self._catalog = FullLiveryCatalog(
            self._experiment_paths.catalog_file,
            self._experiment_paths.quarantine,
        )
        self._tasks = FullLiveryTaskSupervisor(paths, self._experiment_paths, log, self)
        self._tasks.completed.connect(self._route_worker_result)
        self._tasks.stateChanged.connect(self._sync_task_state)
        self._tasks.progress.connect(self._viewer_preparation_progress)
        self._inspector = FullLiveryInspectorSupervisor(paths, self._experiment_paths, self)
        self._inspector.ready.connect(self._inspector_ready)
        self._inspector.failed.connect(self._inspector_failed)
        self._viewer_memory_timer = QTimer(self)
        self._viewer_memory_timer.setInterval(1000)
        self._viewer_memory_timer.timeout.connect(self._monitor_viewer_memory)
        self._viewer_memory_peak = 0
        self._viewer_ready = False
        self._viewer_started_at = 0.0
        self._viewer_pid = 0
        self._viewer_processes: dict[int, float] = {}
        self._viewer_stats: dict[str, Any] = {}
        self._gpu_memory_baselines: dict[int, int] = {}
        memory = psutil.virtual_memory()
        self._viewer_budget = LiveryMemoryBudget.for_memory(memory.total, memory.available)
        self._resultReady.connect(self._apply_result)
        self._meshResultReady.connect(self._apply_mesh_result)
        self._load_catalog_models()

    @Property(bool, notify=changed)
    def running(self):
        return self._running

    @Property(str, notify=changed)
    def status(self):
        return self._status

    @Property(str, notify=changed)
    def summary(self):
        destination = self._install_task_destination
        if destination and self._install_notice_current(destination["notice"]):
            return self._summary + "\n" + destination["label"]
        return self._summary

    @Property(str, notify=changed)
    def installDestinationDescription(self):
        return (self._install_confirmation or {}).get("description", "")

    @Property(bool, notify=changed)
    def installConfirmationCurrent(self):
        pending = self._install_confirmation
        return bool(pending and self._active and not self._running
                    and pending["context"] == self._install_context()
                    and Path(self._selected_package).is_file()
                    and self.selectedPackageInstallable)

    @Property(str, notify=changed)
    def packageAddError(self):
        return self._package_add_error

    @Property(QObject, constant=True)
    def sourceModel(self):
        return self._sources

    @Property(QObject, constant=True)
    def sourceGridModel(self):
        return self._source_grid

    @Slot(str)
    def setSourceSearch(self, text: str) -> None:
        self._source_grid.setSearch(str(text).strip())
        self.changed.emit()

    @Property(int, notify=changed)
    def sourceCount(self):
        return self._sources.rowCount()

    @Property(int, notify=changed)
    def visibleSourceCount(self):
        return self._source_grid.rowCount()

    @Property("QVariantList", notify=changed)
    def sourceCars(self):
        selected = self._source_grid.car_id
        if selected and not any(item["value"] == selected for item in self._source_cars):
            return [*self._source_cars, {"label": f"Car ID {selected} (not in current scan)", "value": selected}]
        return self._source_cars

    @Property(str, notify=sourceSearchChanged)
    def sourceSearch(self):
        return self._source_grid.search

    @Property(int, notify=changed)
    def sourceCarId(self):
        return self._source_grid.car_id

    @Property(str, notify=changed)
    def sourceAvailability(self):
        return self._source_grid.availability

    @Property(str, notify=changed)
    def sourceSort(self):
        return self._source_grid.sort_order

    @Slot(int)
    def setSourceCar(self, car_id: int) -> None:
        try:
            self._source_grid.setCarId(car_id)
        except ValueError:
            return
        self.changed.emit()

    @Slot(str)
    def setSourceAvailability(self, value: str) -> None:
        try:
            self._source_grid.setAvailability(value)
        except ValueError:
            return
        self.changed.emit()

    @Slot(str)
    def setSourceSort(self, value: str) -> None:
        try:
            self._source_grid.setSortOrder(value)
        except ValueError:
            return
        self.changed.emit()

    @Slot()
    def resetSourceFilters(self) -> None:
        self._source_grid.setSearch("")
        self._source_grid.setCarId(0)
        self._source_grid.setAvailability("all")
        self.changed.emit()

    @Property("QVariantMap", notify=changed)
    def sourceDetails(self):
        return source_details(self._source_privacy.get(self._selected_source))

    @Property("QVariantMap", notify=changed)
    def previewEvidence(self):
        return self._preview_evidence

    @Property("QVariantList", notify=changed)
    def sectionDetails(self):
        counts = (self._current_manifest.get("livery") or {}).get("section_counts")
        if not isinstance(counts, dict):
            return []
        return [{"name": str(name), "count": count} for name, count in counts.items()
                if type(count) is int and 0 <= count <= 2 ** 31 - 1][:32]

    @Property(QObject, constant=True)
    def packageModel(self):
        return self._packages

    @Property(QObject, constant=True)
    def packageGridModel(self):
        return self._package_grid

    @Property(int, notify=changed)
    def packageCount(self):
        return self._packages.rowCount()

    @Property(int, notify=changed)
    def visiblePackageCount(self):
        return self._package_grid.rowCount()

    @Property(str, notify=packageSearchChanged)
    def packageSearch(self):
        return self._package_grid.search

    @Property("QVariantList", notify=changed)
    def packageCars(self):
        selected = self._package_grid.car_id
        if selected and not any(item["value"] == selected for item in self._package_cars):
            return [*self._package_cars, {"label": f"Car ID {selected} (not in current index)", "value": selected}]
        return self._package_cars

    @Property(int, notify=changed)
    def packageCarId(self):
        return self._package_grid.car_id

    @Property(str, notify=changed)
    def packageSort(self):
        return self._package_grid.sort_order

    @Slot(str)
    def setPackageSearch(self, text: str) -> None:
        if not isinstance(text, str):
            return
        self._package_grid.setSearch(text.strip())
        self.changed.emit()

    @Slot(int)
    def setPackageCar(self, car_id: int) -> None:
        try:
            self._package_grid.setCarId(car_id)
        except ValueError:
            return
        self.changed.emit()

    @Slot(str)
    def setPackageSort(self, value: str) -> None:
        if value not in ("title", "car", "placements"):
            return
        self._package_grid.setSortOrder(value)
        self.changed.emit()

    @Slot()
    def resetPackageFilters(self) -> None:
        self._package_grid.setSearch("")
        self._package_grid.setCarId(0)
        self.changed.emit()

    @Property(str, notify=changed)
    def browsedPackage(self):
        return self._browsed_package

    @Property("QVariantMap", notify=changed)
    def packageDetails(self):
        return dict(self._package_details.get(self._browsed_package) or {})

    @Property(QObject, constant=True)
    def decisionModel(self):
        return self._decisions

    @Property(str, notify=changed)
    def selectedSource(self):
        return self._selected_source

    @Property(bool, notify=changed)
    def selectedSourceExportable(self):
        return bool((self._source_privacy.get(self._selected_source) or {}).get("exportable"))

    @Property("QVariantMap", notify=changed)
    def savedAction(self):
        result = saved_action(self._source_privacy.get(self._selected_source),
                              selected=bool(self._selected_source), can_export=self._gate.can_export)
        if result["action"] == "export" and not self._game_folder:
            return {**result, "needsGameFolder": True, "message":
                    "This is a saved-livery preview. Use Export Selected to link the FH6 game folder "
                    "for exact-car verification, then export the artwork and saved paint as a .kfpslivery."}
        return result

    @Property(str, notify=changed)
    def selectedSourcePrivacyMessage(self):
        return str((self._source_privacy.get(self._selected_source) or {}).get("privacyDetail") or "")

    @Property(str, notify=changed)
    def selectedPackage(self):
        return self._selected_package

    @Property(bool, notify=changed)
    def selectedPackageInstallable(self):
        return self._package_action()["action"] == "install"

    def _package_action(self):
        manifest = self._current_manifest
        return package_action(manifest, selected=bool(self._selected_package or self._browsed_package),
                              can_install=self._gate.can_install,
                              decision=compatibility_decision(manifest, "fh6") if manifest else {},
                              failure=self._open_package_error)

    @Property("QVariantMap", notify=changed)
    def packageAction(self):
        result = self._package_action()
        if result["action"] == "install" and not self._game_folder:
            return {"state": "no-model-source", "message": "Choose the FH6 game folder so Garage can check this exact car.",
                    "action": "choose-folder"}
        return result

    @Property(str, notify=changed)
    def viewerUrl(self):
        return self._viewer_url

    @Property(bool, notify=changed)
    def viewerReady(self):
        return self._viewer_ready

    @Property(bool, notify=changed)
    def hasGaragePreview(self):
        return self._garage_preview is not None

    @Property(int, notify=changed)
    def viewerQuality(self):
        return self._viewer_quality

    @Property(bool, notify=changed)
    def viewerWheelsVisible(self):
        return self._viewer_wheels_visible

    def _set_viewer_wheels_visible(self, visible: bool) -> None:
        if visible == self._viewer_wheels_visible:
            return
        self._viewer_wheels_visible = visible
        self._settings["viewer_wheels_visible"] = visible
        try:
            self._save_settings()
        except OSError as exc:
            self._summary = "Wheel visibility changed, but could not be saved for the next KFPS restart."
            self.log.append(f"{self._summary} {exc}")
        self.changed.emit()

    @Slot(int)
    def setViewerQuality(self, value: int) -> None:
        value = 2 if value == 2 else 1
        if value == self._viewer_quality:
            return
        self._viewer_quality = value
        self._settings["viewer_vinyl_quality"] = "high" if value == 2 else "standard"
        try:
            self._save_settings()
        except OSError as exc:
            self.log.append(f"Vinyl resolution changed for this session, but could not be saved: {exc}", "error")
        if self._active and self._selected_package and self._current_manifest:
            self._viewer_url = ""
            self._viewer_ready = False
            self._stop_viewer_memory_guard()
            self._inspector.stop()
            self._prepare_local_mesh(self._current_manifest, self._selected_package)
        self.changed.emit()

    @Property(str, notify=changed)
    def gameFolder(self):
        return self._game_folder

    @Property(str, notify=changed)
    def saveRoot(self):
        return self._save_root

    @Property(str, notify=changed)
    def packageFolder(self):
        return str(self._package_root)

    @Property(str, notify=changed)
    def selectedTitle(self):
        if self._garage_preview:
            return "Garage body build"
        return str((self._current_manifest.get("livery") or {}).get("title")
                   or (self._source_privacy.get(self._selected_source) or {}).get("title")
                   or "Select a livery")

    @Property(str, notify=changed)
    def selectedVehicle(self):
        if self._garage_preview:
            vehicle = self._garage_preview["identity"]
            return f"{vehicle['model_code']} | car ID {vehicle['car_id']}"
        if not self._current_manifest:
            source = self._source_privacy.get(self._selected_source) or {}
            return f"{source.get('modelCode') or 'Unresolved car'} | car ID {source.get('carId') or '?'}"
        vehicle = self._current_manifest.get("vehicle") or {}
        livery = self._current_manifest.get("livery") or {}
        code = vehicle.get("model_code") or "Unresolved model"
        return f"{code} · car ID {livery.get('target_car_id') or '?'}"

    @Property("QVariantMap", notify=changed)
    def previewCarIdentity(self):
        vehicle = (self._garage_preview or {}).get("identity") or self._current_manifest.get("vehicle") or {}
        return {"carId": vehicle.get("car_id") or self.sourceDetails["carId"],
                "modelCode": vehicle.get("model_code") or self.sourceDetails["modelCode"]}

    @Property(str, notify=changed)
    def selectedCounts(self):
        if self._garage_preview:
            return "Fitted body parts / No artwork included"
        if not self._current_manifest:
            count = int((self._source_privacy.get(self._selected_source) or {}).get("placementCount") or 0)
            return f"{count:,} placements"
        livery = self._current_manifest.get("livery") or {}
        logical = int(livery.get("logical_placement_count") or 0)
        decoded = int(livery.get("decoded_layer_count") or 0)
        return f"{logical:,} logical placements · {decoded:,} decoded layers"

    @Property(bool, notify=changed)
    def selectedHasPortableMesh(self):
        return bool((self._current_manifest.get("vehicle") or {}).get("portable_mesh"))

    @Property(str, notify=changed)
    def featureStage(self):
        return self._gate.stage

    @Property(bool, notify=changed)
    def featureEnabled(self):
        return self._gate.enabled

    @Property(bool, notify=changed)
    def featureStable(self):
        return self._gate.is_stable

    @Property(bool, notify=changed)
    def pageActive(self):
        return self._active

    def _load_settings(self) -> dict[str, Any]:
        return self._experiment_paths.load_settings()

    def _save_settings(self) -> None:
        self._experiment_paths.save_settings(self._settings)

    def _load_catalog_models(self) -> None:
        source_rows = self._catalog.source_rows()
        source_rows = [row for row in source_rows if row.get("_visible")]
        self._source_fingerprints = {
            str(row.get("path") or ""): str(row.get("_contentHash") or "")
            for row in source_rows
            if row.get("path")
        }
        source_rows = [
            {key: value for key, value in row.items() if not key.startswith("_")}
            for row in source_rows
        ]
        source_rows.sort(
            key=lambda row: (str(row.get("modified") or ""), str(row.get("title") or "").casefold()),
            reverse=True,
        )
        self._replace_source_rows(source_rows)
        self._replace_package_rows(self._cached_package_rows())

    def _cached_package_rows(self) -> list[dict[str, Any]]:
        rows = self._catalog.package_rows()
        if not isinstance(rows, (list, tuple)):
            return []

        def order(row):
            modified = row.get("mtimeNs")
            title = row.get("title")
            return (modified if type(modified) is int and modified >= 0 else 0,
                    title.casefold() if isinstance(title, str) else "")

        # Keep the legacy raw model order; the browser proxy sorts independently.
        return sorted((row for row in rows if isinstance(row, dict)), key=order, reverse=True)

    def _replace_source_rows(self, rows) -> None:
        # Thumbnail probes happen once per index refresh, never on selection/filter.
        grid_rows = [source_grid_row(row) for row in rows]
        self._source_privacy = {str(row["path"]): source_details(row)
                                for row in grid_rows if row.get("path")}
        cars = {}
        for row in self._source_privacy.values():
            car_id = row["carId"]
            if car_id:
                cars[car_id] = row["modelCode"] or "Unresolved car"
        self._source_cars = [{"label": "All cars", "value": 0}] + [
            {"label": f"{cars[car_id]} (ID {car_id})", "value": car_id}
            for car_id in sorted(cars)
        ]
        self._sources.replace_if_changed(grid_rows)

    def _replace_package_rows(self, rows) -> None:
        # Catalog metadata is display-only. Never parse packages to fill a row.
        grid_rows = []
        details = {}
        cars = {}
        available_paths = set()
        for row in rows if isinstance(rows, (list, tuple)) else ():
            if not isinstance(row, dict):
                continue
            path = row.get("path")
            if not isinstance(path, str) or not path or "\0" in path or path in details:
                continue
            fields = source_details(row)
            display = {key: fields[key] for key in ("title", "modelCode", "carId", "placementCount")}
            display.update(path=path,
                           created=row.get("created") if isinstance(row.get("created"), str) else "",
                           portableMesh=row.get("portableMesh") is True
                           or (type(row.get("portableMesh")) is int and row["portableMesh"] == 1))
            details[path] = display
            try:
                available = Path(path).is_file()
            except (OSError, ValueError):
                available = False
            if available:
                available_paths.add(path)
            grid_rows.append({**display, "detail": row.get("detail") if isinstance(row.get("detail"), str) else "",
                              "available": available})
            if display["carId"]:
                cars[display["carId"]] = display["modelCode"] or "Unresolved car"
        self._package_details = details
        self._package_cars = [{"label": "All cars", "value": 0}] + [
            {"label": f"{cars[car_id]} (ID {car_id})", "value": car_id}
            for car_id in sorted(cars)
        ]
        if self._browsed_package and self._browsed_package not in available_paths:
            removed = self._browsed_package
            self._browsed_package = ""
            if self._selected_package == removed:
                self.showSourceGrid()
        self._packages.replace_if_changed(grid_rows)

    def _available_package(self, path: Any) -> bool:
        if not isinstance(path, str) or path not in self._package_details:
            return False
        try:
            return Path(path).is_file()
        except (OSError, ValueError):
            return False

    @Slot()
    def _sync_task_state(self) -> None:
        running = self._tasks.running or bool(self._viewer_url and not self._viewer_ready)
        if running != self._running:
            self._running = running
            self.changed.emit()

    @Slot(object)
    def _viewer_preparation_progress(self, event: dict) -> None:
        if self._garage_preview:
            if (self._active and event.get("request_serial") == self._mesh_serial
                    and event.get("garage_fingerprint") == self._garage_preview.get("fingerprint",
                        (self._garage_preview["snapshot"] or {}).get("fingerprint"))):
                self._status = str(event.get("message") or "Preparing Garage build")
                self.changed.emit()
            return
        if (self._active and event.get("package_path") == self._selected_package
                and event.get("request_serial") == self._mesh_serial):
            self._status = str(event.get("message") or "Preparing preview")
            self.changed.emit()

    @Slot()
    def activate(self):
        if self._closed or self._active:
            return
        self._active = True
        self._load_catalog_models()
        if not self._gate.enabled:
            self._status = "Full Liveries disabled"
            self._summary = self._gate.describe()
            self.changed.emit()
            return
        if self._tasks.running:
            self._resume_after_cancel = True
            self._running = True
            self._status = "Finishing previous livery cleanup"
            self._summary = "KFPS is releasing the previous experimental worker before reopening the workspace."
            self.changed.emit()
            return
        self._status = "Opening experimental workspace"
        self._summary = self._gate.describe()
        self.changed.emit()
        self.scanSaves()

    @Slot()
    def deactivate(self):
        if not self._active:
            return
        self._active = False
        self._resume_after_cancel = False
        self._selection_serial += 1
        self._source_preview_serial += 1
        self._mesh_serial += 1
        self._viewer_url = ""
        self._stop_viewer_memory_guard()
        self._inspector.stop()
        self._tasks.cancel("livery page closed", clear_pending=True)
        self._running = self._tasks.running
        self._status = "Experimental workspace paused"
        self._summary = "The livery worker and 3D viewer have been released. Cached indexes remain ready for next time."
        self.changed.emit()

    def _worker_payload(self, **values: Any) -> dict[str, Any]:
        return {
            "game_folder": self._game_folder,
            "save_root": self._save_root,
            **values,
        }

    def _route_worker_result(self, result: dict[str, Any]) -> None:
        if "payload" not in result and isinstance(result.get("value"), dict):
            result = {**result, "payload": result["value"]}
        # Leaving the page invalidates selection serials. Completion of that old
        # worker releases reopening even if it finished before seeing cancellation.
        resume = self._resume_after_cancel and self._active and not self._tasks.running
        if result.get("kind") == "garage-mesh":
            self._apply_garage_result(result)
        elif result.get("kind") == "studio-model":
            self._apply_studio_model(result)
        elif str(result.get("kind") or "") == "mesh":
            self._meshResultReady.emit(result)
        else:
            self._resultReady.emit(result)
        if resume:
            self._resume_after_cancel = False
            self.scanSaves()

    @Slot(str)
    def _inspector_ready(self, url: str) -> None:
        if not self._active or not url:
            self._inspector.stop()
            return
        parts = urlsplit(url)
        query = [(key, value) for key, value in parse_qsl(parts.query, keep_blank_values=True)
                 if key != "wheels"]
        query.append(("wheels", "1" if self._viewer_wheels_visible else "0"))
        self._viewer_url = urlunsplit(parts._replace(query=urlencode(query)))
        self._viewer_memory_peak = 0
        self._viewer_ready = False
        self._viewer_pid = 0
        self._viewer_stats = {}
        self._viewer_started_at = time.monotonic()
        memory = psutil.virtual_memory()
        self._viewer_budget = LiveryMemoryBudget.for_memory(memory.total, memory.available)
        self._viewer_process_memory()
        self._viewer_memory_timer.start()
        self._running = True
        self._status = "Loading Garage body build" if self._garage_preview else "Loading car and livery textures"
        self._summary = "Waiting for the first complete 3D frame."
        self.changed.emit()

    @Slot(str, int)
    def viewerProcess(self, url: str, pid: int) -> None:
        if url != self._viewer_url or not url or pid <= 0:
            return
        try:
            process = psutil.Process(pid)
            if any(parent.pid == os.getpid() for parent in process.parents()):
                self._viewer_pid = pid
                self._viewer_processes[pid] = process.create_time()
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            pass

    @Slot(str, str)
    def viewerEvent(self, url: str, message: str) -> None:
        if not url or url != self._viewer_url or not self._active or len(message) > 65536:
            return
        try:
            event = json.loads(message)
        except (TypeError, ValueError):
            return
        if not isinstance(event, dict) or event.get("event") not in {
            "phase", "ready", "error", "context-lost", "sample", "disposed", "wheels",
        }:
            return
        if event["event"] == "wheels":
            if isinstance(event.get("visible"), bool):
                self._set_viewer_wheels_visible(event["visible"])
            return
        self._viewer_stats = event
        self._inspector.record_viewer_event({
            **event, "renderer_pid": self._viewer_pid,
            "package": Path(self._selected_package).name,
            "memory_budget_bytes": self._viewer_budget.viewer_bytes,
        })
        kind = event["event"]
        if kind in {"error", "context-lost"}:
            self._inspector_failed(str(event.get("message") or "The graphics context was lost."))
        elif kind == "ready" and not self._viewer_ready:
            self._viewer_ready = True
            self._running = self._tasks.running
            self._status = "Garage build preview ready" if self._garage_preview else "Local livery preview ready"
            self._summary = ("Selected fitted body parts rendered successfully. No artwork included." if self._garage_preview
                             else "Car and livery textures rendered successfully.")
            if self._garage_preview:
                if self._garage_preview["snapshot"] is None:
                    self._status = "Stock car preview ready"
                    self._summary = "Stock body rendered successfully. No artwork included."
                log_body_launch(self.log, "preview", "ready", self._garage_preview["snapshot"])
            diagnostics = event.get("diagnostics")
            quality = diagnostics.get("quality") if isinstance(diagnostics, dict) else None
            if isinstance(quality, dict) and quality.get("scale") == 1:
                self._summary += " Saved original resolution is in use for this preview."
            elif self._viewer_quality == 2 and isinstance(quality, dict) and quality.get("scale") == 2:
                self._summary += " Standard resolution is in use for this preview."
            elif isinstance(quality, dict) and quality.get("source") == "mixed-original-and-vector":
                self._summary += " Some sections retain their original resolution; see Diagnostics for details."
            self.changed.emit()
        elif kind == "phase" and not self._viewer_ready:
            self._status = str(event.get("message") or "Loading 3D preview")[:160]
            self.changed.emit()

    @Slot(str, str)
    def viewerFailed(self, url: str, message: str) -> None:
        if url and url == self._viewer_url:
            self.viewerEvent(url, json.dumps({"event": "error", "message": message[:1000]}))

    @Slot(str)
    def _inspector_failed(self, message: str) -> None:
        if self._garage_preview:
            log_body_launch(self.log, "preview", "unavailable", self._garage_preview["snapshot"])
        self._viewer_url = ""
        self._stop_viewer_memory_guard()
        self._inspector.stop()
        self._running = False
        self._status = "3D viewer failed"
        self._summary = str(message or "The isolated 3D viewer stopped before it was ready.")
        self.changed.emit()

    def _stop_viewer_memory_guard(self) -> None:
        self._viewer_memory_timer.stop()
        self._viewer_ready = False
        self._viewer_pid = 0
        self._viewer_memory_peak = 0

    def _viewer_process_memory(self) -> tuple[int, int]:
        resident = gpu_growth = 0
        try:
            processes = psutil.Process(os.getpid()).children(recursive=True)
        except (psutil.AccessDenied, psutil.NoSuchProcess):
            return 0, 0
        for process in processes:
            try:
                if self._viewer_processes.get(process.pid) == process.create_time():
                    resident += int(process.memory_info().rss)
                elif "--type=gpu-process" in process.cmdline():
                    size = int(process.memory_info().rss)
                    # Keep this baseline across car switches: leaked shared GPU
                    # allocations must not become the next viewer's allowance.
                    baseline = self._gpu_memory_baselines.setdefault(process.pid, size)
                    gpu_growth += max(0, size - baseline)
            except (psutil.AccessDenied, psutil.NoSuchProcess):
                continue
        active_pids = {process.pid for process in processes}
        self._gpu_memory_baselines = {
            pid: size for pid, size in self._gpu_memory_baselines.items() if pid in active_pids
        }
        self._viewer_processes = {
            pid: created for pid, created in self._viewer_processes.items() if pid in active_pids
        }
        return resident, gpu_growth

    @Slot()
    def _monitor_viewer_memory(self) -> None:
        if not self._viewer_url or not self._active:
            self._stop_viewer_memory_guard()
            return
        resident, gpu_growth = self._viewer_process_memory()
        memory = psutil.virtual_memory()
        reason = self._viewer_budget.viewer_failure(resident, gpu_growth, memory.available)
        current = resident + gpu_growth
        self._viewer_memory_peak = max(self._viewer_memory_peak, current)
        if not self._viewer_ready and time.monotonic() - self._viewer_started_at > 90:
            reason = "first-frame timeout (90 seconds)"
        if not reason:
            return
        event = {
            "event": "guard-stop", "time": datetime.now().isoformat(), "reason": reason,
            "renderer_pid": self._viewer_pid, "renderer_bytes": resident,
            "gpu_growth_bytes": gpu_growth, "peak_bytes": self._viewer_memory_peak,
            "available_bytes": memory.available, "budget_bytes": self._viewer_budget.viewer_bytes,
            "selected_package": Path(self._selected_package).name,
            "last_viewer_event": self._viewer_stats,
        }
        self._inspector.record_viewer_event(event)
        try:
            write_json_atomic(
                self._experiment_paths.diagnostics / "viewer-memory-guard.json",
                event,
            )
        except OSError:
            pass
        self._viewer_url = ""
        self._inspector.stop()
        self._stop_viewer_memory_guard()
        self._running = False
        self._status = "3D preview stopped safely"
        self._summary = (
            f"The preview was closed: {reason}. "
            "Export Diagnostics from this page before trying that car again."
        )
        self.changed.emit()

    def _resolve_initial_game_folder(self) -> str:
        configured_value = str(self._settings.get("fh6_game_folder") or "").strip()
        discovered = discover_fh6_game_folder(configured_value or None)
        return str(discovered) if discovered else ""

    @Slot()
    def chooseGameFolder(self):
        if not self._gate.enabled:
            return
        start = Path(self._game_folder) if self._game_folder else self.paths.app_root
        folder = QFileDialog.getExistingDirectory(None, "Choose the FH6 game or Content folder", str(start))
        if not folder:
            return
        self._running = True
        self._status = "Linking FH6 assets"
        self._summary = "Building the private car and projection index in the isolated livery worker."
        self.changed.emit()
        self._tasks.start(
            "link-game",
            self._worker_payload(folder=folder),
            kind="link-game",
        )

    @Slot()
    def chooseSaveRoot(self):
        if not self._gate.enabled:
            return
        start = Path(self._save_root) if self._save_root else Path(r"C:\XboxGames\GameSave")
        folder = QFileDialog.getExistingDirectory(None, "Choose an FH6 GameSave folder", str(start))
        if not folder:
            return
        self._save_root = str(Path(folder).resolve())
        self._settings["fh6_save_root"] = self._save_root
        self._save_settings()
        self.changed.emit()
        self.scanSaves()

    @Slot()
    def clearFullLiveryCache(self):
        if self._running or not self._gate.enabled:
            record(self.log, "cache.clear", "blocked")
            return
        diagnostic = diagnostic_operation()
        record(self.log, "cache.clear", "started", op=diagnostic)
        reopen_source = self._active_source_preview
        package_preview_active = bool(self._current_manifest or self._viewer_url or self._inspector.running)
        reopen_package = self._selected_package if not reopen_source and package_preview_active else ""
        self._cancel_source_preview()
        self._cancel_mesh_preparation()
        self._reset_inspector_session()
        self._active_source_preview = ""
        self._running = True
        self._status = "Clearing full-livery cache"
        self._summary = "Removing rebuildable car meshes, section atlases, previews, and the FH6 vehicle index."
        self.changed.emit()
        try:
            self._tasks.start(
                "clear-cache",
                self._worker_payload(),
                kind="clear-cache",
                metadata={"reopen_source": reopen_source, "reopen_package": reopen_package,
                          "request_serial": self._mesh_serial, "diagnostic_operation": diagnostic},
            )
        except Exception as exc:
            record(self.log, "cache.clear", "failed", op=diagnostic, stage="launch", error=exc)
            raise

    @Slot()
    def scanSaves(self):
        self._scan_saves()

    def _scan_saves(self, *, install_notice: dict[str, Any] | None = None) -> None:
        if self._closed or self._running or not self._gate.can_preview:
            return
        if not self._game_folder:
            discovered = discover_fh6_game_folder()
            if discovered:
                self._game_folder = str(discovered)
                self._settings["fh6_game_folder"] = self._game_folder
                self._save_settings()
        self._running = True
        if install_notice is None:
            self._status = "Scanning FH6 liveries"
            self._summary = "Reading local full-car livery records without changing save data."
        self.changed.emit()
        if not self._tasks.start("scan-saves", self._worker_payload(), kind="scan",
                                 metadata={"install_notice": install_notice} if install_notice else None):
            self._running = self._tasks.running
            self._status = "Livery worker busy"
            self._summary = "Finish or cancel the current full-livery task before scanning saves."
            self.changed.emit()

    @Slot()
    def showSourceGrid(self) -> None:
        if self._closed:
            return
        self._selection_serial += 1
        self._cancel_mesh_preparation()
        self._cancel_source_preview()
        if self._tasks.current_operation == "open-package":
            self._tasks.cancel("returned to livery grid")
        self._reset_inspector_session()
        self._active_source_preview = ""
        self._running = self._tasks.running
        self._status = "Livery browser"
        self._summary = "Local FH6 liveries"
        self.changed.emit()

    @Slot(str)
    def browseSource(self, path: str) -> None:
        if self._closed or not self._gate.can_preview or path not in self._source_privacy:
            return
        self.showSourceGrid()
        if not Path(path).is_file():
            self._selected_source = ""
            self._status = "Livery unavailable"
            self._summary = "This livery is no longer available. Scan saves to refresh the grid."
        else:
            self._selected_source = path
            self._summary = self.selectedSourcePrivacyMessage or self.selectedTitle
        self.changed.emit()

    @Slot()
    def previewSelectedSource(self) -> None:
        if self._selected_source:
            self.selectSource(self._selected_source)

    @Slot(str)
    def browsePackage(self, path: str) -> None:
        if self._closed or not self._gate.can_preview:
            return
        self._browsed_package = path if self._available_package(path) else ""
        # Browsing never inherits a verified manifest or an in-flight preview.
        self.showSourceGrid()
        self._status = "Package browser" if self._browsed_package else "Package unavailable"
        self._summary = ("Cached package details. Open a 3D preview to verify this package."
                         if self._browsed_package else "Refresh saved packages to update the library.")
        self.changed.emit()

    @Slot(result=bool)
    def previewBrowsedPackage(self) -> bool:
        if self._closed or not self._gate.can_preview:
            return False
        if not self._available_package(self._browsed_package):
            self.browsePackage("")
            return False
        return self.selectPackage(self._browsed_package)

    @Slot(str)
    def selectSource(self, path: str):
        if not self._gate.can_preview:
            return
        if not self._game_folder:
            self._status = "FH6 folder required"
            self._summary = (
                "KFPS found the save, but it needs this PC's FH6 game or Content folder "
                "before it can resolve the car and build a 3D preview."
            )
            self.changed.emit()
            return
        source = Path(str(path or ""))
        if source.is_file() and source.name.casefold() == "c_livery":
            resolved_source = str(source.resolve())
            same_source_is_active = (
                resolved_source == self._selected_source
                and (self._tasks.running or self._inspector.running or bool(self._viewer_url))
            )
            if same_source_is_active:
                return
            self._cancel_mesh_preparation()
            self._cancel_source_preview()
            self._reset_inspector_session()
            self._selected_source = resolved_source
            self._active_source_preview = ""
            request_serial = self._source_preview_serial
            self._running = True
            self._status = "Preparing local livery preview"
            selected_privacy = self._source_privacy.get(self._selected_source) or {}
            self._summary = (
                selected_privacy.get("privacyDetail")
                or "Building or reopening this livery's private local car preview."
            )
            self.changed.emit()
            self._tasks.start(
                "preview-source",
                self._worker_payload(source=resolved_source),
                kind="preview",
                metadata={"source_path": resolved_source, "request_serial": request_serial},
                supersede=True,
            )

    @Slot(str)
    def openPreviewPackage(self, path: str):
        """Open a package without scanning saves or resuming a previous selection."""
        if self._closed or not self._gate.can_preview:
            return
        self._active = True
        self._package_preview_only = True
        self.selectPackage(path)

    @Slot(str)
    def selectPackage(self, path: str) -> bool:
        if self._closed or not self._gate.can_preview:
            return False
        if (str(Path(path).resolve()) == self._selected_package
                and (self._tasks.running or self._inspector.running or self._viewer_url)):
            return True
        self._selected_source = ""
        self._cancel_source_preview()
        self._cancel_mesh_preparation()
        self._reset_inspector_session()
        self._active_source_preview = ""
        try:
            selected = str(Path(path).resolve())
            if not Path(selected).is_file():
                raise FileNotFoundError("The selected full-livery package no longer exists.")
        except Exception as exc:
            self._status = "Package rejected"
            self._summary = str(exc)
            self.changed.emit()
            return False
        self._selected_package = selected
        self._browsed_package = selected if selected in self._package_details else ""
        self._running = True
        self._status = "Verifying full-livery package"
        self._summary = "Reopening the package in the isolated livery worker before rendering it."
        selection_serial = self._selection_serial
        self.changed.emit()
        accepted = self._tasks.start(
            "open-package",
            self._worker_payload(path=selected, remember=True),
            kind="open-package",
            metadata={"package_path": selected, "selection_serial": selection_serial},
            supersede=True,
        )
        if not accepted:
            self._selected_package = ""
            self._running = self._tasks.running
            self._status = "Package preview unavailable"
            self._summary = "The livery worker did not accept the preview request."
            self.changed.emit()
            return False
        return (self._selected_package == selected and not self._selected_source
                and self._selection_serial == selection_serial)

    def _start_saved_package_migration(self, path: str, *, remember: bool) -> None:
        if self._running:
            self._status = "Another full-livery task is already running"
            self.changed.emit()
            return
        self._cancel_mesh_preparation()
        self._running = True
        self._status = "Updating saved full-livery package"
        self._summary = "Rebuilding this older package from its embedded FH6 source before opening it."
        self.changed.emit()
        self._tasks.start(
            "migrate-package",
            self._worker_payload(path=path, remember=remember),
            kind="migrate-package",
            metadata={"selection_serial": self._selection_serial},
            supersede=True,
        )

    def _open_package(self, path: str, *, remember: bool) -> None:
        selected = str(Path(path).resolve())
        self._selected_package = selected
        self._running = True
        self._tasks.start(
            "open-package",
            self._worker_payload(path=selected, remember=remember),
            kind="open-package",
            metadata={"package_path": selected, "selection_serial": self._selection_serial},
            supersede=True,
        )

    def _accept_open_package(self, path: str, manifest: dict[str, Any], *, remember: bool) -> None:
        selected = str(Path(path).resolve())
        self._current_manifest = manifest
        self._selected_package = selected
        self._viewer_url = ""
        if remember:
            self._settings["last_package"] = selected
            self._save_settings()
        unresolved = list((manifest.get("livery") or {}).get("unresolved_raster_ids") or [])
        self._status = "Package open"
        self._summary = (
            "The package passed its integrity checks. Preparing its local FH6 preview; "
            "unresolved referenced artwork remains preserved in the original livery data."
            if unresolved
            else "The package passed its integrity checks. Preparing its exact local FH6 preview."
        )
        self._refresh_decisions()
        self.changed.emit()
        self._prepare_local_mesh(manifest, selected)

    def _cancel_source_preview(self) -> None:
        self._source_preview_serial += 1
        if self._tasks.current_operation == "preview-source":
            self._tasks.cancel("source selection changed")

    def _reset_inspector_session(self) -> None:
        self._open_package_error = ""
        self._viewer_url = ""
        self._stop_viewer_memory_guard()
        self._current_manifest = {}
        self._garage_preview = None
        self._preview_evidence = {}
        self._selected_package = ""
        self._active_source_fingerprint = ""
        self._decisions.replace([])
        self._inspector.stop()

    def _refresh_active_source_after_scan(
        self,
        rows: list[dict[str, Any]],
        fingerprints: dict[str, str],
    ) -> bool:
        active = self._active_source_preview
        if not active:
            return False
        visible_paths = {str(row.get("path") or "") for row in rows}
        if active not in visible_paths:
            self._cancel_mesh_preparation()
            self._cancel_source_preview()
            self._reset_inspector_session()
            self._active_source_preview = ""
            if self._selected_source == active:
                self._selected_source = ""
            return False
        if self._active_source_fingerprint and fingerprints.get(active) == self._active_source_fingerprint:
            return False
        self._selected_source = ""
        self.selectSource(active)
        return True

    @Slot()
    def choosePackage(self):
        if not self._gate.enabled:
            return
        selected, _ = QFileDialog.getOpenFileName(
            None,
            "Add a KFPS full-livery package",
            str(self._package_root),
            "KFPS full liveries (*.kfpslivery);;All files (*)",
        )
        if not selected:
            return
        self.addPackage(selected)

    def _start_add_package(self, selected: str) -> None:
        if self._running or not self._gate.enabled:
            self._status = "Another full-livery task is already running"
            self.changed.emit()
            return
        self._cancel_mesh_preparation()
        self._package_add_error = ""
        self._running = True
        self._status = "Verifying full-livery package"
        self._summary = "Checking the package against its embedded FH6 source before adding it."
        self.changed.emit()
        self._tasks.start(
            "add-package",
            self._worker_payload(selected=selected),
            kind="add-package",
            metadata={"selection_serial": self._selection_serial},
        )

    @Slot(str, result=bool)
    def addPackage(self, selected: str) -> bool:
        path = Path(str(selected or ""))
        if (
            self._running
            or not self._gate.enabled
            or not path.is_file()
            or path.suffix.casefold() != ".kfpslivery"
        ):
            self._status = "Package not added"
            self._summary = "Choose an existing KFPS full-livery package after the current task finishes."
            self._package_add_error = self._summary
            self.changed.emit()
            return False
        self._start_add_package(str(path.resolve()))
        return True

    def _complete_added_package(self, payload: dict[str, Any]) -> None:
        upgraded = payload.get("upgraded_from_revision")
        if upgraded is not None:
            self.log.append(
                f"Upgraded an imported full-livery package from compiler revision {upgraded} "
                f"to {PACKAGE_COMPILER_REVISION}."
            )
        target = str(payload.get("path") or "")
        self._refresh_packages_then_open(target)

    def _automatic_package_target(self, source: Path, car_id: int) -> Path:
        metadata = self._source_privacy.get(str(source.resolve())) or {}
        title = str(metadata.get("title") or source.parent.name or "FH6 full livery")
        stem = safe_file_part(f"{title} - FH6 {car_id}", f"FH6-livery-{car_id}")[:120].rstrip(" .")
        target = self._package_root / f"{stem}.kfpslivery"
        suffix = 2
        while target.exists():
            target = self._package_root / f"{stem} ({suffix}).kfpslivery"
            suffix += 1
        return target

    @Slot()
    def exportSelected(self):
        if self._running or not self._gate.can_export:
            return
        source = Path(self._selected_source)
        if not source.is_file():
            self._status = "Choose an FH6 livery"
            self._summary = "Select one shareable local full-car livery before exporting a package."
            self.changed.emit()
            return
        metadata = self._source_privacy.get(str(source.resolve())) or {}
        capability = self.savedAction
        if capability["action"] != "export":
            self._status = "Export unavailable"
            self._summary = capability["message"]
            self.changed.emit()
            return
        if capability.get("needsGameFolder"):
            self.chooseGameFolder()
            return
        car_id = int(metadata.get("carId") or 0)
        if car_id <= 0:
            self._status = "Export unavailable"
            self._summary = "KFPS could not resolve this livery's exact FH6 car. Scan saves again."
            self.changed.emit()
            return
        output = self._automatic_package_target(source, car_id)
        self._running = True
        self._status = "Building full-livery package"
        self._summary = "Building and verifying the package before adding it to Saved packages."
        self.changed.emit()
        self._tasks.start(
            "export-package",
            self._worker_payload(source=str(source.resolve()), output=str(output.resolve())),
            kind="export",
        )

    @Slot()
    def prepareInstallSelectedPackage(self):
        if self._closed or not self._active or self._running:
            return
        package = Path(self._selected_package)
        capability = self.savedAction if self._selected_source else self.packageAction
        if capability["action"] != "install" or not package.is_file():
            self._status = "Choose an installable FH6 package"
            self._summary = (capability["message"] if capability["action"] != "install" else
                             "The package is no longer available. Choose package to select another.")
            self.changed.emit()
            return
        self._cancel_mesh_preparation()
        self._install_confirmation = None
        self._install_confirmation_serial += 1
        self._install_task_destination = None
        self._running = True
        self._status = "Checking FH6 install destination"
        self._summary = "Verifying the account and current save folder before confirmation. No files are being installed."
        self.changed.emit()
        if not self._tasks.start(
                "resolve-install-destination", self._worker_payload(), kind="install-destination",
                metadata={"install_context": self._install_context(), "install_notice": self._install_notice()}):
            self._running = self._tasks.running
            self._status = "Install destination check unavailable"
            self._summary = "Another full-livery task is still running. Wait for it to finish and retry."
            self.changed.emit()

    def _install_context(self):
        return {"serial": self._install_confirmation_serial, "selection": self._selection_serial,
                "source": self._source_preview_serial, "package": self._selected_package,
                "save_root": self._save_root, "game_folder": self._game_folder}

    @Slot()
    def cancelInstallConfirmation(self):
        owns_status = (
            self._install_confirmation is not None
            and self._install_confirmation["context"] == self._install_context()
            and self._active and not self._closed
            and not (self._running or self._tasks.running)
            and self._status == "Confirm FH6 install destination"
            and self._summary == "Review the verified account and current save folder before installing."
        )
        self._install_confirmation = None
        self._install_confirmation_serial += 1
        if owns_status:
            self._status = "Installation cancelled"
            self._summary = "No installation was started."
        self.changed.emit()

    @Slot()
    def installSelectedPackage(self):
        if self._running:
            return
        if not self.installConfirmationCurrent:
            self.cancelInstallConfirmation()
            self._status = "Install confirmation required"
            self._summary = "Check the package and FH6 save destination again before installing."
            self.changed.emit()
            return
        expected = self._install_confirmation["expected_destination"]
        destination = expected["containers"]
        self._install_confirmation = None
        self._install_confirmation_serial += 1
        package = Path(self._selected_package)
        self._running = True
        self._status = "Installing exact-car FH6 livery"
        self._summary = "Verifying the package, creating a recovery record, and staging a new local livery."
        # Local-only decoration: worker metadata and support reports use the
        # undecorated status/summary, never this account label.
        self._install_task_destination = {
            "notice": self._install_notice(),
            "label": f"Destination: FH6 account {expected['user_id']}, current save {Path(destination).parent.name}.",
        }
        self.changed.emit()
        if not self._tasks.start(
            "install-package",
            self._worker_payload(package=str(package.resolve()), save_root=destination,
                                 reviewed_manifest=manifest_identity(self._current_manifest),
                                 expected_destination=expected),
            kind="install",
            metadata={"install_notice": self._install_notice()},
        ):
            self._running = self._tasks.running
            self._status = "Installation not started"
            self._summary = "Another full-livery task is still running. Check the destination again before retrying."
            self.changed.emit()

    def _install_notice(self) -> dict[str, Any]:
        return {
            "status": self._status, "summary": self._summary,
            "selection_serial": self._selection_serial,
            "source_preview_serial": self._source_preview_serial,
            "package_path": self._selected_package, "save_root": self._save_root,
        }

    def _install_notice_current(self, notice: dict[str, Any], *, check_status: bool = True) -> bool:
        current = self._install_notice()
        return self._active and all(
            notice.get(key) == value for key, value in current.items()
            if check_status or key not in ("status", "summary")
        )

    def _retain_install_task_destination(self, notice) -> None:
        if self._install_task_destination and self._install_task_destination["notice"] == notice:
            self._install_task_destination["notice"] = self._install_notice()

    @Slot()
    def refreshPackages(self):
        self._refresh_packages()

    def _refresh_packages(self, *, install_notice: dict[str, Any] | None = None) -> None:
        if self._closed:
            return
        self._replace_package_rows(self._cached_package_rows())
        if self._running or not self._active or not self._gate.enabled:
            self.changed.emit()
            return
        self._running = True
        if install_notice is None:
            self._status = "Indexing saved livery packages"
        self.changed.emit()
        if not self._tasks.start("refresh-packages", self._worker_payload(), kind="refresh-packages",
                                 metadata={"install_notice": install_notice} if install_notice else None):
            self._running = self._tasks.running
            self._status = "Package index busy"
            self._summary = "Finish or cancel the current full-livery task before refreshing saved packages."
            self.changed.emit()

    def _refresh_packages_then_open(self, package: str) -> None:
        self._running = True
        self._status = "Updating saved package index"
        self._summary = "Recording the verified package before opening it."
        self.changed.emit()
        if not self._tasks.start(
            "refresh-packages",
            self._worker_payload(),
            kind="refresh-packages",
            metadata={"open_package": str(package), "selection_serial": self._selection_serial},
        ):
            self._running = False
            self._status = "Package index busy"
            self._summary = "The package is safe on disk; reopen the Liveries tab to index it."
            self.changed.emit()

    @Slot()
    def openPackageFolder(self):
        self._package_root.mkdir(parents=True, exist_ok=True)
        os.startfile(str(self._package_root))

    @Property("QVariantMap", notify=changed)
    def packageModelDecision(self):
        return {key: self._model_decision[key] for key in ("state", "choices", "message", "details")
                if key in self._model_decision}

    @Slot()
    def resolvePackageForStudio(self):
        self._request_studio_model(False)

    @Slot()
    def reviewPackageModel(self):
        if self._closed or self.running or not self._active:
            return
        if self._selected_package and self._current_manifest:
            self._prepare_local_mesh(self._current_manifest, self._selected_package, review=True)
        else:
            self._request_studio_model(True)

    def _request_studio_model(self, review):
        path = self._browsed_package
        if (self._closed or not self._active or self.running or not self._gate.can_preview
                or not self._available_package(path)):
            return
        self._cancel_mesh_preparation()
        row = self._package_details[path]
        self._model_launch = {"target": "review" if review else "studio", "package_path": path,
                              "game_folder": self._game_folder, "car_id": row["carId"],
                              "expected_model_code": row.get("modelCode") or ""}
        self._dispatch_model_launch(review=review)

    @Slot(str, bool)
    def choosePackageModel(self, choice, remember):
        context = self._model_launch
        if (self.running or not self._model_launch_current() or self._model_decision.get("state") != "choice"
                or choice not in self._model_decision["choices"]):
            return
        context["model_selection"] = [self._model_decision["revision"], choice]
        context["remember"] = remember
        self._dispatch_model_launch()

    @Slot()
    def cancelPackageModel(self):
        if self._model_decision or self._model_launch and self._model_launch["target"] in ("studio", "review"):
            self._cancel_mesh_preparation()
            self._status, self._summary = "Model selection closed", "Open the selected car again to retry."
            self.changed.emit()

    def _model_launch_current(self):
        ctx = self._model_launch
        return (not self._closed and self._active and ctx and ctx["game_folder"] == self._game_folder
                and ctx["package_path"] == (self._selected_package if ctx["target"] == "preview"
                                            else self._browsed_package))

    def _dispatch_model_launch(self, *, review=False):
        ctx = self._model_launch
        self._model_decision = {}
        self._status, self._summary = "Checking model sources", "Checking the local car identity before opening it."
        preview = ctx["target"] == "preview"
        data = {k: v for k, v in ctx.items() if k not in ("target", "remember")}
        if review:
            data["model_review"] = True
        self._running = True
        self.changed.emit()
        if not self._tasks.start("prepare-mesh" if preview else "resolve-package-model", data,
                                 kind="mesh" if preview else "studio-model",
                                 metadata={"package_path": ctx["package_path"], "request_serial": self._mesh_serial},
                                 supersede=True):
            self._sync_task_state()
            self._status = "Model discovery could not start"
            self.changed.emit()

    def _accept_model_decision(self, value):
        decision = value.get("model_decision") or {}
        ctx = self._model_launch
        if value.get("package_hash"):
            ctx["expected_package_hash"] = value["package_hash"]
        if decision.get("state") in ("choice", "missing"):
            self._model_decision = decision
            self._status = "Choose a model source" if decision["state"] == "choice" else "Exact car model missing"
            self._summary = decision.get("message") or "Select the local source to use for this car."
            self.changed.emit()
            return False
        if decision.get("state") != "ready":
            return False
        if "model_selection" in ctx:
            from tools.livery.model_discovery import preference_path
            pref = preference_path(self._experiment_paths.vehicle_index, ctx["game_folder"], ctx["car_id"],
                                   ctx["expected_model_code"])
            try:
                if ctx.get("remember"):
                    revision, choice = ctx["model_selection"]
                    write_json_atomic(pref, {"revision": revision, "model": choice})
                else:
                    pref.unlink(missing_ok=True)
            except OSError:
                self._status, self._summary = "Model preference unavailable", "Could not update the preference. Retry."
                self.changed.emit()
                return False
        self._model_decision = {}
        return True

    def _apply_studio_model(self, result):
        if (not self._model_launch_current() or result.get("request_serial") != self._mesh_serial
                or result.get("package_path") != self._model_launch["package_path"] or result.get("cancelled")):
            return
        if not result.get("ok"):
            self._status, self._summary = "Model discovery unavailable", str(result.get("error") or "Retry model discovery.")
            self.changed.emit()
            return
        value = result["payload"]
        if self._accept_model_decision(value):
            ctx, self._model_launch = self._model_launch, None
            if ctx["target"] == "studio":
                self.packageStudioModelReady.emit(ctx["package_path"], value["model_decision"], value["package_hash"])
                self._status = "Opening package in Studio"
            else:
                self._status = "Model source preference updated"
            self.changed.emit()

    def _prepare_local_mesh(self, manifest: dict[str, Any], package_path: str, *, review=False) -> None:
        self._cancel_mesh_preparation()
        self._preview_evidence = {}
        if not self._gate.can_preview:
            return
        package_id = str(manifest.get("package_id") or "")
        car_id = int((manifest.get("livery") or {}).get("target_car_id") or 0)
        vehicle = manifest.get("vehicle") or {}
        self._model_launch = dict(target="preview", game_folder=self._game_folder,
                package_id=package_id,
                car_id=car_id,
                expected_model_code=str(vehicle.get("model_code") or ""),
                expected_archive_sha256=str(vehicle.get("archive_sha256") or ""),
                model_year=vehicle.get("year"),
                package_path=package_path,
                quality_scale=4 if self._viewer_quality == 2 else 2,
                source_path=self._active_source_preview)
        self._dispatch_model_launch(review=review)

    def _cancel_mesh_preparation(self) -> None:
        self._mesh_serial += 1
        self._model_launch = None
        self._model_decision = {}
        if self._tasks.current_operation in ("prepare-mesh", "prepare-garage", "resolve-package-model"):
            self._tasks.cancel("mesh selection changed")

    @Slot("QVariantMap", "QVariantMap", result=bool)
    @Slot("QVariantMap", "QVariantMap", "QVariantMap", result=bool)
    def previewGarageBuild(self, identity, snapshot, model_source=None):
        return self._preview_body(identity, snapshot, stock=False, model_source=model_source)

    @Slot("QVariantMap", result=bool)
    @Slot("QVariantMap", "QVariantMap", result=bool)
    def previewStockCar(self, identity, model_source=None):
        return self._preview_body(identity, None, stock=True, model_source=model_source)

    def _preview_body(self, identity, snapshot, *, stock, model_source=None):
        if self._closed or not self._active or not self._gate.can_preview:
            return False
        from .garage_index import validate_vehicle_identity, validate_body_snapshot
        try:
            identity = validate_vehicle_identity(identity)
            snapshot = None if stock else validate_body_snapshot(snapshot)
            game = model_source.get("game_root") if model_source else self._game_folder
            if not game:
                raise ValueError("Choose the local FH6 game folder before opening a Garage build.")
            if self._tasks.running and self._tasks.current_operation not in (
                    "prepare-mesh", "prepare-garage", "preview-source", "open-package"):
                raise ValueError("Finish the current livery task before opening a Garage build.")
        except (ValueError, TypeError) as exc:
            self._status, self._summary = "Garage build unavailable", str(exc)
            log_body_launch(self.log, "preview", "rejected")
            self.changed.emit()
            return False
        self._selection_serial += 1
        self._cancel_source_preview()
        self._cancel_mesh_preparation()
        self._reset_inspector_session()
        self._selected_source = self._active_source_preview = ""
        fingerprint = "stock" if stock else snapshot["fingerprint"]
        self._garage_preview = {"identity": identity, "snapshot": snapshot, "fingerprint": fingerprint}
        if model_source:
            self._garage_preview["model_source"] = dict(model_source)
        self._running = True
        self._status = "Preparing stock car" if stock else "Preparing selected Garage body build"
        self._summary = "Stock body; no artwork included." if stock else "Fitted body parts only; no artwork included."
        log_body_launch(self.log, "preview", "queued", snapshot)
        self.changed.emit()
        accepted = self._tasks.start("prepare-garage",
            {"game_folder": game, "identity": identity,
             **({"model_source": dict(model_source)} if model_source else {}),
             **({"stock": True} if stock else {"garage_build": snapshot})}, kind="garage-mesh",
            metadata={"request_serial": self._mesh_serial, "garage_fingerprint": fingerprint},
            supersede=True)
        if not accepted:
            log_body_launch(self.log, "preview", "rejected", snapshot)
            self._garage_preview = None
            self._running = self._tasks.running
            self._status, self._summary = "Garage preview unavailable", "The livery worker did not accept the build."
            self.changed.emit()
            return False
        return True

    @Slot(result=bool)
    def retryGaragePreview(self):
        current = self._garage_preview
        if not current or self._running:
            return False
        options = {"model_source": current["model_source"]} if current.get("model_source") else {}
        return (self.previewStockCar(current["identity"], **options) if current["snapshot"] is None else
                self.previewGarageBuild(current["identity"], current["snapshot"], **options))

    def _record_preview_cache(self, payload):
        usage = payload.get("cache_usage") or {}
        preserved = int(usage.get("preserved_entries") or 0)
        if preserved:
            self.log.append(
                f"Preview cache: preserved {preserved} unavailable entries without using or deleting them; "
                f"verified active cache: {int(usage.get('bytes') or 0)} bytes.", "warning")

    def _apply_garage_result(self, result):
        current = self._garage_preview
        if (self._closed or not self._active or not current or result.get("request_serial") != self._mesh_serial
                or result.get("garage_fingerprint") != current.get("fingerprint", (current["snapshot"] or {}).get("fingerprint"))):
            if not self._closed:
                log_body_launch(self.log, "preview", "stale")
            return
        self._running = self._tasks.running
        if result.get("cancelled") or not result.get("ok"):
            log_body_launch(self.log, "preview", "cancelled" if result.get("cancelled") else "unavailable", current["snapshot"])
            self._status = "Garage preview cancelled" if result.get("cancelled") else "Garage build unavailable"
            self._summary = str(result.get("error") or "The selected body build could not be prepared.")
            self.changed.emit()
            return
        payload = result.get("payload") or {}
        if (payload.get("identity") != current["identity"]
                or payload.get("garage_fingerprint") != current.get("fingerprint", (current["snapshot"] or {}).get("fingerprint"))):
            log_body_launch(self.log, "preview", "rejected", current["snapshot"])
            self._status, self._summary = "Garage build unavailable", "The prepared preview does not match the selected body build."
            self.changed.emit()
            return
        if (payload.get("model_decision") or {}).get("state") == "missing":
            self._model_decision = payload["model_decision"]
            self._status, self._summary = "Exact car model missing", self._model_decision["message"]
            self.changed.emit()
            return
        try:
            self._running = True
            self._status, self._summary = "Starting isolated 3D viewer", (
                "Opening stock body; no artwork included." if current["snapshot"] is None else
                "Opening fitted body parts; no artwork included.")
            self._record_preview_cache(payload)
            evidence = payload.get("preview_evidence")
            self._preview_evidence = evidence if isinstance(evidence, dict) else {}
            self._inspector.start(package="", mesh=str(payload.get("mesh_path") or ""),
                render_root=str(payload.get("render_root") or ""), render_contract=payload.get("render_contract") or {},
                readonly_descriptor=str(payload.get("readonly_descriptor") or ""),
                readonly_descriptor_sha256=str(payload.get("readonly_descriptor_sha256") or ""),
                package_id=str(payload.get("preview_id") or ""))
            log_body_launch(self.log, "preview", "prepared", current["snapshot"])
        except Exception as exc:
            log_body_launch(self.log, "preview", "unavailable", current["snapshot"])
            self._running = False
            self._status, self._summary = "Garage build unavailable", str(exc)
        self.changed.emit()

    @Slot(object)
    def _apply_result(self, result):
        if self._closed:
            return
        kind = result.get("kind")
        if kind == "install-destination" and result.get("install_context") != self._install_context():
            return
        if kind == "install" and result.get("ok"):
            payload = result.get("payload") or {}
            self.log.append(
                f"Installed same-car FH6 full livery at {payload.get('installed_folder')}; "
                f"recovery record: {payload.get('backup_path')}"
            )
        install_notice = result.get("install_notice")
        # Only this install's refresh chain owns its notice. New selections,
        # page changes and newer status messages must not be overwritten.
        if install_notice and not self._install_notice_current(
                install_notice, check_status=bool(result.get("ok"))):
            if not result.get("ok") and not result.get("cancelled"):
                self.log.append(f"Full-livery task failed: {result.get('error') or 'Unknown error'}", "error")
            return
        if kind == "open-package" and str(result.get("package_path") or "") != self._selected_package:
            return
        if kind == "open-package" and result.get("selection_serial", self._selection_serial) != self._selection_serial:
            return
        if kind == "preview":
            if int(result.get("request_serial") or -1) != self._source_preview_serial:
                return
            if str(result.get("source_path") or "") != self._selected_source:
                return
        if kind == "clear-cache":
            # Cleanup can finish after a selection change or after leaving the page.
            if result.get("request_serial") != self._mesh_serial:
                record(self.log, "cache.clear", "discarded", op=result.get("diagnostic_operation"))
                return
            self._mesh_serial += 1
        self._running = False
        if result.get("cancelled"):
            if kind == "clear-cache":
                record(self.log, "cache.clear", "cancelled", op=result.get("diagnostic_operation"))
            if self._active and not self._tasks.running:
                self._status = "Full-livery task cancelled"
                self._summary = str(result.get("error") or "The isolated task stopped safely.")
                self._retain_install_task_destination(install_notice)
            self.changed.emit()
            return
        if not result.get("ok"):
            if kind == "clear-cache":
                record(self.log, "cache.clear", "failed", op=result.get("diagnostic_operation"))
            self._status = "Full-livery task failed"
            self._summary = str(result.get("error") or "Unknown error")
            if kind == "add-package":
                self._status = "Package add failed"
                self._package_add_error = self._summary
            elif kind == "open-package":
                self._open_package_error = self._summary
            self.log.append(f"Full-livery task failed: {self._summary}", "error")
            self._retain_install_task_destination(install_notice)
            self.changed.emit()
            return
        payload = result.get("payload") or {}
        if (kind in ("add-package", "migrate-package")
                and result.get("selection_serial", self._selection_serial) != self._selection_serial):
            # Preserve completed imports, but do not reopen them over a newer browse.
            self.refreshPackages()
            return
        if kind == "install-destination":
            containers = str(payload.get("containers") or "")
            account = str(payload.get("account") or "")
            user_id = str(payload.get("user_id") or "")
            try:
                expected = validate_destination_snapshot(payload.get("expected_destination"))
                if (containers, account, user_id) != (expected["containers"], expected["directory"], expected["user_id"]):
                    raise FullLiveryInstallError("Destination description does not match its confirmation.")
            except FullLiveryInstallError:
                self._status = "Install destination check failed"
                self._summary = "The current FH6 account and save folder could not be verified. Choose FH6 Save Folder and retry."
                self.changed.emit()
                return
            mode = ("Resolved from your selected FH6 Save Folder."
                    if self._save_root.strip() else
                    "Automatically selected from FH6's verified last-save location or the only verified account.")
            self._install_confirmation = {
                "context": self._install_context(), "expected_destination": expected,
                "description": (f"{mode}\nAccount: {Path(account).name} (ID {user_id})\n"
                                f"Current save folder:\n{containers}\n\n"
                                "My Cars does not select this destination. Cancel and choose FH6 Save Folder to change it."),
            }
            self._status = "Confirm FH6 install destination"
            self._summary = "Review the verified account and current save folder before installing."
            self.changed.emit()
            self.installConfirmationReady.emit()
            return
        if kind == "scan":
            rows = payload.get("rows") or []
            fingerprints = {
                str(path): str(fingerprint)
                for path, fingerprint in dict(payload.get("fingerprints") or {}).items()
            }
            inspected = int(payload.get("inspected") or 0)
            locked = int(payload.get("locked") or 0)
            foreign_blocked = int(payload.get("foreign_blocked") or 0)
            incomplete_blocked = int(payload.get("incomplete_blocked") or 0)
            empty = int(payload.get("empty") or 0)
            game_assets_ready = bool(payload.get("game_assets_ready"))
            stale_index = bool(payload.get("stale_index"))
            self._source_fingerprints = fingerprints
            self._replace_source_rows(rows)
            if self._selected_source and self._selected_source not in self._source_privacy:
                self._selected_source = ""
            self._status = "FH6 livery scan complete"
            if stale_index:
                self._status = "Showing last complete livery index"
                self._summary = str(payload.get("warning") or "The configured FH6 save folder is unavailable.")
            elif rows:
                livery_label = "livery" if len(rows) == 1 else "liveries"
                foreign_verb = "requires" if foreign_blocked == 1 else "require"
                incomplete_verb = "contains" if incomplete_blocked == 1 else "contain"
                excluded_label = "livery" if locked == 1 else "liveries"
                scan_summary = (
                    f"Found {len(rows):,} owned full-car {livery_label} from {inspected:,} local records. "
                    f"{foreign_blocked:,} {foreign_verb} foreign vinyls to be removed before export. "
                    f"{incomplete_blocked:,} {incomplete_verb} incomplete or unsupported source data. "
                    f"Excluded {locked:,} {excluded_label} owned by other players and {empty:,} empty records."
                )
                if game_assets_ready:
                    self._summary = scan_summary
                else:
                    self._status = "FH6 folder required"
                    detail = str(payload.get("game_asset_error") or "").strip()
                    self._summary = (
                        "The saves were found, but the FH6 installation was not. Choose this PC's FH6 game "
                        "or Content folder to resolve the cars and build previews."
                        + (f" {detail}" if detail else "")
                    )
            elif locked:
                self._summary = f"No owned full-car liveries found. Excluded {locked:,} liveries owned by other players."
            else:
                self._summary = str(payload.get("warning") or "No shareable FH6 full-car livery records were found.")
            if install_notice:
                if not (stale_index or payload.get("warning") or (rows and not game_assets_ready)):
                    self._status = install_notice["status"]
                    self._summary = install_notice["summary"]
                # A scan warning takes precedence and survives package indexing too.
                self._retain_install_task_destination(install_notice)
                install_notice = self._install_notice()
            if self._refresh_active_source_after_scan(rows, fingerprints):
                return
            self.changed.emit()
            if install_notice:
                self._refresh_packages(install_notice=install_notice)
            else:
                self.refreshPackages()
            return
        elif kind == "refresh-packages":
            self._replace_package_rows(payload.get("rows"))
            cache_hits = int(payload.get("cache_hits") or 0)
            record(self.log, "cache.catalog", "completed", cache_hits=payload.get("cache_hits"), row_count=self.packageCount)
            if not install_notice:
                self._status = "Full-livery index ready"
                self._summary = (
                    f"Indexed {self.packageCount:,} saved packages; reused {cache_hits:,} unchanged catalog entries."
                )
            open_package = str(result.get("open_package") or "")
            if (open_package and result.get("selection_serial", self._selection_serial) == self._selection_serial
                    and Path(open_package).is_file()):
                self.selectPackage(open_package)
                return
        elif kind == "link-game":
            self._game_folder = str(payload.get("game_folder") or "")
            self._settings["fh6_game_folder"] = self._game_folder
            self._save_settings()
            self._status = "FH6 assets linked"
            self._summary = (
                f"Indexed {int(payload.get('vehicle_count') or 0):,} FH6 cars and projection contracts."
            )
            self.changed.emit()
            if self._package_preview_only:
                if self._current_manifest and self._selected_package:
                    self._prepare_local_mesh(self._current_manifest, self._selected_package)
                return
            self.scanSaves()
            return
        elif kind == "export":
            path = str(payload.get("path") or "")
            self._status = "Full-livery package created"
            self._summary = (
                f"Saved {Path(path).name} in Saved packages after a complete reopen and hash verification."
            )
            self.log.append(f"Created portable full-livery package: {path}")
            self.changed.emit()
            self.refreshPackages()
            return
        elif kind == "install":
            self._status = "FH6 livery installed"
            self._summary = (
                f"Added {payload.get('title') or 'the livery'} as a new same-car FH6 save entry. "
                "The package was reopened and verified after installation."
            )
            self._retain_install_task_destination(install_notice)
            self.changed.emit()
            self._scan_saves(install_notice=self._install_notice())
            return
        elif kind == "preview":
            preview_path = str(payload.get("path") or "")
            manifest = payload.get("manifest") or {}
            self._active_source_preview = str(result.get("source_path") or "")
            self._active_source_fingerprint = self._source_fingerprints.get(
                self._active_source_preview,
                "",
            )
            self._accept_open_package(preview_path, manifest, remember=False)
        elif kind == "add-package":
            self._complete_added_package(payload)
        elif kind == "open-package":
            selected = str(payload.get("path") or result.get("package_path") or "")
            manifest = payload.get("manifest") or {}
            migrated = payload.get("migrated_from_revision")
            if migrated is not None:
                self.log.append(
                    f"Updated a saved full-livery package from compiler revision {migrated} "
                    f"to {PACKAGE_COMPILER_REVISION}."
                )
            self._accept_open_package(selected, manifest, remember=bool(payload.get("remember", True)))
        elif kind == "migrate-package":
            self.log.append(
                f"Updated a saved full-livery package from compiler revision "
                f"{payload.get('migrated_from_revision', 0)} to {PACKAGE_COMPILER_REVISION}."
            )
            self._open_package(str(payload.get("path") or ""), remember=bool(payload.get("remember")))
        elif kind == "clear-cache":
            files = int(payload.get("files") or 0)
            bytes_removed = int(payload.get("bytes") or 0)
            record(self.log, "cache.clear", "completed", op=result.get("diagnostic_operation"),
                   file_count=payload.get("files"), byte_count=payload.get("bytes"))
            removed_mib = bytes_removed / (1024 * 1024)
            self._status = "Full-livery cache cleared"
            self._summary = f"Removed {files:,} cached files ({removed_mib:.1f} MiB)."
            preserved = int(payload.get("preserved_entries") or 0)
            if preserved:
                self._summary += f" Preserved {preserved} unavailable preview cache entries; these will not block other previews."
            self.log.append(self._summary)
            reopen_source = str(result.get("reopen_source") or "")
            reopen_package = str(result.get("reopen_package") or "")
            if reopen_source and Path(reopen_source).is_file():
                self.selectSource(reopen_source)
                return
            if reopen_package and Path(reopen_package).is_file():
                self._open_package(reopen_package, remember=False)
                return
        self.changed.emit()

    @Slot()
    def exportDiagnostics(self):
        suggested = self._experiment_paths.diagnostics / (
            f"KFPS-Full-Livery-Diagnostics-{datetime.now().strftime('%Y%m%d-%H%M%S')}.zip"
        )
        selected, _ = QFileDialog.getSaveFileName(
            None,
            "Save full-livery diagnostics",
            str(suggested),
            "ZIP archives (*.zip)",
        )
        if not selected:
            return
        target = Path(selected)
        if target.suffix.casefold() != ".zip":
            target = target.with_suffix(".zip")
        try:
            export_diagnostic_bundle(
                target,
                sessions_root=self._experiment_paths.sessions,
                recovery_root=self._experiment_paths.recovery,
                catalog_stats=self._catalog.stats(),
                release_state={
                    "stage": self._gate.stage,
                    "source": self._gate.source,
                    "stable": self._gate.is_stable,
                    "qualification": (
                        {
                            "qualified": self._gate.qualification.qualified,
                            "missing": list(self._gate.qualification.missing),
                            "invalid": list(self._gate.qualification.invalid),
                        }
                        if self._gate.qualification is not None else None
                    ),
                },
            )
            self._status = "Diagnostics exported"
            self._summary = f"Saved privacy-scrubbed full-livery diagnostics to {target.name}."
        except Exception as exc:
            self._status = "Diagnostic export failed"
            self._summary = str(exc)
        self.changed.emit()

    @Slot(object)
    def _apply_mesh_result(self, result):
        if self._closed or self._garage_preview:
            return
        if int(result.get("request_serial") or -1) != self._mesh_serial:
            return
        if str(result.get("package_path") or "") != self._selected_package:
            return
        if result.get("cancelled"):
            return
        if not result.get("ok"):
            self._status = "Package open; 3D unavailable"
            self._summary = str(result.get("error") or "The matching local car mesh could not be prepared.")
            self.log.append(f"Full-livery inspection mesh unavailable: {self._summary}", "warning")
            self.changed.emit()
            return
        payload = result.get("payload") or {}
        if (
            str(payload.get("package_path") or "") != self._selected_package
            or str(self._current_manifest.get("package_id") or "") != str(payload.get("package_id") or "")
        ):
            return
        if "model_decision" in payload:
            if not self._model_launch_current() or not self._accept_model_decision(payload):
                return
        try:
            self._running = True
            self._status = "Starting isolated 3D viewer"
            self._summary = "Opening the prepared car in a disposable local viewer process."
            self._record_preview_cache(payload)
            evidence = payload.get("preview_evidence")
            self._preview_evidence = evidence if isinstance(evidence, dict) else {}
            self._inspector.start(
                package=self._selected_package,
                mesh=str(payload.get("mesh_path") or ""),
                render_root=str(payload.get("render_root") or ""),
                render_contract=payload.get("render_contract") or {},
                readonly_descriptor=str(payload.get("readonly_descriptor") or ""),
                readonly_descriptor_sha256=str(payload.get("readonly_descriptor_sha256") or ""),
                package_id=str(self._current_manifest.get("package_id") or ""),
            )
            unresolved = list((self._current_manifest.get("livery") or {}).get("unresolved_raster_ids") or [])
            viewer_detail = f"Resolved {payload.get('model_code')} and its direct FH6 livery mapping from this PC's installation."
            if unresolved:
                viewer_detail += (
                    " Some referenced artwork is unavailable in the preview; the original FH6 livery data remains preserved."
                )
            if payload.get("revision_warning"):
                viewer_detail += f" Viewer note: {payload['revision_warning']}."
            self.log.append(viewer_detail)
        except Exception as exc:
            self._running = False
            self._status = "Package open; 3D unavailable"
            self._summary = str(exc)
        self.changed.emit()

    def _refresh_decisions(self) -> None:
        if not self._current_manifest:
            self._decisions.replace([])
            return
        decision = compatibility_decision(self._current_manifest, "fh6")
        rows = [
            {
                "action": "STATUS",
                "item": str(decision.get("status") or "unknown").replace("-", " ").title(),
                "detail": decision.get("reason") or "",
            }
        ]
        for item in decision.get("keep_roles") or []:
            rows.append({"action": "KEEP", "item": str(item).replace("-", " ").title(), "detail": "Retained from this package."})
        for item in decision.get("translate") or []:
            rows.append({"action": "CHANGE", "item": str(item).replace("-", " ").title(), "detail": "Must be rewritten for the destination."})
        discarded = decision.get("discard_roles") or decision.get("discard_roles_on_game_install") or []
        for item in discarded:
            rows.append({"action": "DISCARD", "item": str(item).replace("-", " ").title(), "detail": "Not written into the destination save."})
        self._decisions.replace(rows)

    @Slot()
    def close(self):
        if self._closed:
            return
        self._closed = True
        self._stop_viewer_memory_guard()
        self._inspector.close()
        self._tasks.close()
        discard_queued_events(self)
