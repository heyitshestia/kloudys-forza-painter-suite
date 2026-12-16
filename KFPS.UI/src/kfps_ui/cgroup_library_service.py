from __future__ import annotations

import concurrent.futures
import hashlib
import json
import os
import psutil
import secrets
import shutil
import struct
import tempfile
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QObject, Property, Signal, Slot
from PySide6.QtWidgets import QFileDialog, QInputDialog, QMessageBox

from game_adapters import get_adapter, get_adapter_or_default, iter_adapters
from game_adapters import discovery as game_discovery
from game_adapters.policies import assess_offline_source

from .app_paths import AppPaths
from .json_service import JsonService
from .log_service import LogService
from .lifecycle import discard_queued_events
from .models import DictListModel
from .preview_service import PreviewService
from .qt_utils import safe_file_part

if TYPE_CHECKING:
    from tools.cgroup.fh5_destination import Destination
    from tools.cgroup.fh5_offline import FH5WgsTarget
    from tools.cgroup.steam_offline import SteamVinylTarget


def _log_offline_encoding(service, report: dict) -> None:
    log = getattr(service, "log", None)
    if log is not None:
        for warning in report.get("warnings", []):
            log.append(str(warning), level="warning")


class CGroupLibraryService(QObject):
    changed = Signal()
    fm8CreatorPromptRequested = Signal()
    _resultReady = Signal(object)

    def __init__(
        self,
        paths: AppPaths,
        preview: PreviewService,
        jsons: JsonService,
        log: LogService,
        supporter=None,
        demo: bool = False,
        parent=None,
    ):
        super().__init__(parent)
        self.paths = paths
        self.preview = preview
        self.jsons = jsons
        self.log = log
        self.supporter = supporter
        self.demo = demo
        self._closed = False
        self._cancel_event = threading.Event()
        self._future = None
        self._pending_fh6_json: Path | None = None
        self._running = False
        self._status = "Ready"
        self._summary = "Scan Forza saves into the offline Library, or create a save-folder vinyl from the selected JSON."
        self._candidate_count = 0
        self._exported_count = 0
        self._skipped_count = 0
        self._last_output = ""
        self._active_game_key = "fh6"
        self._creator_prompt_summary = ""
        self._creator_prompt_model = DictListModel(["creator", "displayName", "detailText", "score", "recommended"])
        self._executor = concurrent.futures.ThreadPoolExecutor(max_workers=1, thread_name_prefix="cgroup-library")
        self._resultReady.connect(self._apply_result)

    @Property(bool, notify=changed)
    def running(self):
        return self._running

    @Property(str, notify=changed)
    def status(self):
        return self._status

    @Property(str, notify=changed)
    def summary(self):
        return self._summary

    @Property(int, notify=changed)
    def candidateCount(self):
        return self._candidate_count

    @Property(int, notify=changed)
    def exportedCount(self):
        return self._exported_count

    @Property(int, notify=changed)
    def skippedCount(self):
        return self._skipped_count

    @Property(str, notify=changed)
    def libraryFolder(self):
        return str(self._library_root(self._active_game_key))

    @Property(str, notify=changed)
    def lastOutput(self):
        return self._last_output

    @Property(str, notify=changed)
    def activeGame(self):
        return self._active_game_key

    @Property(QObject, constant=True)
    def creatorCandidateModel(self):
        return self._creator_prompt_model

    @Property(str, notify=changed)
    def creatorPromptSummary(self):
        return self._creator_prompt_summary

    @Property("QVariantList", constant=True)
    def gameTargets(self):
        return [adapter.short_label for adapter in iter_adapters()]

    @Property(str, constant=True)
    def gameTargetHeading(self):
        return "/".join(adapter.short_label for adapter in iter_adapters()) + " save library"

    @Property(str, constant=True)
    def capabilitySummary(self):
        live_games = ", ".join(
            adapter.short_label
            for adapter in iter_adapters()
            if adapter.supports("live_import") and adapter.supports("live_export")
        )
        return (
            f"Run just one game: {live_games}. Import replaces the open template layers. "
            "Export saves the open group as a JSON in Game exports."
        )

    @Slot(str, str, result=bool)
    def supportsOperation(self, game: str, operation: str) -> bool:
        return get_adapter_or_default(game).supports(operation)

    @Slot(str, result=str)
    @Slot(str, str, result=str)
    def offlineImportLabel(self, game: str, store: str = "wgs") -> str:
        adapter = get_adapter_or_default(game)
        if store == "steam" and adapter.key in ("fh4", "fh5"):
            return f"{adapter.short_label} Steam Import (Test)"
        if adapter.key == "fh5":
            return "FH5 Xbox Import (Test)"
        if adapter.supports("offline_import"):
            return f"Offline Import to {adapter.short_label}"
        return f"{adapter.short_label} Offline Import Unavailable"

    @Slot(str, result=str)
    @Slot(str, str, result=str)
    def offlineImportHelp(self, game: str, store: str = "wgs") -> str:
        adapter = get_adapter_or_default(game)
        if store == "steam" and adapter.key == "fh4":
            return (
                "Select one of your own saved Steam vinyl headers. Adds a new vinyl after a verified account backup; "
                "never replaces existing vinyls. Close the game, finish cloud sync and exit Steam first. "
                "Game visibility and cloud synchronization still need in-game testing."
            )
        return get_adapter_or_default(game).offline_import_help

    @Slot()
    @Slot(str)
    def scanSaves(self, game: str = "fh6"):
        self._start_save_scan(game)

    @Slot()
    def extractFh3File(self):
        self._start_save_scan("fh3", choose_file=True)

    @Slot()
    def browseFh3Saves(self):
        if self._closed or self._running:
            return
        cached = self._load_cached_roots("fh3")
        folder = QFileDialog.getExistingDirectory(
            None, "Choose FH3 wgs, profile, or extracted vinyl folder",
            str(cached[0] if cached else Path(os.environ.get("LOCALAPPDATA", str(self.paths.app_root))) / "Packages"),
        )
        if folder and not self._closed:
            self._start_save_scan("fh3", selected_root=Path(folder))

    def _start_save_scan(self, game: str, *, choose_file: bool = False, selected_root: Path | None = None):
        if self._closed or self._running:
            self.log.append("C_group library scan is already running.")
            return
        try:
            adapter = get_adapter(game)
        except ValueError:
            self.log.append("Choose a supported game before scanning saves.", "error")
            return
        game_key = adapter.key
        selected_file = None
        if choose_file:
            selected, _ = QFileDialog.getOpenFileName(
                None, f"Extract a {adapter.short_label} vinyl to KFPS",
                str(self.paths.app_root), "Extracted vinyl (C_group);;All files (*)",
            )
            if not selected or self._closed:
                return
            selected_file = Path(selected)
        self._active_game_key = game_key
        self._running = True
        game_label = self._game_label(game_key)
        self._status = f"Reading {game_label} file" if selected_file else f"Scanning {game_label}"
        self._summary = (f"Reading the selected {game_label} vinyl file..." if selected_file else
                         f"Scanning common {game_label} save folders for individual vinyl group files...")
        self.changed.emit()
        self.log.append(self._summary)
        if adapter.scan_notice:
            self.log.append(adapter.scan_notice)

        self._cancel_event.clear()
        future = (self._executor.submit(self._read_legacy_vinyl_work, selected_file, game_key)
                  if selected_file else self._executor.submit(self._scan_fh3_work, selected_root)
                  if game_key == "fh3" else self._executor.submit(self._scan_work, game_key))
        self._future = future
        future.add_done_callback(self._emit_future_result)

    @Slot(str, result=bool)
    def confirmFm8Creator(self, creator: str) -> bool:
        creator = str(creator or "").strip()
        if not creator:
            self._status = "Profile not saved"
            self._summary = "Choose a valid FM8 creator profile before scanning the offline library."
            self.changed.emit()
            return False
        self._save_creator_profile(creator)
        self._creator_prompt_model.replace([])
        self._creator_prompt_summary = ""
        self._status = "FM8 profile saved"
        self._summary = "FM8 profile confirmed privately. Scanning your vinyl groups..."
        self.changed.emit()
        self.scanSaves("fm8")
        return True

    @Slot()
    def cancelFm8CreatorPrompt(self):
        self._creator_prompt_model.replace([])
        self._creator_prompt_summary = ""
        self._status = "FM8 profile needed"
        self._summary = "FM8 offline library scan waits until you choose the local creator profile once."
        self.changed.emit()

    @Slot(str)
    def installSelectedJsonToFH6(self, json_path: str):
        if self._running:
            self.log.append("C_group folder install is already running.")
            return
        source = Path(str(json_path or ""))
        if not source.is_file():
            self.log.append("Choose a JSON before installing into an FH6 save folder.", "error")
            return

        start = self._suggest_layer_group_dialog_root()
        folder = QFileDialog.getExistingDirectory(
            None,
            "Choose the existing FH6 LayerGroup folder to replace",
            str(start if start and start.exists() else self.paths.app_root),
        )
        if not folder:
            return
        self.installJsonToFH6LayerGroup(str(source), folder)

    @Slot(str)
    def createFH6LayerGroupFromSelectedJson(self, json_path: str):
        self.createLayerGroupFromSelectedJson(json_path, "FH6")

    @Slot(str, str)
    @Slot(str, str, str)
    def createLayerGroupFromSelectedJson(self, json_path: str, game: str = "fh6", store: str = "wgs"):
        if self._closed or self._running:
            self.log.append("C_group folder install is already running.")
            return
        source = Path(str(json_path or ""))
        if not source.is_file():
            self.log.append("Choose a JSON before creating a save-folder vinyl.", "error")
            return
        try:
            adapter = get_adapter(game)
        except ValueError:
            self.log.append("Choose a supported offline import destination.", "error")
            return
        game_key = adapter.key
        game_label = adapter.short_label
        if store not in ("wgs", "steam") or (store == "steam" and game_key not in ("fh4", "fh5")):
            self.log.append("Choose a supported offline import destination.", "error")
            return
        if not adapter.supports("offline_import") or not adapter.offline_import_handler:
            self._status = f"{adapter.short_label} offline import disabled"
            self._summary = adapter.offline_import_summary
            self.changed.emit()
            self.log.append(adapter.offline_import_help, "error")
            return
        destination = None
        if game_key == "fh5":
            try:
                revision = self._source_revision(source)
            except OSError:
                self.log.append("The selected JSON is no longer available. Select it again.", "error")
                return
            label = "Steam" if store == "steam" else "Microsoft Store/Xbox"
            answer = QMessageBox.question(
                None, f"FH5 {label} import (Test)",
                "Add this as a new vinyl? KFPS finds your account and backs it up first. "
                "Existing vinyls are not replaced.\n\n"
                "FH5 can stay open. Avoid saving or syncing during import. "
                "Reopen My Vinyl Groups afterwards to check the result.",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer != QMessageBox.Yes or self._closed:
                return
        elif store == "steam":
            answer = QMessageBox.question(
                None, f"Experimental {game_label} Steam import",
                "This adds a new vinyl and keeps a verified backup of the selected Steam save account. "
                "No existing vinyl, game profile or Steam cloud metadata will be replaced.\n\n"
                f"Close {game_label}, wait for cloud synchronization to finish, then exit Steam. "
                "Next, select the .header file of one of your own saved vinyl groups. "
                "Game visibility and cloud synchronization of new files are not yet confirmed.\n\n"
                "Are the game and Steam closed, and do you want to test this import?",
                QMessageBox.Yes | QMessageBox.No, QMessageBox.No,
            )
            if answer != QMessageBox.Yes or self._closed:
                return
            roots = game_discovery.discover_steam_remote_roots(adapter.save_discovery.steam_app_id)
            selected, _ = QFileDialog.getOpenFileName(
                None, f"Choose your {game_label} Steam vinyl's .header file",
                str(roots[0] if roots else self.paths.app_root), "Steam vinyl header (LayerGroup_*.header)",
            )
            if not selected or self._closed:
                return
            destination = Path(selected)
        self._running = True
        self._active_game_key = game_key
        self._status = "Offline import"
        self._summary = adapter.offline_import_summary
        self.changed.emit()
        self.log.append(f"Offline import: creating a new {game_label} vinyl group in supported local save data...")
        self._pending_fh6_json = source if game_key == "fh6" else None
        self._cancel_event.clear()
        if game_key == "fh5":
            future = self._executor.submit(self._fh5_import_work, source, store, revision=revision)
        elif store == "steam":
            future = self._executor.submit(self._create_steam_layer_group_install_work, source, game_key, destination)
        else:
            future = self._executor.submit(self._create_folder_install_work, Path(source), game_key)
        self._future = future
        future.add_done_callback(self._emit_future_result)

    def _scan_fh3_work(self, selected_root: Path | None = None) -> dict:
        from tools.cgroup.fh3_save_reader import discover_sources
        from tools.cgroup.forza_source_decoder import DecodeError

        roots = ([selected_root] if selected_root is not None else
                 game_discovery.unique_existing_paths(self._default_save_roots("fh3") + self._load_cached_roots("fh3")))
        sources, errors = discover_sources(roots, self._cancel_event.is_set)
        outputs, reused = [], 0

        def check_cancel():
            if self._cancel_event.is_set():
                raise ValueError(f"FH3 scan cancelled. {len(outputs)} completed Library entry(s) retained; "
                                 "game saves unchanged.")

        for source in sources:
            check_cancel()
            try:
                source.verify()
                result = self._read_legacy_vinyl_work(
                    source.payload, "fh3", header_path=source.header,
                    validate_source=source.verify, cache_key=source.cache_key,
                )
                outputs.extend(result["outputs"])
                reused += int(result.get("reused", 0))
            except (OSError, ValueError, DecodeError) as exc:
                check_cancel()
                errors.append(f"{source.payload}: {exc}")
        if outputs:
            self._save_cached_roots(roots, "fh3")
        message = (f"FH3 scan: {len(outputs)} vinyl(s) in Library ({reused} unchanged), "
                   f"{len(errors)} issue(s). Game saves unchanged.")
        if not outputs:
            message = ("No readable FH3 vinyls found. Save an owned vinyl in FH3 and finish cloud sync, "
                       "then scan again, or choose Save folder / Extract file.")
        if errors:
            message += " First issue: " + errors[0]
        return {"ok": True, "game": "fh3", "roots": [str(p) for p in roots],
                "candidates": len(sources), "exported": len(outputs), "skipped": len(errors),
                "outputs": outputs, "issues": errors, "reused": reused, "message": message}

    def _read_legacy_vinyl_work(self, source: Path, game: str, *, header_path: Path | None = None,
                              validate_source=None, cache_key: str = "") -> dict:
        from tools.cgroup.fh3_files import read_vinyl, _check_cancel

        document, report, _ = read_vinyl(source, game, header_path=header_path)
        _check_cancel(self._cancel_event.is_set)
        library = self._library_root(game)
        library.mkdir(parents=True, exist_ok=True)
        name = f"{game}-vinyl-{cache_key or uuid.uuid4().hex[:16]}"
        destination = library / name
        if cache_key and destination.exists():
            target = destination / f"{name}.json"
            if json.loads(target.read_text(encoding="utf-8")) != document:
                raise ValueError("Existing Library entry differs; it was preserved, not overwritten.")
            if validate_source:
                validate_source()
            self._write_preview(target)
            return {"ok": True, "outputs": [str(target)], "reused": 1}
        staging = Path(tempfile.mkdtemp(prefix=".kfps-legacy-", dir=library))
        try:
            raw = json.dumps(document, indent=2)
            (staging / f"{name}.json").write_text(raw, encoding="utf-8")
            if json.loads((staging / f"{name}.json").read_text(encoding="utf-8")) != document:
                raise ValueError("Legacy JSON read-back failed.")
            (staging / f"{name}.report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
            _check_cancel(self._cancel_event.is_set)
            if validate_source:
                validate_source()
            if destination.exists():
                raise FileExistsError("The new Library entry already exists.")
            os.rename(staging, destination)
        finally:
            if staging.exists():
                shutil.rmtree(staging)
        target = destination / f"{name}.json"
        self._write_preview(target)
        return {"ok": True, "game": game, "candidates": 1, "exported": 1, "skipped": 0,
                "outputs": [str(target)], "message": f"Extracted {len(document['shapes'])} {game.upper()} layers "
                "into Library with nested groups. The source file is unchanged."}

    @Slot(str, str)
    def installJsonToFH6LayerGroup(self, json_path: str, target_folder: str):
        if self._closed or self._running:
            self.log.append("C_group folder install is already running.")
            return
        self._running = True
        self._active_game_key = "fh6"
        self._status = "Installing FH6 folder"
        self._summary = "Backing up the selected FH6 LayerGroup folder, then writing a validated C_group."
        self.changed.emit()
        self.log.append("Installing selected JSON into an FH6 LayerGroup folder...")
        self._cancel_event.clear()
        future = self._executor.submit(self._install_work, Path(json_path), Path(target_folder))
        self._future = future
        future.add_done_callback(self._emit_future_result)

    def _emit_future_result(self, future):
        if not self._closed:
            self._resultReady.emit(self._future_result(future))

    def _future_result(self, future):
        from tools.cgroup.fh6_identity import FH6DestinationChoiceRequired

        try:
            return future.result()
        except FH6DestinationChoiceRequired as exc:
            return {"ok": False, "choose_fh6_destination": True, "error": str(exc)}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    @Slot(object)
    def _apply_result(self, result):
        if self._closed:
            return
        if result.get("fh5_accounts"):
            from tools.cgroup.fh5_destination import destination_label

            choices = result["fh5_accounts"]
            labels = [destination_label(item) for item in choices]
            if len(set(labels)) != len(labels):
                labels = [f"{label} / {item.evidence[0][0].parent}" for label, item in zip(labels, choices)]
            label, ok = QInputDialog.getItem(
                None, "FH5 import", "Multiple profiles found. Choose a verified account:",
                labels, 0, False,
            )
            if self._closed:
                return
            if ok and label in labels:
                self._future = self._executor.submit(
                    self._fh5_import_work, result["source"], result["store"], choices[labels.index(label)],
                    revision=result["revision"],
                )
                self._future.add_done_callback(self._emit_future_result)
                return
            result = {"cancelled": True, "message": "FH5 import cancelled. No files were written."}
        if result.get("choose_fh6_destination") and self._pending_fh6_json is not None:
            self._summary = result["error"]
            self._status = "Choose FH6 save folder"
            self.log.append(self._summary)
            self.changed.emit()
            folder = QFileDialog.getExistingDirectory(
                None, "Choose the active FH6 account's current save folder", str(self.paths.app_root)
            )
            if folder and not self._closed:
                self._status = "Offline import"
                self._summary = "Verifying the selected FH6 save account before importing..."
                self._future = self._executor.submit(
                    self._create_fh6_layer_group_install_work, self._pending_fh6_json, Path(folder)
                )
                self._future.add_done_callback(self._emit_future_result)
                self.changed.emit()
                return
            result = {"ok": False, "error": "FH6 import cancelled. No files were written."}
        self._pending_fh6_json = None
        self._running = False
        ok = bool(result.get("ok"))
        self._candidate_count = int(result.get("candidates") or 0)
        self._exported_count = int(result.get("exported") or 0)
        self._skipped_count = int(result.get("skipped") or 0)
        outputs = [str(item) for item in result.get("outputs") or []]
        for issue in (result.get("issues") or [])[:50]:
            self.log.append(str(issue), "warning")
        self._last_output = outputs[0] if outputs else str(result.get("last_output") or "")

        if ok:
            self._status = "Complete"
            self._summary = result.get("message") or (
                f"Scanned {self._candidate_count} candidate(s), exported {self._exported_count}, "
                f"skipped {self._skipped_count}."
            )
            self.log.append(self._summary)
            if result.get("save_details"):
                self.log.append(result["save_details"])
            if outputs:
                self.jsons.refreshLibraryOutputs()
                self.jsons.refreshRecent()
        elif result.get("cancelled"):
            self._status = "Cancelled"
            self._summary = result["message"]
            self.log.append(self._summary)
        else:
            self._status = "Failed"
            self._summary = result.get("error") or "C_group library scan failed."
            self.log.append(self._summary, "error")
        self.changed.emit()

    @Slot()
    def close(self):
        if self._closed:
            return
        self._closed = True
        self._cancel_event.set()
        if self._future is not None:
            self._future.cancel()
        self._executor.shutdown(wait=True, cancel_futures=True)
        discard_queued_events(self)

    @staticmethod
    def _game_key(game: str | None) -> str:
        return get_adapter_or_default(game).key

    @staticmethod
    def _game_label(game_key: str) -> str:
        return get_adapter_or_default(game_key).short_label

    def _library_root(self, game_key: str | None = None) -> Path:
        return self.paths.library_root

    def _root_cache_file(self, game_key: str | None = None) -> Path:
        return self.paths.runtime_root / f"cgroup-library-roots-{self._game_key(game_key)}.json"

    @property
    def _creator_profile_file(self) -> Path:
        return self.paths.runtime_root / "fm8-local-profile.json"

    @classmethod
    def _normalize_creator_name(cls, value: str) -> str:
        return " ".join(str(value or "").replace("\x00", " ").split()).casefold()

    @classmethod
    def _creator_hash(cls, creator: str, salt: str) -> str:
        normalized = cls._normalize_creator_name(creator)
        payload = f"kfps-fm8-local-profile-v1:{salt}:{normalized}".encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    @staticmethod
    def _system_creator_names() -> set[str]:
        return {
            "",
            "forza",
            "forza baselivery",
            "turn 10",
            "turn10",
            "mclaren",
        }

    def _load_creator_profile(self) -> dict[str, str] | None:
        try:
            data = json.loads(self._creator_profile_file.read_text(encoding="utf-8"))
        except Exception:
            return None
        if not isinstance(data, dict) or data.get("format") != "kfps_fm8_local_profile_v1":
            return None
        salt = str(data.get("salt") or "")
        digest = str(data.get("creator_hash") or "")
        if len(salt) < 16 or len(digest) != 64:
            return None
        return {"salt": salt, "creator_hash": digest}

    def _save_creator_profile(self, creator: str) -> None:
        salt = secrets.token_hex(16)
        payload = {
            "format": "kfps_fm8_local_profile_v1",
            "created_utc": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
            "salt": salt,
            "creator_hash": self._creator_hash(creator, salt),
        }
        self._creator_profile_file.parent.mkdir(parents=True, exist_ok=True)
        temp = self._creator_profile_file.with_suffix(".tmp")
        temp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        os.replace(temp, self._creator_profile_file)

    def _creator_matches_profile(self, creator: str, profile: dict[str, str] | None = None) -> bool:
        profile = profile or self._load_creator_profile()
        if not profile:
            return False
        salt = str(profile.get("salt") or "")
        digest = str(profile.get("creator_hash") or "")
        return bool(creator) and self._creator_hash(creator, salt) == digest

    def _fm8_profile_matches_verified_group(self, profile: dict[str, str] | None) -> bool:
        from tools.cgroup.fm8_ownership import assess_fm8_layer_group_files

        if not profile:
            return False
        for source_path in self._discover_save_artifacts(self._default_save_roots("fm8"), "fm8"):
            if not assess_fm8_layer_group_files(source_path).allowed:
                continue
            metadata = self._read_layer_group_metadata(source_path)
            if self._creator_matches_profile(str(metadata.get("creator") or ""), profile):
                return True
        return False

    def _prepare_fm8_creator_prompt(self) -> bool:
        rows = self._fm8_creator_candidate_rows()
        self._creator_prompt_model.replace(rows)
        if rows:
            self._status = "Choose FM8 profile"
            self._summary = "Confirm your local FM8 creator profile once before scanning the offline library."
            self._creator_prompt_summary = (
                "KFPS found multiple creators in the FM8 local cache. Pick your own profile so downloaded/community "
                "vinyls stay hidden from the offline library."
            )
        else:
            self._status = "FM8 profile not found"
            self._summary = "No FM8 creator profiles were found in local save files. Save one vinyl group in FM8, then scan again."
            self._creator_prompt_summary = self._summary
        self.changed.emit()
        self.fm8CreatorPromptRequested.emit()
        return True

    def _fm8_creator_candidate_rows(self) -> list[dict[str, Any]]:
        from tools.cgroup.fm8_ownership import assess_fm8_layer_group_files
        from tools.cgroup.forza_source_decoder import DecodeError, decode_forza_source

        roots = self._default_save_roots("fm8")
        system_names = self._system_creator_names()
        candidates: dict[str, dict[str, Any]] = {}

        def add_creator(creator: str, title: str, kind: str, mtime: float) -> None:
            creator = " ".join(str(creator or "").replace("\x00", " ").split())
            key = self._normalize_creator_name(creator)
            if not key or key in system_names:
                return
            item = candidates.setdefault(
                key,
                {
                    "creator": creator,
                    "layergroups": 0,
                    "liveries": 0,
                    "titles": [],
                    "newest": 0.0,
                },
            )
            if kind == "livery":
                item["liveries"] += 1
            else:
                item["layergroups"] += 1
            if title and len(item["titles"]) < 5:
                item["titles"].append(str(title))
            item["newest"] = max(float(item.get("newest") or 0.0), float(mtime or 0.0))

        for source_path in self._discover_save_artifacts(roots, "fm8"):
            if not assess_fm8_layer_group_files(source_path).allowed:
                continue
            metadata = self._read_layer_group_metadata(source_path)
            try:
                mtime = source_path.stat().st_mtime
            except OSError:
                mtime = 0.0
            add_creator(str(metadata.get("creator") or ""), str(metadata.get("title") or ""), "layergroup", mtime)

        seen_liveries: set[str] = set()
        for root in roots:
            for livery_path in self._targeted_fm8_liveries(root):
                try:
                    resolved = str(livery_path.resolve()).lower()
                except OSError:
                    continue
                if resolved in seen_liveries:
                    continue
                seen_liveries.add(resolved)
                try:
                    decode_forza_source(livery_path, allow_locked=False, game="fm8")
                except DecodeError:
                    continue
                metadata = self._read_layer_group_metadata(livery_path)
                try:
                    mtime = livery_path.stat().st_mtime
                except OSError:
                    mtime = 0.0
                add_creator(str(metadata.get("creator") or ""), str(metadata.get("title") or ""), "livery", mtime)

        now = time.time()
        rows: list[dict[str, Any]] = []
        for item in candidates.values():
            layergroups = int(item.get("layergroups") or 0)
            liveries = int(item.get("liveries") or 0)
            newest = float(item.get("newest") or 0.0)
            score = layergroups + liveries
            if layergroups and liveries:
                score += 8
            if newest and now - newest < 14 * 86400:
                score += 3
            elif newest and now - newest < 60 * 86400:
                score += 1
            detail = f"{layergroups} vinyl group(s), {liveries} design(s)"
            titles = [str(title) for title in item.get("titles") or [] if title]
            if titles:
                detail += " - " + ", ".join(titles[:3])
            rows.append(
                {
                    "creator": str(item.get("creator") or ""),
                    "displayName": str(item.get("creator") or ""),
                    "detailText": detail,
                    "score": score,
                    "recommended": False,
                }
            )
        rows.sort(key=lambda row: (int(row.get("score") or 0), str(row.get("displayName") or "")), reverse=True)
        if rows:
            rows[0]["recommended"] = True
            rows[0]["displayName"] = f"{rows[0]['displayName']}  ·  best guess"
        return rows[:18]

    def _scan_work(self, game_key: str = "fh6") -> dict[str, Any]:
        from tools.cgroup.find_forza_sources import describe_source
        from tools.cgroup.forza_source_decoder import DecodeError, decode_forza_source

        if self._cancel_event.is_set():
            raise concurrent.futures.CancelledError()
        adapter = get_adapter_or_default(game_key)
        if adapter.key == "fh3":
            return self._scan_fh3_work()
        game_key = adapter.key
        game_label = adapter.short_label
        roots = self._default_save_roots(game_key)
        if self.demo:
            return {
                "ok": True,
                "game": game_key,
                "roots": [str(root) for root in roots],
                "candidates": 0,
                "exported": 0,
                "skipped": 0,
                "outputs": [],
            }
        if not roots:
            return {
                "ok": True,
                "game": game_key,
                "roots": [],
                "candidates": 0,
                "exported": 0,
                "skipped": 0,
                "outputs": [],
                "message": f"No common {game_label} save folders were found on this machine.",
            }

        source_paths = self._discover_save_artifacts(roots, game_key)
        ignored_designs = self._count_ignored_designs(roots, game_key)
        if source_paths:
            self._save_cached_roots(self._roots_for_sources(source_paths, game_key), game_key)
        candidates = []
        issues: list[str] = []
        for path in source_paths:
            if self._cancel_event.is_set():
                raise concurrent.futures.CancelledError()
            try:
                candidate = describe_source(
                    path, expected_layers=None, inspect=True, inspect_locked=False, game=game_key
                )
            except OSError as exc:
                candidate = {"file": str(path), "decode": {"ok": False, "error": str(exc)}}
            candidates.append(candidate)
        candidates.sort(key=lambda item: (item.get("_sort_mtime") or 0.0, item.get("file") or ""), reverse=True)

        library_root = self._library_root(game_key)
        library_root.mkdir(parents=True, exist_ok=True)
        self._flatten_legacy_game_library_roots(library_root)
        exported: list[str] = []
        active_entry_names: set[str] = set()
        active_source_keys: set[str] = set()
        skipped = 0
        ignored_restricted_fm8 = 0
        fm8_grouped_sources = 0
        fm8_group_transforms = 0
        fm8_pre_group_records = 0
        fm8_legacy_shape_records = 0

        for source in candidates:
            if self._cancel_event.is_set():
                raise concurrent.futures.CancelledError()
            source_path = Path(str(source.get("file") or ""))
            if not source_path.is_file():
                skipped += 1
                issues.append(f"{source_path}: source is no longer available; previous export retained")
                continue
            fingerprint = self._file_fingerprint(source_path)
            if not fingerprint or fingerprint != source.get("fingerprint"):
                skipped += 1
                issues.append(f"{source_path}: source changed during scan; previous export retained")
                continue
            ownership = assess_offline_source(adapter, source_path)
            if not ownership.allowed:
                skipped += 1
                ignored_restricted_fm8 += 1
                continue
            decode = source.get("decode") or {}
            if not decode.get("ok"):
                skipped += 1
                issues.append(f"{source_path}: {decode.get('error') or 'decode failed'}; previous export retained")
                continue

            try:
                decoded = decode_forza_source(
                    source_path,
                    allow_locked=False,
                    game=adapter.shape_schema.canonical_game,
                )
            except (DecodeError, OSError) as exc:
                skipped += 1
                issues.append(f"{source_path}: {exc}; previous export retained")
                continue

            # Structural warnings mean the export may omit artwork. Identity
            # warnings are informational and do not imply an incomplete decode.
            report = decoded.report
            if report.get("warnings") or any(report.get(key) for key in (
                "incomplete_counted_groups", "missing_counted_children",
                "skipped_counted_children", "unrecognized_byte_count"
            )):
                skipped += 1
                issues.append(f"{source_path}: incomplete or uncertain decode; previous export retained")
                continue

            layers = len(decoded.layers)
            if not adapter.accepts_decoded_source(decoded.source_kind, layers):
                skipped += 1
                continue
            metadata = self._read_layer_group_metadata(source_path)
            if self._file_fingerprint(source_path) != fingerprint:
                skipped += 1
                issues.append(f"{source_path}: source changed during scan; previous export retained")
                continue
            if adapter.save_discovery.ignored_design_kind == "fm8_liveries":
                grouped = int(report.get("group_nodes") or 0)
                if grouped:
                    fm8_grouped_sources += 1
                fm8_group_transforms += int(report.get("non_identity_group_transforms") or 0)
                fm8_pre_group_records += int(report.get("fm8_pre_group_transform_records") or 0)
                fm8_legacy_shape_records += int(report.get("fm8_legacy_shape_records") or 0)
            title = metadata.get("title") or source.get("folder_name") or source_path.parent.name or "Forza LayerGroup"
            metadata["layers"] = layers
            metadata["layer_count"] = layers
            metadata["shape_count"] = layers
            metadata["asset_type"] = "vinyl_group"
            metadata["target_game"] = game_key
            metadata["source_folder"] = source.get("folder_name") or source_path.parent.name
            if ownership.details is not None:
                metadata["ownership_verified"] = True
            display_stem = safe_file_part(str(title), "forza-layergroup")
            try:
                source_key_text = str(source_path.resolve())
            except OSError:
                source_key_text = str(source_path)
            source_key = hashlib.sha1(source_key_text.encode("utf-8", errors="ignore")).hexdigest()[:8]
            entry_name = safe_file_part(f"{display_stem}-{layers}layers-{source_key}-{fingerprint}", "forza-layergroup")
            entry_root = library_root / entry_name
            output_json = entry_root / f"{entry_name}.json"
            report_path = entry_root / f"{entry_name}.report.json"
            manifest_path = entry_root / f"{entry_name}.manifest.json"

            payload = {
                "format": "kfps_forza_save_library_json_v1",
                "source_path": str(source_path),
                "source_kind": decoded.source_kind,
                "target_game": game_key,
                "metadata": metadata,
                "shapes": decoded.layers,
            }
            report_payload = decoded.report
            manifest_payload = {
                "format": "kfps_cgroup_library_manifest_v1",
                "created_utc": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
                "source_path": str(source_path),
                "source_kind": decoded.source_kind,
                "asset_type": "vinyl_group",
                "target_game": game_key,
                "source_modified_utc": source.get("modified_utc"),
                "source_fingerprint": fingerprint,
                "layers": layers,
                "layer_count": layers,
                "shape_count": layers,
                "title": metadata.get("title"),
                "description": metadata.get("description"),
                "creator": metadata.get("creator"),
                "display_name": metadata.get("display_name") or title,
                "source_folder": metadata.get("source_folder"),
                "warnings": decoded.report.get("warnings", [])
                + decoded.report.get("identity_warnings", []),
            }
            entry_root.mkdir(parents=True, exist_ok=True)
            self._write_text_if_changed(output_json, json.dumps(payload, indent=2))
            self._write_text_if_changed(report_path, json.dumps(report_payload, indent=2))
            self._write_text_if_changed(manifest_path, json.dumps(manifest_payload, indent=2))
            self._write_preview(output_json)
            exported.append(str(output_json.resolve()))
            # Only a complete, stable, published replacement authorizes pruning.
            active_source_keys.add(self._source_path_key(source_path))
            active_entry_names.add(entry_name)

        self._prune_non_layergroup_library_entries(
            library_root,
            active_entry_names,
            active_source_keys,
            game_key,
        )

        fm8_message = ""
        if adapter.save_discovery.ignored_design_kind == "fm8_liveries":
            fm8_message = (
                f"; FM8 local-save decoder recovered {fm8_group_transforms} placed group transform(s) "
                f"from {fm8_grouped_sources} grouped save(s), using {fm8_pre_group_records} pre-group transform record(s)"
                + (
                    f", and recovered {fm8_legacy_shape_records} legacy-import shape record(s)"
                    if fm8_legacy_shape_records
                    else ""
                )
            )

        return {
            "ok": True,
            "game": game_key,
            "roots": [str(root) for root in roots],
            "candidates": len(candidates),
            "exported": len(exported),
            "skipped": skipped,
            "ignored_designs": ignored_designs,
            "ignored_restricted_fm8": ignored_restricted_fm8,
            "fm8_grouped_sources": fm8_grouped_sources,
            "fm8_group_transforms": fm8_group_transforms,
            "fm8_pre_group_records": fm8_pre_group_records,
            "fm8_legacy_shape_records": fm8_legacy_shape_records,
            "outputs": exported,
            "issues": issues,
            "message": (
                f"{game_label} save scan complete: scanned {len(candidates)} candidate(s), "
                f"exported {len(exported)}, skipped {skipped}"
                + (f", protected {ignored_restricted_fm8} non-owned FM8 vinyl(s)" if ignored_restricted_fm8 else "")
                + (f", ignored {ignored_designs} design(s)" if ignored_designs else "")
                + fm8_message
                + "."
                + (" First issue: " + issues[0] if issues else "")
            ),
        }

    def _install_work(self, json_path: Path, target_folder: Path) -> dict[str, Any]:
        from tools.cgroup.fh6_identity import account_from_selection, parse_vinyl_header, resolve_creator
        from tools.cgroup.forza_source_decoder import DecodeError, decode_forza_source

        self._check_fh6_import_ready(replacing=True)
        json_path = json_path.resolve()
        target_folder = target_folder.resolve()
        self._validate_fh6_layer_group_target(target_folder)
        if not json_path.is_file():
            raise ValueError(f"JSON does not exist: {json_path}")

        identity = resolve_creator(account_from_selection(target_folder.parent))
        original_header = (target_folder / "header").read_bytes()
        existing_header = parse_vinyl_header(original_header)
        if existing_header.creator_id != identity.account.user_id or existing_header.asset_id == bytes(16):
            raise ValueError("Only a verified local account's existing vinyl can be replaced. Create a new import instead.")
        if any(path.is_symlink() or getattr(path, "is_junction", lambda: False)()
               for path in target_folder.rglob("*")):
            raise ValueError("The target vinyl contains linked files. Choose a normal local vinyl folder.")

        existing_cgroup = target_folder / "C_group"
        try:
            decode_forza_source(existing_cgroup, allow_locked=False, game="fh6")
        except DecodeError as exc:
            raise ValueError(
                "Target folder does not decode as a normal editable FH6 LayerGroup. "
                "Use a disposable user-created group, not a locked/community design."
            ) from exc

        original_cgroup = existing_cgroup.read_bytes()
        temp_folder = Path(tempfile.mkdtemp(prefix=".kfps-fh6-replace-", dir=target_folder.parent))
        rollback = temp_folder.with_name(temp_folder.name + ".rollback")
        installed = False
        try:
            shutil.copytree(target_folder, temp_folder, dirs_exist_ok=True)
            layers, thumb_written, header, payload_digest = self._prepare_fh6_import(
                json_path, temp_folder, identity, asset_id=existing_header.asset_id
            )
            identity.revalidate()
            if (existing_cgroup.read_bytes() != original_cgroup
                    or (target_folder / "header").read_bytes() != original_header):
                raise ValueError("The target FH6 vinyl changed during import. Close FH6 and retry.")
            backup_folder = self._backup_layer_group_folder(target_folder)
            self._check_fh6_import_ready(replacing=True)
            identity.revalidate()
            if (existing_cgroup.read_bytes() != original_cgroup
                    or (target_folder / "header").read_bytes() != original_header):
                raise ValueError("The target FH6 vinyl changed during backup. Close FH6 and retry.")
            os.rename(target_folder, rollback)
            try:
                os.rename(temp_folder, target_folder)
                installed = True
                identity.account.revalidate()
                self._verify_fh6_import(target_folder, layers, header, payload_digest)
            except Exception:
                try:
                    if installed:
                        shutil.rmtree(target_folder)
                    os.rename(rollback, target_folder)
                except OSError as exc:
                    raise RuntimeError(
                        f"FH6 replacement could not be restored automatically. Keep FH6 closed. "
                        f"Your original vinyl backup is at {backup_folder}; rollback folder: {rollback}."
                    ) from exc
                raise
            shutil.rmtree(rollback, ignore_errors=True)
        finally:
            shutil.rmtree(temp_folder, ignore_errors=True)

        thumb_note = "thumbnail refreshed" if thumb_written else "thumbnail unavailable (vinyl data imported completely)"
        return {
            "ok": True,
            "game": "fh6",
            "candidates": 1,
            "exported": 1,
            "skipped": 0,
            "outputs": [],
            "message": (
                f"FH6 folder install complete: wrote {layers} layer(s) into {target_folder.name}; "
                f"backup saved to {backup_folder}; {thumb_note}. Reload FH6's vinyl library/editor to see it."
            ),
        }

    def _create_folder_install_work(self, json_path: Path, game_key: str = "fh6") -> dict[str, Any]:
        adapter = get_adapter_or_default(game_key)
        if not adapter.supports("offline_import") or not adapter.offline_import_handler:
            raise ValueError(adapter.offline_import_help)
        handler = getattr(self, adapter.offline_import_handler, None)
        if not callable(handler):
            raise RuntimeError(
                f"{adapter.short_label} declares offline import but its adapter handler is unavailable."
            )
        return handler(json_path)

    def _create_fh6_layer_group_install_work(self, json_path: Path, destination: Path | None = None) -> dict[str, Any]:
        from tools.cgroup.fh6_identity import resolve_creator, select_account

        self._check_fh6_import_ready()
        json_path = json_path.resolve()
        if not json_path.is_file():
            raise ValueError(f"JSON does not exist: {json_path}")
        roots = self._default_save_roots("fh6") if destination is None else []
        account = select_account(roots, destination=destination)
        identity = resolve_creator(account)
        containers = account.containers

        stamp = datetime.now().strftime("%Y%m%d%H%M%S")
        base_name = f"LayerGroup_0000_{stamp}"
        target_folder = containers / base_name
        suffix = 2
        while target_folder.exists():
            target_folder = containers / f"{base_name}_{suffix}"
            suffix += 1

        temp_folder = Path(tempfile.mkdtemp(prefix=".kfps-fh6-import-", dir=containers))
        installed = False
        try:
            layers, thumb_written, header, payload_digest = self._prepare_fh6_import(json_path, temp_folder, identity)
            self._check_fh6_import_ready()
            identity.revalidate()
            if select_account(roots, destination=destination) != account:
                raise ValueError("The active FH6 save account changed during import. Close FH6 and retry.")
            # rename, not replace: a concurrent import must never overwrite another entry.
            os.rename(temp_folder, target_folder)
            installed = True
            account.revalidate()
            self._verify_fh6_import(target_folder, layers, header, payload_digest)
        except Exception:
            if installed:
                shutil.rmtree(target_folder)
            raise
        finally:
            shutil.rmtree(temp_folder, ignore_errors=True)

        thumb_note = "with a new thumbnail" if thumb_written else "without a thumbnail (vinyl data imported completely)"
        return {
            "ok": True,
            "game": "fh6",
            "candidates": 1,
            "exported": 1,
            "skipped": 0,
            "outputs": [],
            "message": (
                f"Offline import complete: created FH6 LayerGroup folder {target_folder.name} with {layers} layer(s) "
                f"{thumb_note}. "
                "Reload FH6's vinyl library/editor, or restart FH6 if it does not appear."
            ),
        }

    def _check_fh6_import_ready(self, *, replacing: bool = False) -> None:
        if self._cancel_event.is_set():
            raise concurrent.futures.CancelledError("FH6 import cancelled before committing save files.")
        if replacing and any(self._game_process_running(name) for name in get_adapter_or_default("fh6").process_names):
            raise ValueError(
                "Close FH6 before replacing an existing vinyl. Adding a new vinyl through Offline Import "
                "does not require closing the game. No replacement was committed."
            )

    def _prepare_fh6_import(self, json_path: Path, folder: Path, identity, *, asset_id=None):
        from tools.cgroup.cgroup_codec import write_cgroup_file
        from tools.cgroup.fh6_identity import build_vinyl_header
        from tools.cgroup.vinyl_document import encode_vinyl_json

        payload, encoding = encode_vinyl_json(json_path, "fh6")
        _log_offline_encoding(self, encoding)
        write_cgroup_file(folder / "C_group", payload)
        payload_digest = hashlib.sha256((folder / "C_group").read_bytes()).digest()
        layers = encoding["layers"]
        header = build_vinyl_header(
            self._title_for_install_json(json_path), identity.account.user_id, identity.name,
            layers, asset_id=asset_id,
        )
        self._atomic_write_bytes(folder / "header", header)
        # A failed preview must not leave a different vinyl's thumbnail attached.
        (folder / "thumb.webp").unlink(missing_ok=True)
        thumb_written = self._write_save_thumb(json_path, folder / "thumb.webp")
        if not thumb_written:
            (folder / "thumb.webp").unlink(missing_ok=True)
            (folder / "thumb.webp.kfps.tmp").unlink(missing_ok=True)
        self._check_fh6_import_ready()
        self._verify_fh6_import(folder, layers, header, payload_digest)
        return layers, thumb_written, header, payload_digest

    @staticmethod
    def _verify_fh6_import(folder: Path, layers: int, expected_header: bytes, payload_digest: bytes) -> None:
        from tools.cgroup.fh6_identity import parse_vinyl_header
        from tools.cgroup.forza_source_decoder import decode_forza_source

        raw = (folder / "header").read_bytes()
        header = parse_vinyl_header(raw)
        decoded = decode_forza_source(folder / "C_group", allow_locked=False, game="fh6")
        if (raw != expected_header or header.layer_count != layers or len(decoded.layers) != layers
                or decoded.report.get("warnings")
                or hashlib.sha256((folder / "C_group").read_bytes()).digest() != payload_digest):
            raise ValueError("FH6 import verification failed: header and vinyl data do not agree.")

    def _create_fm8_layer_group_install_work(self, json_path: Path) -> dict[str, Any]:
        from tools.cgroup.vinyl_document import encode_vinyl_json
        from tools.cgroup.fm8_identity import build_vinyl_header, parse_vinyl_header
        from tools.cgroup.fm8_ownership import assess_fm8_layer_group_files
        from tools.cgroup.forza_source_decoder import DecodeError, decode_forza_source

        self._check_fm8_import_ready()
        json_path = json_path.resolve()
        if not json_path.is_file():
            raise ValueError(f"JSON does not exist: {json_path}")

        layer_groups_root = self._fm8_layer_groups_root()
        if layer_groups_root is None:
            raise ValueError("No FM8 LayerGroups folder was found. Save one vinyl group in Forza Motorsport first.")
        layer_groups_root.mkdir(parents=True, exist_ok=True)
        source_group = self._latest_fm8_layer_group()
        if source_group is None:
            raise ValueError(
                "No supported locally owned FM8 vinyl header was found. "
                "Save one new vinyl group in Forza Motorsport and try again."
            )
        source_header = source_group / "header"
        source_header_bytes = source_header.read_bytes()
        source_identity = parse_vinyl_header(source_header_bytes, folder_id=uuid.UUID(source_group.name))
        if not assess_fm8_layer_group_files(source_group / "data").allowed:
            raise ValueError("The source FM8 vinyl ownership changed. No new vinyl was installed.")

        folder_name = str(uuid.uuid4())
        target_folder = layer_groups_root / folder_name
        while target_folder.exists():
            folder_name = str(uuid.uuid4())
            target_folder = layer_groups_root / folder_name

        temp_folder = Path(tempfile.mkdtemp(prefix=".kfps-fm8-import-", dir=layer_groups_root))
        target_installed = False
        try:
            payload, encoding = encode_vinyl_json(json_path, target_game="fm8")
            _log_offline_encoding(self, encoding)
            self._atomic_write_bytes(temp_folder / "data", payload)

            title = self._title_for_install_json(json_path)
            expected_layers = encoding["layers"]
            header = build_vinyl_header(source_header_bytes, source_identity.asset_id, title,
                                        expected_layers, uuid.UUID(folder_name))
            self._atomic_write_bytes(temp_folder / "header", header)

            thumb_written = self._write_save_thumb(json_path, temp_folder / "thumbnail", "PNG")
            if not thumb_written:
                (temp_folder / "thumbnail").unlink(missing_ok=True)
                (temp_folder / "thumbnail.kfps.tmp").unlink(missing_ok=True)

            self._check_fm8_import_ready()
            if source_header.read_bytes() != source_header_bytes or not assess_fm8_layer_group_files(source_group / "data").allowed:
                raise ValueError("The source FM8 vinyl changed during import. No new vinyl was installed.")
            if ((temp_folder / "header").read_bytes() != header or (temp_folder / "data").read_bytes() != payload):
                raise ValueError("The staged FM8 vinyl changed before installation.")
            # Never overwrite an existing entry if another process creates this ID.
            os.rename(temp_folder, target_folder)
            target_installed = True
            ownership = assess_fm8_layer_group_files(target_folder / "data")
            if not ownership.allowed:
                raise ValueError("The newly created FM8 vinyl group failed its ownership safety check.")
            try:
                verified = decode_forza_source(target_folder / "data", allow_locked=False, game="fm8")
            except DecodeError as exc:
                raise ValueError("The newly created FM8 vinyl group could not be reopened safely.") from exc
            installed_header = (target_folder / "header").read_bytes()
            installed_identity = parse_vinyl_header(installed_header, folder_id=uuid.UUID(folder_name))
            if (installed_header != header or installed_identity.layer_count != expected_layers
                    or (target_folder / "data").read_bytes() != payload):
                raise ValueError("The new FM8 vinyl header or data changed during installation.")
            if len(verified.layers) != expected_layers or verified.report.get("warnings"):
                raise ValueError(
                    f"The newly created FM8 vinyl group reopened with {len(verified.layers)} layer(s), "
                    f"expected {expected_layers}."
                )
        except Exception:
            if target_installed and target_folder.exists():
                shutil.rmtree(target_folder, ignore_errors=True)
            raise
        finally:
            if temp_folder.exists():
                shutil.rmtree(temp_folder, ignore_errors=True)

        layers = expected_layers
        return {
            "ok": True,
            "game": "fm8",
            "candidates": 1,
            "exported": 1,
            "skipped": 0,
            "outputs": [],
            "message": (
                f"FM8 vinyl files written and verified: {target_folder.name}, {layers} layer(s), "
                f"{'with a new thumbnail' if thumb_written else 'without a thumbnail'}. "
                "Existing FM8 save folders were not modified. Open or refresh Forza Motorsport's vinyl library. "
                "KFPS has verified the saved files, but cannot confirm that the game has loaded them."
            ),
        }

    def _check_fm8_import_ready(self) -> None:
        if self._cancel_event.is_set():
            raise concurrent.futures.CancelledError("FM8 import cancelled before committing save files.")

    def _check_fh5_import(self) -> None:
        if self._cancel_event.is_set():
            raise concurrent.futures.CancelledError("FH5 import cancelled before publishing save files.")

    @staticmethod
    def _source_revision(source: Path) -> tuple[int, ...]:
        info = source.stat()
        return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns

    def _fh5_import_work(
        self, source: Path, store: str, target: Destination | None = None, *, revision: tuple[int, ...] | None = None,
    ) -> dict[str, Any]:
        from tools.cgroup.fh5_destination import discover_destinations

        self._check_fh5_import()
        revision = revision or self._source_revision(source)
        if target is None:
            roots = (self._discover_fh5_steam_roots() if store == "steam"
                     else game_discovery.discover_package_roots(get_adapter("fh5")))
            targets, profiles = discover_destinations(roots, store, self._check_fh5_import)
            if profiles > 1:
                return {"fh5_accounts": targets, "source": source, "store": store, "revision": revision}
            target, = targets
        target.revalidate()
        if self._source_revision(source) != revision:
            raise ValueError("The selected JSON changed. Check the artwork and import it again.")
        if store == "steam":
            return self._create_steam_layer_group_install_work(source, "fh5", target)
        return self._create_fh5_layer_group_install_work(source, target)

    def _prepare_draft_artwork(self, source: Path, game: str) -> tuple[bytes, int, str, bytes]:
        from tools.cgroup.vinyl_document import encode_vinyl_json

        # The encoder, title reader and thumbnail renderer open the JSON separately.
        revision = self._source_revision(source)
        payload, encoding = encode_vinyl_json(source, game)
        _log_offline_encoding(self, encoding)
        title = self._title_for_install_json(source)
        thumbnail = self._render_save_thumb_bytes(source, "PNG")
        if self._source_revision(source) != revision:
            raise ValueError("The selected JSON changed. Check the artwork and import it again.")
        if not thumbnail:
            raise ValueError("A fresh vinyl thumbnail could not be rendered. No save files were changed.")
        return payload, encoding["layers"], title, thumbnail

    def _create_steam_layer_group_install_work(
        self, json_path: Path, game_key: str, destination: Path | SteamVinylTarget | None,
    ) -> dict[str, Any]:
        from tools.cgroup.steam_offline import SteamVinylTarget, create_steam_layer_group, inspect_steam_target

        adapter = get_adapter_or_default(game_key)

        def ready():
            if self._cancel_event.is_set():
                raise concurrent.futures.CancelledError("Steam import cancelled before publishing save files.")
            if game_key != "fh5" and any(self._game_process_running(name) for name in (*adapter.process_names, "steam.exe")):
                raise ValueError(f"Close {adapter.short_label}, finish cloud sync, then exit Steam before offline import.")

        ready()
        if destination is None:
            if game_key == "fh5":
                return self._fh5_import_work(json_path, "steam")
            raise ValueError("Select your own Steam vinyl .header file using the Steam import destination.")
        target = destination if isinstance(destination, SteamVinylTarget) else inspect_steam_target(destination, game_key)
        if target.game != game_key:
            raise ValueError("The Steam account does not match the selected game.")
        payload, count, title, thumbnail = self._prepare_draft_artwork(json_path, game_key)
        result = create_steam_layer_group(
            target, payload=payload, title=title, thumbnail_data=thumbnail,
            expected_layers=count, check_ready=ready,
            backup_root=self.paths.runtime_root / f"{game_key}-steam-import-backups",
        )
        self._save_cached_roots([target.account.parent], game_key)
        if game_key == "fh5":
            return self._fh5_import_result("Steam", count, result.cgroup_path, result.backup_path)
        return {
            "ok": True, "game": game_key, "candidates": 1, "exported": 1, "skipped": 0, "outputs": [],
            "message": (
                f"{adapter.short_label} Steam test import written and verified: {count} layers. "
                f"Destination: {result.cgroup_path}. Safety backup: {result.backup_path}. "
                "Existing saves were not replaced. Start Steam and check My Vinyl Groups in-game; "
                "KFPS cannot confirm native game visibility or cloud synchronization."
            ),
        }

    def _create_fh5_layer_group_install_work(
        self, json_path: Path, destination: Path | FH5WgsTarget | None = None,
    ) -> dict[str, Any]:
        from tools.cgroup.fh5_offline import (
            FH5WgsTarget, build_fh5_vinyl_header, create_fh5_wgs_layer_group, inspect_fh5_wgs_target,
        )

        self._check_fh5_import()
        if destination is None:
            return self._fh5_import_work(json_path, "wgs")
        target = destination if isinstance(destination, FH5WgsTarget) else inspect_fh5_wgs_target(destination)
        payload, count, title, thumbnail = self._prepare_draft_artwork(json_path, "fh5")
        header = build_fh5_vinyl_header(target, title, count)
        result = create_fh5_wgs_layer_group(
            target, payload=payload, header_data=header, thumbnail_data=thumbnail, expected_layers=count,
            backup_root=self.paths.runtime_root / "fh5-offline-import-backups",
            check_ready=self._check_fh5_import, cancel_event=self._cancel_event,
        )
        return self._fh5_import_result("Xbox", count, result.folder_path, result.backup_path)

    @staticmethod
    def _fh5_import_result(store: str, count: int, destination: Path, backup: Path) -> dict[str, Any]:
        return {
            "ok": True, "game": "fh5", "candidates": 1, "exported": 1, "skipped": 0, "outputs": [],
            "save_details": f"FH5 {store} destination: {destination}. Safety backup: {backup}.",
            "message": (
                f"New FH5 {store} vinyl saved and verified ({count} {'layer' if count == 1 else 'layers'}). "
                "Reopen My Vinyl Groups to check. KFPS cannot confirm cloud sync. Backup path in log."
            ),
        }

    def _create_fh4_layer_group_install_work(self, json_path: Path) -> dict[str, Any]:
        from tools.cgroup.cgroup_codec import wrap_payload
        from tools.cgroup.vinyl_document import encode_vinyl_json
        from tools.cgroup.forza_source_decoder import DecodeError, cgroup_to_layers, decode_forza_source
        from tools.cgroup.xbox_wgs import (
            WgsFormatError,
            create_wgs_layer_group,
            find_wgs_slots,
            read_wgs_layer_groups,
        )

        json_path = json_path.resolve()
        if not json_path.is_file():
            raise ValueError(f"JSON does not exist: {json_path}")
        def ready():
            cancel = getattr(self, "_cancel_event", None)
            if cancel is not None and cancel.is_set():
                raise concurrent.futures.CancelledError("FH4 import cancelled before publishing save files.")
            if self._game_process_running("ForzaHorizon4.exe"):
                raise ValueError(
                    "Close FH4 completely before offline import. KFPS will not write Xbox WGS save files while the game is running."
                )

        ready()

        roots = self._default_save_roots("fh4")
        slots = find_wgs_slots(roots)
        if not slots:
            raise ValueError(
                "No FH4 Microsoft Store/Xbox WGS save was found. Start FH4 once, save one user-created vinyl group, "
                "close the game, and try again."
            )

        template = None
        template_error = ""
        for slot in slots:
            try:
                groups = read_wgs_layer_groups(slot)
            except (OSError, WgsFormatError) as exc:
                template_error = str(exc)
                continue
            for group in groups:
                cgroup_path = group.cgroup_path
                if not cgroup_path:
                    continue
                try:
                    decode_forza_source(cgroup_path, allow_locked=False, game="fh4")
                except DecodeError as exc:
                    template_error = str(exc)
                    continue
                template = group
                break
            if template is not None:
                break
        if template is None:
            detail = f" Last parser error: {template_error}" if template_error else ""
            raise ValueError(
                "No normal user-created FH4 vinyl group was found to provide the WGS container structure. "
                "Save one simple vinyl group in FH4, close the game, and scan again." + detail
            )

        payload, encoding = encode_vinyl_json(json_path, target_game="fh4")
        _log_offline_encoding(self, encoding)
        decoded_layers, decoded_report = cgroup_to_layers(payload, game="fh4")
        expected_layers = encoding["layers"]
        if len(decoded_layers) != expected_layers:
            raise ValueError(
                f"FH4 offline import preflight decoded {len(decoded_layers)} layer(s), expected {expected_layers}. "
                "No save files were changed."
            )
        if decoded_report.get("warnings"):
            raise ValueError(
                "FH4 offline import preflight reported an unsafe C_group warning. No save files were changed: "
                + "; ".join(str(item) for item in decoded_report.get("warnings") or [])
            )

        title = self._title_for_install_json(json_path)
        source_header = template.header_path
        if source_header and source_header.is_file():
            header_data = self._rename_header(source_header.read_bytes(), title)
        else:
            header_data = self._build_draft_header(title)
        thumbnail_data = self._render_save_thumb_bytes(json_path, "PNG")
        if not thumbnail_data:
            source_thumbnail = template.thumbnail_path
            if source_thumbnail and source_thumbnail.is_file():
                thumbnail_data = source_thumbnail.read_bytes()
        if not thumbnail_data or not thumbnail_data.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("KFPS could not build a valid FH4 PNG thumbnail. No save files were changed.")

        def verify(cgroup, header, _thumbnail):
            decoded = decode_forza_source(cgroup, allow_locked=False, game="fh4")
            if (len(decoded.layers) != expected_layers or decoded.report.get("warnings")
                    or header.read_bytes() != header_data):
                raise ValueError("FH4 WGS import failed independent reopen verification.")

        result = create_wgs_layer_group(
            template.slot_path,
            template,
            cgroup_data=wrap_payload(payload),
            header_data=header_data,
            thumbnail_data=thumbnail_data,
            backup_root=self.paths.runtime_root / "fh4-offline-import-backups",
            check_ready=ready,
            verify=verify,
        )
        self._save_cached_roots([template.slot_path.parent], "fh4")
        return {
            "ok": True,
            "game": "fh4",
            "candidates": 1,
            "exported": 1,
            "skipped": 0,
            "outputs": [],
            "message": (
                f"FH4 offline import complete: created {result.container_name} with {expected_layers} layer(s). "
                f"The complete pre-import WGS slot is backed up at {result.backup_path}. "
                "Start FH4 and open My Vinyl Groups to verify it."
            ),
        }

    @staticmethod
    def _game_process_running(process_name: str) -> bool:
        wanted = str(process_name).casefold()
        for process in psutil.process_iter(["name"]):
            try:
                if str(process.info.get("name") or "").casefold() == wanted:
                    return True
            except (psutil.Error, OSError, KeyError, TypeError):
                continue
        return False

    @staticmethod
    def _validate_fh6_layer_group_target(target_folder: Path) -> None:
        if not target_folder.is_dir():
            raise ValueError("Choose an existing FH6 LayerGroup folder, not a file.")
        if not target_folder.name.startswith("LayerGroup_"):
            raise ValueError("Target folder must be an existing LayerGroup_* folder.")
        if target_folder.parent.name.lower() != "containersroot":
            raise ValueError("Target LayerGroup must be inside a ContainersRoot save folder.")
        if not (target_folder / "C_group").is_file():
            raise ValueError("Target LayerGroup folder does not contain C_group.")

    def _backup_layer_group_folder(self, target_folder: Path) -> Path:
        root = self.paths.runtime_root / "cgroup-folder-import-backups"
        root.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        base = safe_file_part(f"{target_folder.name}-{stamp}", "LayerGroup-backup")
        backup = root / base
        suffix = 2
        while backup.exists():
            backup = root / f"{base}-{suffix}"
            suffix += 1
        shutil.copytree(target_folder, backup)
        return backup

    def _suggest_layer_group_dialog_root(self) -> Path:
        for root in self._default_save_roots("fh6"):
            if not root.exists():
                continue
            latest = self._latest_layer_group_parent(root)
            if latest:
                return latest
            return root
        return self.paths.app_root

    @classmethod
    def _latest_layer_group_parent(cls, root: Path) -> Path | None:
        latest: tuple[float, Path] | None = None
        for cgroup in cls._discover_save_artifacts([root])[:40]:
            folder = cgroup.parent
            try:
                mtime = cgroup.stat().st_mtime
            except OSError:
                continue
            if latest is None or mtime > latest[0]:
                latest = (mtime, folder.parent if folder.parent.name == "ContainersRoot" else folder)
        return latest[1] if latest else None

    def _latest_fm8_layer_group(self) -> Path | None:
        from tools.cgroup.fm8_identity import parse_vinyl_header
        from tools.cgroup.fm8_ownership import assess_fm8_layer_group_files

        latest: tuple[float, Path] | None = None
        root = self._fm8_layer_groups_root()
        if root is None:
            return None
        for data_file in self._targeted_fm8_layer_groups(root):
            folder = data_file.parent
            if not assess_fm8_layer_group_files(data_file).allowed:
                continue
            try:
                parse_vinyl_header((folder / "header").read_bytes(), folder_id=uuid.UUID(folder.name))
                mtime = data_file.stat().st_mtime
            except (OSError, ValueError):
                continue
            if latest is None or mtime > latest[0]:
                latest = (mtime, folder)
        return latest[1] if latest else None

    def _fm8_layer_groups_root(self) -> Path | None:
        for root in self._default_save_roots("fm8"):
            name = root.name.lower()
            if name == "layergroups" and root.is_dir():
                return root
            candidate = root / "LayerGroups"
            if candidate.is_dir():
                return candidate
        return None

    @classmethod
    def _title_for_install_json(cls, json_path: Path) -> str:
        title = ""
        try:
            data = json.loads(json_path.read_text(encoding="utf-8-sig"))
            if isinstance(data, dict):
                metadata = data.get("metadata")
                if isinstance(metadata, dict):
                    title = str(metadata.get("display_name") or metadata.get("title") or "").strip()
                title = title or str(data.get("name") or "").strip()
        except Exception:
            title = ""
        if not title:
            title = json_path.stem
        title = " ".join(title.replace("\x00", " ").split())
        return title[:64] or "KFPS Import"

    @classmethod
    def _write_or_rename_header(cls, header_path: Path, title: str) -> None:
        if header_path.is_file():
            try:
                original = header_path.read_bytes()
                data = cls._rename_header(original, title)
            except OSError:
                data = b""
            if data:
                cls._atomic_write_bytes(header_path, data)
                return
        cls._atomic_write_bytes(header_path, cls._build_draft_header(title))

    @staticmethod
    def _rename_header(header: bytes, title: str) -> bytes:
        if len(header) < 8:
            return header
        old_length = struct.unpack_from("<I", header, 4)[0]
        old_end = 8 + int(old_length) * 2
        if old_end > len(header):
            return header
        encoded = title.encode("utf-16le")
        output = bytearray(header[:4])
        output.extend(struct.pack("<I", len(title)))
        output.extend(encoded)
        output.extend(header[old_end:])
        if len(output) < len(header):
            output.extend(b"\x00" * (len(header) - len(output)))
        return bytes(output)

    @staticmethod
    def _build_draft_header(title: str) -> bytes:
        now = datetime.now()
        output = bytearray()
        output.extend(struct.pack("<I", 7))
        output.extend(struct.pack("<I", len(title)))
        output.extend(title.encode("utf-16le"))
        output.extend(struct.pack("<I", 0))
        output.extend(struct.pack("<HBB", now.year, now.month, 0))
        field_block = bytearray(16)
        field_block[12] = 2
        output.extend(field_block)
        output.extend(b"\x00" * 8)
        creator = "KFPS"
        output.extend(struct.pack("<I", len(creator)))
        output.extend(creator.encode("utf-16le"))
        output.extend(b"\x00" * 28)
        output.extend(b"\x01\x02")
        output.extend(b"\x00" * 7)
        output.extend(struct.pack("<I", 0))
        output.extend(uuid.uuid4().bytes)
        output.extend(struct.pack("<II", 0, 0))
        output.extend(b"\x00" * 16)
        return bytes(output)

    @staticmethod
    def _atomic_write_bytes(path: Path, data: bytes) -> None:
        temp = path.with_name(f"{path.name}.kfps.tmp")
        temp.write_bytes(data)
        os.replace(temp, path)

    def _write_save_thumb(self, json_path: Path, thumb_path: Path, image_format: str = "WEBP") -> bool:
        try:
            data = self._render_save_thumb_bytes(json_path, image_format)
            if not data:
                return False
            temp = thumb_path.with_name(f"{thumb_path.name}.kfps.tmp")
            thumb_path.parent.mkdir(parents=True, exist_ok=True)
            temp.write_bytes(data)
            os.replace(temp, thumb_path)
            return True
        except Exception:
            try:
                temp = thumb_path.with_name(f"{thumb_path.name}.kfps.tmp")
                if temp.exists():
                    temp.unlink()
            except OSError:
                pass
            return False

    def _render_save_thumb_bytes(self, json_path: Path, image_format: str) -> bytes | None:
        from io import BytesIO

        image = self._save_thumb_source_image(json_path)
        if image is None:
            return None
        image = self._fit_save_thumb(image)
        output = BytesIO()
        format_key = str(image_format or "WEBP").strip().upper()
        if format_key == "PNG":
            image.save(output, "PNG", optimize=True)
        else:
            image.save(output, "WEBP", quality=92, method=6)
        return output.getvalue()

    def _save_thumb_source_image(self, json_path: Path):
        from io import BytesIO

        from PIL import Image
        from json_preview_renderer import render_json_preview

        # Generated thumbnails should use the same geometry renderer as the app
        # preview, but without the checker/background layer the app preview uses.
        max_size = 900 if self._json_looks_generated(json_path) else 512
        preview_data = render_json_preview(json_path, max_size=max_size, transparent_background=True)
        if not preview_data:
            return None
        with Image.open(BytesIO(preview_data)) as image:
            return image.convert("RGBA").copy()

    @staticmethod
    def _fit_save_thumb(image):
        from PIL import Image

        output_size = 256
        resample = Image.Resampling.LANCZOS if hasattr(Image, "Resampling") else Image.LANCZOS
        image = image.convert("RGBA")
        image.thumbnail((output_size, output_size), resample)
        canvas = Image.new("RGBA", (output_size, output_size), (0, 0, 0, 0))
        x = (output_size - image.width) // 2
        y = (output_size - image.height) // 2
        canvas.alpha_composite(image, (x, y))
        return canvas

    def _json_looks_generated(self, json_path: Path) -> bool:
        try:
            resolved = json_path.resolve()
            generated_root = self.paths.generated_root.resolve()
            if resolved == generated_root or generated_root in resolved.parents:
                return True
        except Exception:
            pass

        try:
            data = json.loads(json_path.read_text(encoding="utf-8-sig"))
            shapes = data.get("shapes") if isinstance(data, dict) else None
        except Exception:
            return False
        if not isinstance(shapes, list):
            return False

        generated_types = {1, 2, 8, 16}
        identity_keys = {
            "type_word",
            "typeWord",
            "shape_word",
            "shapeWord",
            "resource_family",
            "resourceFamily",
            "resource_index",
            "resourceIndex",
        }
        for shape in shapes[:80]:
            if not isinstance(shape, dict):
                continue
            if any(key in shape for key in identity_keys):
                continue
            try:
                shape_type = int(shape.get("type"))
            except Exception:
                continue
            if shape_type in generated_types:
                return True
        return False

    @classmethod
    def _discover_save_artifacts(cls, roots: list[Path], game_key: str = "fh6") -> list[Path]:
        return game_discovery.discover_save_artifacts(get_adapter_or_default(game_key), roots)

    @staticmethod
    def _is_xbox_game_save_root(root: Path) -> bool:
        return game_discovery.is_xbox_game_save_root(root)

    @staticmethod
    def _targeted_xbox_layer_groups(root: Path) -> list[Path]:
        return game_discovery.targeted_xbox_layer_groups(root)

    @staticmethod
    def _targeted_fh4_wgs_layer_groups(root: Path) -> list[Path]:
        return game_discovery.targeted_fh4_wgs_layer_groups(root)

    @staticmethod
    def _targeted_fm8_layer_groups(root: Path) -> list[Path]:
        return game_discovery.targeted_fm8_layer_groups(root)

    @staticmethod
    def _targeted_fm8_liveries(root: Path) -> list[Path]:
        return game_discovery.targeted_fm8_liveries(root)

    @classmethod
    def _count_ignored_designs(cls, roots: list[Path], game_key: str) -> int:
        return game_discovery.count_ignored_designs(get_adapter_or_default(game_key), roots)

    @staticmethod
    def _is_fh5_layer_group_candidate(path: Path) -> bool:
        return game_discovery.is_cgroup_candidate(path)

    @staticmethod
    def _bounded_source_walk(
        root: Path,
        max_files: int | None,
        max_seconds: float | None,
        game_key: str = "fh6",
    ) -> list[Path]:
        adapter = get_adapter_or_default(game_key)
        return game_discovery.bounded_source_walk(
            root,
            max_files=max_files,
            max_seconds=max_seconds,
            walk_kind=adapter.save_discovery.walk_kind,
        )

    def _default_save_roots(self, game_key: str | None = None) -> list[Path]:
        adapter = get_adapter_or_default(game_key)
        return game_discovery.discover_save_roots(adapter, self._load_cached_roots(adapter.key),
                                                  on_skip=self._log_skipped_root)

    def _log_skipped_root(self, path: Path, exc: OSError) -> None:
        drive = path.drive if len(path.drive) == 2 and path.drive.endswith(":") else "location"
        code = getattr(exc, "winerror", None) or exc.errno or 0
        self.log.append(f"Save discovery: skipped inaccessible {drive} (error {code}).",
                        "warning", update_status=False)

    @classmethod
    def _is_fh4_save_root(cls, root: Path) -> bool:
        return get_adapter_or_default("fh4").is_save_root(root)

    @classmethod
    def _discover_fh4_save_roots(cls) -> list[Path]:
        adapter = get_adapter_or_default("fh4")
        return game_discovery.unique_existing_paths(
            [*game_discovery.discover_package_roots(adapter), *game_discovery.discover_steam_remote_roots("1293830")]
        )

    @classmethod
    def _is_fh5_save_root(cls, root: Path) -> bool:
        return get_adapter_or_default("fh5").is_save_root(root)

    @classmethod
    def _discover_fh5_save_roots(cls) -> list[Path]:
        adapter = get_adapter_or_default("fh5")
        return game_discovery.unique_existing_paths(
            [*game_discovery.discover_package_roots(adapter), *game_discovery.discover_steam_remote_roots("1551360")]
        )

    @classmethod
    def _discover_fh5_steam_roots(cls) -> list[Path]:
        return game_discovery.discover_steam_remote_roots("1551360")

    @classmethod
    def _discover_steam_remote_roots(cls, app_id: str) -> list[Path]:
        return game_discovery.discover_steam_remote_roots(app_id)

    @classmethod
    def _steam_install_roots(cls) -> list[Path]:
        return game_discovery.steam_install_roots()

    @staticmethod
    def _unique_existing_paths(paths: list[Path]) -> list[Path]:
        return game_discovery.unique_existing_paths(paths)

    @classmethod
    def _discover_xbox_game_save_roots(cls) -> list[Path]:
        return game_discovery.discover_xbox_game_save_roots()

    @staticmethod
    def _windows_drive_roots() -> list[Path]:
        return game_discovery.windows_drive_roots()

    @staticmethod
    def _find_xboxgames_roots(drive: Path) -> list[Path]:
        return game_discovery.find_xboxgames_roots(drive)

    def _load_cached_roots(self, game_key: str | None = None) -> list[Path]:
        try:
            data = json.loads(self._root_cache_file(game_key).read_text(encoding="utf-8"))
        except Exception:
            return []
        roots: list[Path] = []
        for value in data.get("roots", []) if isinstance(data, dict) else []:
            try:
                path = Path(str(value))
            except Exception:
                continue
            roots.append(path)
        return game_discovery.unique_existing_paths(roots, on_skip=self._log_skipped_root)

    def _save_cached_roots(self, roots: list[Path], game_key: str | None = None) -> None:
        unique: list[str] = []
        seen: set[str] = set()
        for root in roots:
            try:
                if not root.exists():
                    continue
                key = str(root.resolve())
            except OSError as exc:
                self._log_skipped_root(root, exc)
                continue
            low = key.lower()
            if low in seen:
                continue
            seen.add(low)
            unique.append(key)
        if not unique:
            return
        try:
            cache_file = self._root_cache_file(game_key)
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(
                json.dumps(
                    {
                        "format": "kfps_cgroup_library_roots_v2",
                        "game": self._game_key(game_key),
                        "updated_utc": datetime.utcnow().replace(microsecond=0).isoformat() + "Z",
                        "roots": unique,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
        except OSError:
            pass

    @staticmethod
    def _roots_for_sources(source_paths: list[Path], game_key: str = "fh6") -> list[Path]:
        return game_discovery.roots_for_sources(get_adapter_or_default(game_key), source_paths)

    @staticmethod
    def _file_fingerprint(path: Path) -> str:
        digest = hashlib.sha256()
        try:
            with path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
        except OSError:
            return ""
        return digest.hexdigest()[:12]

    def _write_preview(self, json_path: Path) -> None:
        preview_path = json_path.with_suffix(".preview.png")
        try:
            if preview_path.is_file() and preview_path.stat().st_mtime_ns >= json_path.stat().st_mtime_ns:
                return
        except OSError:
            pass
        try:
            from json_preview_renderer import render_json_preview

            data = render_json_preview(json_path, max_size=900)
            if data:
                preview_path.write_bytes(data)
                return
        except Exception:
            pass
        self.preview.preview_for_json(json_path, "exported")

    @staticmethod
    def _write_text_if_changed(path: Path, text: str) -> None:
        text = text + "\n"
        try:
            if path.is_file() and path.read_text(encoding="utf-8") == text:
                return
        except Exception:
            pass
        path.write_text(text, encoding="utf-8")

    @classmethod
    def _read_layer_group_metadata(cls, source_path: Path) -> dict[str, Any]:
        header_path = cls._metadata_header_path(source_path)
        strings = cls._extract_header_strings(header_path)
        generic_titles = {"Forza", "Forza BaseLivery"}
        meaningful = [item for item in strings if item not in generic_titles]
        title = source_path.parent.name
        description = ""
        creator = ""
        title_from_fm8_header = False
        if source_path.name.lower() == "data":
            fm8_title = cls._extract_fm8_header_title(header_path)
            if fm8_title and fm8_title not in generic_titles:
                title = fm8_title
                title_from_fm8_header = True
        if title_from_fm8_header:
            remaining = [item for item in meaningful if item != title]
            if len(remaining) >= 2:
                description = remaining[0]
                creator = remaining[1]
            elif len(remaining) == 1:
                creator = remaining[0]
        elif strings and strings[0] not in generic_titles and meaningful:
            title = meaningful[0]
            if len(meaningful) >= 3:
                description = meaningful[1]
                creator = meaningful[2]
            elif len(meaningful) == 2:
                creator = meaningful[1]
        elif meaningful:
            creator = meaningful[-1]
        return {
            "title": title,
            "display_name": title,
            "description": description,
            "creator": creator,
            "asset_type": "vinyl_group",
            "header_strings": meaningful[:6],
        }

    @staticmethod
    def _metadata_header_path(source_path: Path) -> Path:
        direct = source_path.parent / "header"
        if direct.is_file():
            return direct
        try:
            from tools.cgroup.xbox_wgs import logical_wgs_sibling

            wgs_header = logical_wgs_sibling(source_path, "header")
            if wgs_header and wgs_header.is_file():
                return wgs_header
        except (OSError, ValueError):
            pass
        name = source_path.name
        lower = name.lower()
        for suffix in (".c_group", ".c_livery", ".data"):
            if lower.endswith(suffix):
                base = name[: -len(suffix)]
                sibling = source_path.with_name(base + ".header")
                if sibling.is_file():
                    return sibling
                break
        return direct

    @staticmethod
    def _extract_header_strings(header_path: Path) -> list[str]:
        if not header_path.is_file():
            return []
        try:
            data = header_path.read_bytes()
        except OSError:
            return []
        strings: list[str] = []
        seen: set[str] = set()
        for offset in range(4, max(4, len(data) - 8)):
            length = struct.unpack_from("<I", data, offset)[0]
            if not 3 <= length <= 96:
                continue
            start = offset + 4
            end = start + length * 2
            if end > len(data):
                continue
            try:
                value = data[start:end].decode("utf-16le")
            except UnicodeDecodeError:
                continue
            value = CGroupLibraryService._clean_header_string(value)
            if not value or value in seen:
                continue
            seen.add(value)
            strings.append(value)
        return strings

    @staticmethod
    def _extract_fm8_header_title(header_path: Path) -> str:
        if not header_path.is_file():
            return ""
        try:
            data = header_path.read_bytes()
        except OSError:
            return ""
        if len(data) < 8:
            return ""
        try:
            length = struct.unpack_from("<I", data, 4)[0]
        except struct.error:
            return ""
        if not 1 <= length <= 96:
            return ""
        start = 8
        end = start + length * 2
        if end > len(data):
            return ""
        try:
            return CGroupLibraryService._clean_header_string(data[start:end].decode("utf-16le"), minimum_length=1)
        except UnicodeDecodeError:
            return ""

    @staticmethod
    def _clean_header_string(value: str, minimum_length: int = 3) -> str:
        if any(not (char.isprintable() or char.isspace()) for char in value):
            return ""
        value = " ".join(value.replace("\x00", " ").split())
        if len(value) < minimum_length:
            return ""
        ascii_count = sum(1 for char in value if char.isascii() and (char.isalnum() or char in " _-.?!'#/&()+,:"))
        if ascii_count < max(1, min(3, minimum_length)):
            return ""
        if ascii_count / max(len(value), 1) < 0.65:
            return ""
        printable_count = sum(1 for char in value if char.isprintable())
        if printable_count / max(len(value), 1) < 0.85:
            return ""
        return value[:120]

    @staticmethod
    def _flatten_legacy_game_library_roots(library_root: Path) -> None:
        for game_folder in ("fh6", "fh5", "fh4", "fm8"):
            legacy_root = library_root / game_folder
            if not legacy_root.is_dir():
                continue
            try:
                entries = [item for item in legacy_root.iterdir() if item.is_dir()]
            except OSError:
                continue
            for entry in entries:
                target = library_root / entry.name
                if target.exists():
                    suffix = 2
                    while (library_root / f"{entry.name}-{suffix}").exists():
                        suffix += 1
                    target = library_root / f"{entry.name}-{suffix}"
                try:
                    shutil.move(str(entry), str(target))
                except OSError:
                    continue
            try:
                legacy_root.rmdir()
            except OSError:
                pass

    @staticmethod
    def _source_path_key(path: Path | str) -> str:
        try:
            return str(Path(path).resolve()).casefold()
        except OSError:
            return str(path).casefold()

    @staticmethod
    def _prune_non_layergroup_library_entries(
        library_root: Path,
        active_entry_names: set[str],
        active_source_keys: set[str],
        game_key: str | None = None,
    ) -> None:
        if not library_root.is_dir():
            return
        scan_game_key = CGroupLibraryService._game_key(game_key)
        for entry in library_root.iterdir():
            if not entry.is_dir():
                continue
            manifest_paths = sorted(entry.glob("*.manifest.json"))
            if not manifest_paths:
                continue
            try:
                manifest = json.loads(manifest_paths[0].read_text(encoding="utf-8"))
            except Exception:
                continue
            source_path = Path(str(manifest.get("source_path") or ""))
            source_folder = str(manifest.get("source_folder") or source_path.parent.name)
            source_kind = str(manifest.get("source_kind") or "").lower()
            target_game = CGroupLibraryService._game_key(str(manifest.get("target_game") or "fh6"))
            if target_game != scan_game_key:
                continue
            adapter = get_adapter_or_default(target_game)
            is_layer_group = adapter.is_library_artifact(source_path, source_folder, source_kind)
            source_was_rescanned = CGroupLibraryService._source_path_key(source_path) in active_source_keys
            superseded = source_was_rescanned and entry.name not in active_entry_names
            if not is_layer_group or superseded:
                try:
                    shutil.rmtree(entry)
                except OSError:
                    pass
