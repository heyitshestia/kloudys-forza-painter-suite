from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from datetime import datetime
from hashlib import file_digest
from pathlib import Path
from queue import Empty
from threading import Event
from time import monotonic
from uuid import uuid4

import psutil
from PySide6.QtCore import QObject, Property, QProcess, QProcessEnvironment, QTimer, Signal, Slot

from game_adapters import LiveGameDetectionError, detect_single_running_game
from fh6_rtti_registry import EXPECTED_CALIBRATION_COUNTS, PROFILE_PIN_ENV
from live_memory_locator.fh6_recovery import (
    FORCE_LOCAL_RECOVERY_ENV,
    force_local_recovery_requested,
)

from .app_paths import AppPaths
from .fh6_build_preflight import (
    ApprovalClient, ApprovalDiagnostic, ApprovalIssue, BuildSourceUnavailable, TemporaryOutage,
    approval_diagnostic, running_build,
)
from .json_service import JsonService
from .log_service import LogService
from .lifecycle import discard_queued_events
from tools.fh6_rtti_calibrator.fh6_build_identity import TrialTarget, file_handle_stamp
from .fh6_calibration import Calibration
from . import fh6_admin


class _ChangedRequest(Exception):
    pass


def _birth(pid):
    value = psutil.Process(pid).create_time()
    if not value > 0:
        raise ValueError("Missing process incarnation")
    return value


def _input_stamp(path):
    if path:
        resolved = Path(path).resolve(strict=True)
        with resolved.open("rb") as stream:
            # A same-size JSON rewrite can preserve all Windows timestamps.
            stamp = file_handle_stamp(stream)
            digest = file_digest(stream, "sha256").digest()
            if file_handle_stamp(stream) != stamp:
                raise ValueError("Selected input changed while reading")
            return resolved, stamp, digest
    return None


@dataclass(frozen=True)
class _Pending:
    target: object
    birth: float
    args: tuple
    status: str
    source: str
    source_stamp: tuple | None

    def verify(self):
        if _birth(self.target.pid) != self.birth or _input_stamp(self.source) != self.source_stamp:
            raise _ChangedRequest


class TransferService(QObject):
    changed = Signal()

    def __init__(self, paths: AppPaths | None, log: LogService, jsons: JsonService | None, parent=None,
                 *, calibration_only=False):
        super().__init__(parent)
        self._calibration_only = calibration_only
        self._closed = False
        self._trace_id = ""
        self._trace_build = None
        self._trace_start = 0.0
        self.last_calibration_issue = ("cancelled", 0)
        self.paths = paths
        self.log = log
        self.jsons = jsons
        self._running = False
        self._approval = None if calibration_only else ApprovalClient(paths.runtime_root)
        self._checks = ThreadPoolExecutor(max_workers=1, thread_name_prefix="fh6-status")
        self._check = None
        self._cancel_check = None
        self._gate = ""
        self._gate_detail = ""
        self._build = None
        self._saw_lease = False
        self._guide = self._confirm = None
        self._community_job = False
        self._wizard = False
        self._step = 0
        self._results = None
        self._pending_transfer = None
        self._gate_timer = QTimer(self)
        self._gate_timer.setSingleShot(True)
        self._gate_timer.timeout.connect(self._tick_gate)
        self._status = "Ready"
        self._output_draft = {}
        self._operation = ""
        self._pending_output = ""
        self._last_output = ""
        self._buffer = b""
        self._live_log_lines: list[str] = []
        self._pending_live_lines: list[str] = []
        self._live_log = "Import/export log appears here."
        self._full_log_path = ""
        self._full_log_handle = None
        self._force_fh6_recovery_pending = force_local_recovery_requested()
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.MergedChannels)
        self._process.readyReadStandardOutput.connect(self._read)
        self._process.finished.connect(self._finished)
        self._process.started.connect(self._process_started)
        self._process.errorOccurred.connect(self._process_error)
        self._live_timer = QTimer(self)
        self._live_timer.setInterval(160)
        self._live_timer.timeout.connect(self._flush_live_log)
        self._startup_timer = QTimer(self)
        self._startup_timer.setSingleShot(True)
        self._startup_timer.setInterval(5000)
        self._startup_timer.timeout.connect(self._startup_timed_out)
        if self._force_fh6_recovery_pending:
            self.log.append(
                "FH6 local compatibility recovery test is armed for the first FH6 live transfer."
            )

    @Property(bool, notify=changed)
    def running(self):
        return self._running or bool(self._gate)

    @Property(str, notify=changed)
    def activeOperation(self):
        return self._operation if self._running else ""

    @Property(str, notify=changed)
    def preflightState(self):
        return self._gate

    @Property(str, notify=changed)
    def preflightDetail(self):
        return self._gate_detail

    @Property(bool, notify=changed)
    def calibrationOpen(self):
        return self._wizard

    @Property("QVariantList", constant=True)
    def calibrationCounts(self):
        return list(EXPECTED_CALIBRATION_COUNTS)

    @Property(int, notify=changed)
    def calibrationStep(self):
        return self._step

    @Property(bool, notify=changed)
    def calibrationRetry(self):
        return bool(self._gate == "step" and self._guide and self._guide.retrying)

    @Property(bool, notify=changed)
    def calibrationResultsReady(self):
        return self._results is not None

    @Slot()
    def openCalibrationResults(self):
        if self._results and self._results.is_dir():
            from PySide6.QtCore import QUrl
            from PySide6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._results)))

    @Property(str, notify=changed)
    def status(self):
        return self._status

    @Property(str, notify=changed)
    def lastOutput(self):
        return self._last_output

    @Slot(result=bool)
    def viewExport(self):
        if self._closed or self.running or not self._last_output:
            return False
        if self.jsons.revealOutput(self._last_output, 2):
            return True
        self._last_output = ""
        self._set_live_log(["The exported file is no longer available. Check Game exports."])
        return False

    @Property(str, notify=changed)
    def liveLog(self):
        return self._live_log

    # The Outputs page can be unloaded. Keep its controls for this session only.
    @Slot(result="QVariantMap")
    def outputDraft(self):
        return dict(self._output_draft)

    @Slot("QVariantMap")
    def rememberOutputDraft(self, draft):
        self._output_draft = dict(draft)

    @Slot(str, int, bool)
    def importJson(self, path, layers, clear_unused):
        if self._closed or self.running or self._calibration_only:
            return
        if not path or not Path(path).is_file():
            self.log.append("Select a JSON before importing.", "warning")
            return
        target = self._live_target_for_count(layers)
        if target is None:
            return
        adapter = target.adapter
        if not adapter.supports("live_import"):
            self.log.append(f"{adapter.short_label} online import is not supported.", "warning")
            return
        args = [
            "import",
            "--game",
            adapter.bridge_key,
            "--pid",
            str(target.pid),
            "--layer-count",
            str(layers),
            "--json",
            path,
        ]
        if clear_unused:
            args.append("--clear-unused")
        self._request_transfer(target, args, f"Importing JSON into {adapter.short_label}")

    @Slot(int)
    def exportJson(self, layers):
        if self._closed or self.running or self._calibration_only:
            return
        target = self._live_target_for_count(layers)
        if target is None:
            return
        adapter = target.adapter
        if not adapter.supports("live_export"):
            self.log.append(f"{adapter.short_label} online export is not supported.", "warning")
            return
        self._request_transfer(
            target,
            [
                "export",
                "--game",
                adapter.bridge_key,
                "--pid",
                str(target.pid),
                "--layer-count",
                str(layers),
            ],
            f"Exporting current {adapter.short_label} group",
        )

    def _trace(self, stage, outcome, step=None, *, store="unknown", diagnostic=None):
        if not self._trace_id:
            return
        now = monotonic()
        build = self._trace_build
        try:
            self.log.calibration_event(stage, outcome, attempt=self._trace_id,
                                       store=build.storefront if build else store,
                                       version=build.game_build if build else "unknown",
                                       step=self._step if step is None else step,
                                       diagnostic=diagnostic,
                                       elapsed_ms=round((now - self._trace_start) * 1000))
        except Exception:
            pass  # Diagnostics must not interrupt a transfer or leave a reservation behind.
        if outcome != "retry":
            self._trace_start = now

    def _request_transfer(self, target, args, status):
        self._trace_id = ""
        if target.adapter.key != "fh6":
            self._start(args, status)
            return
        self._trace_id = uuid4().hex[:8]
        self._trace_build = None
        self._trace_start = monotonic()
        self._trace(args[0], "started")
        self._live_log_lines.clear()
        self._pending_live_lines.clear()
        source = args[args.index("--json") + 1] if "--json" in args else ""
        try:
            self._pending_transfer = _Pending(target, _birth(target.pid), tuple(args), status,
                                              source, _input_stamp(source))
        except (ValueError, OSError, psutil.Error):
            self._trace("identity", "failed")
            self._end_gate("Live transfer blocked", "Cannot identify the selected process or input. Start a new transfer.")
            return
        self._gate = "checking"
        self._status = "Checking FH6 build"
        self._cancel_check = Event()
        self._submit_check()
        self._gate_message("Checking the running FH6 build against the shared registry.")

    def _gate_message(self, message):
        self._gate_detail = message
        self._set_live_log([message])

    def _submit_check(self):
        self._trace_start = monotonic()
        self._check = self._checks.submit(self._lookup, self._pending_transfer, self._build, self._cancel_check)
        self._gate_timer.start(100)

    def _lookup(self, pending, expected_build, cancelled):
        pending.verify()
        build = running_build(pending.target, cancelled, transfer=True, previous=expected_build)
        if expected_build is not None and build != expected_build:
            raise _ChangedRequest
        if cancelled.is_set():
            raise ValueError("Cancelled")

        def recheck():
            pending.verify()
            if cancelled.is_set():
                raise _ChangedRequest
            current = running_build(pending.target, cancelled, transfer=True, previous=build)
            if current != build or cancelled.is_set():
                raise _ChangedRequest

        # Retry only the read-only approval lookup. Never replay a transfer,
        # calibration, or a request rejected by the server.
        retried = None
        while True:
            try:
                state = self._approval.check(build)
                break
            except Exception as exc:
                problem = approval_diagnostic(exc, self._approval.endpoint)
                headers = getattr(exc.__cause__, "headers", None)
                if isinstance(exc, TemporaryOutage) and retried is None and not (headers and headers.get("Retry-After")):
                    if cancelled.wait(0.75):
                        raise _ChangedRequest
                    recheck()
                    retried = problem
                    continue
                if isinstance(exc, ApprovalIssue):
                    state = "unavailable" if exc.state in ("disabled", "no_trial") else exc.state
                else:
                    state = "cached_offline" if self._approval.has_exact_cache(build) else "unavailable"
                return build, state, "", retried, problem
        if state == "trial":
            try:
                state = self._approval.try_previous(build, pending.target.pid, cancelled, recheck)
            except ApprovalIssue as exc:
                endpoint = "cache" if exc.state == "storage" else "trial"
                return build, "unavailable", "", retried, ApprovalDiagnostic(endpoint, exc.state)
        elif state in ("approved", "community", "candidate", "last_known", "unknown", "in_progress"):
            try:
                recheck()
            except Exception:
                self._approval.pin = ""
                raise
        return build, state, self._approval.pin, retried, None

    def _tick_gate(self):
        if self._closed or not self._gate:
            return
        if self._check is None:
            if self._gate == "waiting":
                self._submit_check()
            return
        if self._guide is not None:
            self._tick_calibration()
            return
        if not self._check.done():
            self._gate_timer.start(100)
            return
        future, self._check = self._check, None
        self._gate_timer.stop()
        if self._gate == "admin_running":
            self._finish_admin(future)
            return
        retried = problem = None
        try:
            self._build, state, pin, retried, problem = future.result()
        except (_ChangedRequest, psutil.NoSuchProcess, FileNotFoundError):
            self._trace("identity", "changed")
            self._end_gate("Request changed", "The selected game or input changed. Start a new transfer.")
            return
        except BuildSourceUnavailable as exc:
            self._trace("identity", exc.reason, store=exc.store)
            self._end_gate("FH6 source unavailable", str(exc))
            return
        except Exception:
            state = "unavailable"
            problem = ApprovalDiagnostic("identity", "unexpected")

        self._trace_build = self._build
        if isinstance(self._build, TrialTarget):
            self._trace("identity", "unverified")
        if retried:
            self._trace("lookup", "retry", diagnostic=retried)
        self._trace("lookup", state, diagnostic=problem)
        missing = state in ("unknown", "stale")
        if (state in ("approved", "community", "candidate", "last_known", "compatible") and pin) or (missing and self._gate == "handoff_check"):
            pending = self._pending_transfer
            if not self._request_unchanged():
                return
            if missing:
                self._begin_calibration()
                return
            if self._gate in ("handoff_check", "admin_recheck"):
                admin_return = self._gate == "admin_recheck"
                self._gate = "resume_choice"
                self._status = "Calibration available" if admin_return else "Calibration not started"
                detail = ("The previous calibration now matches your game." if state == "compatible"
                          else "An exact transfer profile is available.")
                self._gate_message(detail + " Resume the original transfer or cancel.")
                return
            store = "Steam" if self._build.storefront == "steam" else "Xbox PC"
            self._reset_gate()
            self._community_job = state == "community"
            status = pending.status
            if state == "last_known":
                status += " (relay unavailable; recent exact cached approval)"
            if state == "community":
                status += " (checking community calibration)"
            if state == "compatible":
                status += " (previous calibration verified locally)"
            if state == "candidate":
                status += f" (version unavailable; trying the latest {store} calibration, then local recovery if needed)"
            args = list(pending.args)
            if pending.source:
                args[args.index("--json") + 1] = str(pending.source_stamp[0])
            self._start(args, status, pin=pin)
            return
        if state in ("ambiguous", "unavailable", "cached_offline", "denied", "invalid", "mismatch"):
            self._wizard = False
            self._gate = "retry"
            self._status = "FH6 approval unavailable"
            if state in ("unavailable", "cached_offline") and problem:
                detail = problem.message()
                if state == "cached_offline":
                    detail += " An exact accepted profile is cached but cannot be used right now."
                self._gate_message(detail)
                return
            detail = {"ambiguous": "The registry has conflicting approvals.",
                      "denied": "The relay denied the request. Cached approval is not usable.",
                      "invalid": "The relay returned invalid approval data. No profile was accepted.",
                      "mismatch": "The returned build or profile revision did not match. No profile was accepted.",
                      "cached_offline": "An exact accepted profile is cached. Current approval could not be verified.",
                      "unavailable": "Could not verify the exact build and its current approval."}[state]
            self._gate_message(detail + " Retry to recheck this transfer, or cancel.")
        elif state == "in_progress" or (self._gate == "waiting" and not self._saw_lease):
            new_holder = state == "in_progress" and not self._saw_lease
            self._saw_lease |= state == "in_progress"
            if self._gate != "waiting" or new_holder:
                self._enter_wait(held=self._saw_lease)
            else:
                self._gate_timer.start(30000)
        else:
            self._saw_lease = False
            self._gate = "missing"
            self._status = "Calibration needed"
            store = "Steam" if self._build.storefront == "steam" else "Xbox PC"
            reason = ("The previous calibration no longer matches this build. " if state == "stale"
                      else "There is no calibration to check yet. ")
            self._gate_message(reason + f"Run a six-step calibration for FH6 {self._build.game_build} ({store})? "
                               "KFPS shares the result automatically, not your artwork. "
                               "If administrator access is required, Windows may show a UAC prompt.")

    def _request_unchanged(self):
        pending = self._pending_transfer
        try:
            pending.verify()
            if pending.source and Path(self.jsons.selectedPath).resolve(strict=True) != pending.source_stamp[0]:
                raise _ChangedRequest
        except (_ChangedRequest, ValueError, TypeError, OSError, psutil.Error):
            self._end_gate("Request changed", "The selected game or input changed. Start a new transfer.")
            return False
        return True

    @Slot()
    def calibrationHandoff(self):
        if self._gate != "missing" or self._calibration_only:
            return
        self._gate = "handoff_check"
        self._status = "Checking calibration availability"
        self._submit_check()
        self._gate_message("Checking whether someone else has already calibrated this version.")

    @Slot()
    def requestAdminCalibration(self):
        if self._gate != "admin_required" or self._calibration_only or not self._request_unchanged():
            return
        self._wizard = False
        self._trace("helper", "started")
        self._gate = "admin_running"
        self._status = "Waiting for the calibrator"
        self._check = self._checks.submit(fh6_admin.launch_calibrator, self._pending_transfer,
                                         self._build, self._cancel_check)
        self._gate_timer.start(100)
        self._gate_message("Check the Windows UAC prompt, then follow the separate calibration window.")

    def _finish_admin(self, future):
        try:
            state = future.result()
        except Exception:
            state = "launch_failed"
        if isinstance(state, tuple):
            reason, step = state
            self._trace("helper", reason, step)
            detail = {
                "access_denied": "Windows still denied access. Use Game saves instead.",
                "changed": "The original game or artwork changed. Start a new transfer.",
                "upload_failed": "Could not confirm the upload. Check again before repeating the calibration.",
                "cancelled": "Calibration cancelled. No transfer started.",
            }.get(reason, "Calibration stopped. No transfer started. You can include details in Report a Problem.")
            self._end_gate("Calibration stopped", detail)
            return
        self._trace("helper", state)
        if state == "published":
            if not self._request_unchanged():
                return
            self._gate = "admin_recheck"
            self._status = "Checking calibration"
            self._gate_message("Verifying the result for the original game and build.")
            self._submit_check()
        elif state == "waiting":
            self._saw_lease = True
            self._enter_wait(held=True)
        else:
            reason = {"cancelled": "Calibration cancelled. No transfer started.",
                      "access_denied": "Windows still denied access. Use Game saves instead.",
                      "changed": "The original game or artwork changed. Start a new transfer."}
            self._end_gate("Calibration stopped", reason.get(state,
                           "Could not open the administrator calibrator. Use Game saves instead."))

    def startStandaloneCalibration(self, pending, build):
        if not self._calibration_only or self.running or self._closed:
            raise RuntimeError("Not a standalone calibration window")
        self._pending_transfer = pending
        self._build = build
        self._cancel_check = Event()
        self._begin_calibration()

    @Slot()
    def restartCalibration(self):
        if not self._wizard or self._gate not in ("step", "calibration_failed"):
            return
        self._trace("wizard", "restart")
        self._cancel_check.set()
        self._cancel_check = Event()
        self._guide = self._confirm = self._check = None
        self._step = 0
        self._results = None
        self._live_log_lines.clear()
        if self._calibration_only:
            self._begin_calibration()
        else:
            self._gate = "missing"
            self.calibrationHandoff()

    @Slot()
    def closeCalibration(self):
        if not self._wizard:
            return
        if self._gate == "resume_choice":
            self._wizard = False
            self.changed.emit()
        else:
            self.cancelPreflight()

    def _begin_calibration(self):
        self.last_calibration_issue = ("cancelled", 0)
        self._trace("wizard", "started", 0)
        self._wizard = True
        self._live_log_lines.clear()
        self._gate = "preparing"
        self._status = "Checking FH6 and publication access..."
        results = None if self._calibration_only else self.paths.runtime_root / "fh6-rtti" / "calibration-results"
        self._guide = Calibration(self._pending_transfer, self._build, self._cancel_check, results)
        if self._approval is not None:
            self._guide.rejected = self._approval.rejected
        self._check = self._checks.submit(self._guide.run)
        self._gate_timer.start(100)
        self._gate_message("Checking FH6 and publication access...")

    def _tick_calibration(self):
        if not self._check.done():
            try:
                step, count, self._confirm, retrying = self._guide.steps.get_nowait()
            except Empty:
                pass
            else:
                if step:
                    if self._step:
                        self._trace("check", "unverified" if retrying else "accepted")
                    self.last_calibration_issue = ("unverified" if retrying else "cancelled", step)
                    self._gate = "step"
                    self._step = step
                    self._status = "This step was not accepted" if retrying else f"Step {step} of 6"
                    if retrying:
                        detail = ("Use one flat, ungrouped test template and retry." if step == 1
                                  else "Retry on the same template. If you switched templates, select Start over.")
                    elif step == 1:
                        detail = "FH6 detected. The calibrator is ready."
                    else:
                        detail = f"Step {step - 1} accepted. The next check requires {count} layers."
                    self._gate_message(detail)
                else:
                    self._trace("check", "accepted")
                    self._gate = "uploading"
                    self._status = "Sharing calibration"
                    self._gate_message("Sharing the verified six-step result. No artwork is uploaded.")
            self._gate_timer.start(100)
            return
        try:
            state = self._check.result()
        except Exception:
            state = "incomplete"
        self._trace("wizard", state)
        self.last_calibration_issue = (state, self._step)
        self._results = self._guide.results
        self._guide = self._check = self._confirm = None
        if state == "access_denied":
            self.log.append(f"FH6 calibration: Windows access denied at step {self._step}.", "warning")
            if not self._calibration_only and not fh6_admin.is_admin():
                self._gate = "admin_required"
                self._status = "Administrator access required"
                self._gate_message("Windows denied access to FH6. Only the calibrator will request administrator access. "
                                   "Windows may show a User Account Control (UAC) prompt.")
            else:
                self._gate = "calibration_failed"
                self._status = "Windows denied access to FH6"
                self._gate_message("Administrator access did not resolve this. Close the calibrator and use Game saves.")
        elif state == "waiting":
            self._wizard = False
            self._saw_lease = True
            self._enter_wait(held=True)
        elif state in ("shared", "duplicate", "already_published"):
            self._gate = "resume_choice"
            self._status = "Calibration available"
            reason = {"shared": "Calibration shared.", "duplicate": "The same result was already shared.",
                      "already_published": "Someone finished calibration first."}[state]
            self._gate_message(reason + " Return to your original vinyl group before resuming the transfer.")
        else:
            detail = {
                "setup_failed": "Could not identify the running FH6 game. Check that the game is still open.",
                "changed": "The game or input changed. Start a new transfer.",
                "incomplete": "Could not verify all six steps. Check your test template and try again.",
                "unavailable": "Could not reach the calibration service. Try again or use Game saves.",
                "busy": "The calibration service is busy. Try again later.",
                "invalid": "The calibration result could not be verified.",
                "upload_failed": "Could not confirm the upload. Check again before repeating the calibration.",
                "conflict": "This reservation ended or the results differ. Nothing was overwritten.",
            }.get(state, "Calibration stopped.")
            self.log.append(f"FH6 calibration: {state} at step {self._step}.", "warning")
            if state == "changed":
                self._end_gate("Calibration stopped", detail + " No transfer started.")
            else:
                self._gate = "calibration_failed"
                self._status = "Calibration stopped"
                self._gate_message(detail + " No transfer started.")

    @Slot()
    def confirmCalibrationStep(self):
        if self._gate != "step" or not self._confirm or not self._request_unchanged():
            return
        self._trace("check", "started")
        self.last_calibration_issue = ("cancelled", self._step)
        self._gate = "validating"
        count = EXPECTED_CALIBRATION_COUNTS[self._step - 1]
        self._status = (f"Finding the {count}-layer template..." if self._step == 1
                        else f"Checking the same template for {count} layers...")
        self._confirm.set()
        self._confirm = None
        self._gate_message(self._status)

    @Slot()
    def waitForApproval(self):
        if self._gate == "missing":
            self._enter_wait(held=False)

    def _enter_wait(self, *, held):
        self._wizard = False
        self._gate = "waiting"
        self._status = "Calibration in progress" if held else "Waiting for calibration"
        self._gate_timer.start(30000)
        reason = "Someone else is calibrating this version." if held else "Waiting for someone to calibrate this build."
        self._gate_message(reason + " Keep your vinyl group open. KFPS will check again and resume automatically.")

    @Slot()
    def retryPreflight(self):
        if self._gate not in ("retry", "resume_choice"):
            return
        self._wizard = False
        self._gate = "checking"
        self._status = "Rechecking FH6 build"
        self._submit_check()
        self._gate_message("Rechecking the original game, input and build approval.")

    def _reset_gate(self):
        self._gate_timer.stop()
        if self._cancel_check:
            self._cancel_check.set()
            self._cancel_check = None
        if self._check is not None:
            self._check.cancel()
        self._wizard = False
        self._results = None
        self._step = 0
        self._guide = self._confirm = None
        self._check = self._build = self._pending_transfer = None
        self._gate_detail = ""
        self._saw_lease = False
        self._gate = ""

    def _end_gate(self, status, message):
        self._reset_gate()
        self._status = status
        self._gate_message(message)
        self.log.append(message)

    @Slot()
    def cancelPreflight(self):
        if self._gate:
            self._trace("request", "cancelled")
            self._end_gate("Cancelled", "Cancelled. No live transfer started.")

    @Slot()
    def declineCalibration(self):
        if self._gate == "missing":
            self._trace("request", "declined")
            self._end_gate("Calibration declined", "No calibration started. You can still import or export using Game saves.")

    def _live_target_for_count(self, layers):
        self._gate_detail = ""
        self._last_output = ""
        if type(layers) is not int or not 1 <= layers <= 3000:
            message = "Enter a layer count from 1 to 3000."
        else:
            try:
                return detect_single_running_game()
            except LiveGameDetectionError as exc:
                message = str(exc)
        self._status = "Live transfer blocked"
        self._live_log_lines = []
        self._pending_live_lines = []
        self._set_live_log([message])
        self.log.append(message, "warning")
        return None

    def _start(self, args, status, *, pin=None):
        if self._closed or self._calibration_only:
            return
        if self._running:
            self.log.append("A transfer job is already running.")
            return
        if self._game_argument(args) == "fh6" and not pin:
            self._end_gate("Live transfer blocked", "A validated transfer profile is required.")
            return
        bridge = self.paths.ui_root / "bridges" / "transfer_bridge.py"
        self._gate_detail = ""
        self._open_full_transfer_log()
        self._running = True
        self._operation = args[0]
        self._pending_output = ""
        self._last_output = ""
        self._status = status
        self._buffer = b""
        self._live_log_lines = []
        self._pending_live_lines = []
        count = args[args.index("--layer-count") + 1]
        message = f"{status} (layer count: {count})..."
        self._set_live_log([message])
        self.log.append(message)
        if self._full_log_path:
            self.log.append(f"Full import/export log: {self._full_log_path}")

        env, forced_recovery_test = self._build_process_environment(args, pinned=bool(pin))
        env.remove(PROFILE_PIN_ENV)
        if pin:
            env.insert(PROFILE_PIN_ENV, pin)
        if forced_recovery_test:
            message = "Forcing one FH6 local compatibility recovery test."
            self.log.append(message)
            self._set_live_log([message])
        self._process.setProcessEnvironment(env)
        self._process.setWorkingDirectory(str(self.paths.app_root))
        self._trace("transfer", "started")
        self._process.start(self.paths.python_executable, ["-u", str(bridge), *args])
        self._startup_timer.start()

    @staticmethod
    def _game_argument(args):
        try:
            index = args.index("--game")
            return str(args[index + 1]).strip().casefold()
        except (AttributeError, IndexError, ValueError):
            return ""

    def _build_process_environment(self, args, *, pinned=False):
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUTF8", "1")
        env.insert("KFPS_APP_ROOT", str(self.paths.app_root))
        if self._game_argument(args) == "fh6":
            # Use only the selected source. A second registry refresh in the
            # child could reorder it before the local compatibility checks.
            env.insert("KFPS_DISABLE_RTTI_UPDATE", "1")
        force_this_transfer = (
            not pinned and self._force_fh6_recovery_pending and self._game_argument(args) == "fh6"
        )
        if force_this_transfer:
            env.insert(FORCE_LOCAL_RECOVERY_ENV, "1")
            self._force_fh6_recovery_pending = False
        else:
            env.remove(FORCE_LOCAL_RECOVERY_ENV)
        return env, force_this_transfer

    def _process_started(self):
        if not self._closed:
            self._startup_timer.stop()

    def _process_error(self, error):
        if self._closed or not self._running or error != QProcess.FailedToStart:
            return
        self._fail_start("Import/export process did not start.")

    def _startup_timed_out(self):
        if self._closed or not self._running or self._process.state() != QProcess.Starting:
            return
        self._process.kill()
        self._fail_start("Import/export process did not start within five seconds.")

    def _fail_start(self, message):
        self._startup_timer.stop()
        self._running = False
        self._community_job = False
        self._status = "Failed to start"
        self._close_full_transfer_log()
        self._live_timer.stop()
        self._set_live_log([message])
        self.log.append(message, "error")

    def _open_full_transfer_log(self):
        self._close_full_transfer_log()
        try:
            folder = self.paths.runtime_root / "qml-transfer-logs"
            folder.mkdir(parents=True, exist_ok=True)
            path = folder / f"transfer-{datetime.now().strftime('%Y%m%d-%H%M%S')}.log"
            self._full_log_handle = path.open("w", encoding="utf-8", errors="replace")
            self._full_log_path = str(path)
        except Exception:
            self._full_log_handle = None
            self._full_log_path = ""

    def _write_full_transfer_log(self, line):
        handle = self._full_log_handle
        if not handle:
            return
        try:
            handle.write(str(line).rstrip("\r\n") + "\n")
        except Exception:
            self._close_full_transfer_log()

    def _close_full_transfer_log(self):
        handle = self._full_log_handle
        self._full_log_handle = None
        if handle:
            try:
                handle.close()
            except Exception:
                pass

    @staticmethod
    def _stream_live_transfer_line(line):
        text = str(line or "").strip()
        if not text:
            return False
        lower = text.lower()
        if lower.startswith("wrote target ") or lower.startswith("cleared unused layer "):
            return False
        important_tokens = (
            "error", "failed", "traceback", "exception", "timed out", "time limit",
            "complete", "located", "validated", "fallback", "warning", "refused",
            "run folder", "target game", "visible shapes", "fast-locating", "finding current",
            "process:", "detected", "writing json", "reading current", "imported ",
            "exported ", "trimming", "report:", "backup:", "selected exported json",
            "no safe", "missing", "unsupported", "permission", "administrator",
        )
        if any(token in lower for token in important_tokens):
            return True
        if "scan" in lower and ("candidate" in lower or "checked" in lower or "hits" in lower):
            return True
        return False

    def _queue_live_log(self, lines):
        clean = [str(line or "").strip() for line in lines if str(line or "").strip()]
        if not clean:
            return
        self._pending_live_lines.extend(clean)
        if not self._live_timer.isActive():
            self._live_timer.start()

    def _flush_live_log(self):
        if not self._pending_live_lines:
            self._live_timer.stop()
            return
        batch = self._pending_live_lines[:80]
        del self._pending_live_lines[:80]
        self._set_live_log(batch)
        if not self._pending_live_lines:
            self._live_timer.stop()

    def _set_live_log(self, lines):
        clean = [str(line or "").strip() for line in lines if str(line or "").strip()]
        if not clean:
            return
        self._live_log_lines.extend(clean)
        if len(self._live_log_lines) > 220:
            del self._live_log_lines[: len(self._live_log_lines) - 220]
        self._live_log = "\n".join(self._live_log_lines)
        self.changed.emit()

    def _handle_line(self, line):
        self._write_full_transfer_log(line)
        if line.startswith("KFPS_SELECTED_JSON:") or line.startswith("WPF_SELECTED_JSON:"):
            self._pending_output = line.split(":", 1)[1].strip()
            return
        if self._stream_live_transfer_line(line):
            self.log.append(line, update_status=False)
            self._queue_live_log([line])

    def _read(self):
        if self._closed:
            return
        self._buffer += bytes(self._process.readAllStandardOutput())
        parts = self._buffer.split(b"\n")
        self._buffer = parts.pop() if parts else b""
        for raw in parts:
            line = raw.decode("utf-8", "replace").rstrip("\r")
            if line.strip():
                self._handle_line(line)

    def _finished(self, code, _status):
        if self._closed:
            return
        self._startup_timer.stop()
        if self._buffer:
            buffered = self._buffer.decode("utf-8", "replace")
            for line in buffered.splitlines():
                if line.strip():
                    self._handle_line(line.rstrip("\r"))
            self._buffer = b""
        success = code == 0 and _status == QProcess.NormalExit
        self._trace("transfer", "complete" if success else "failed")
        if self._community_job:
            self._community_job = False
            try:
                self._approval.finish_candidate(success)
            except OSError:
                self.log.append("Could not update the local calibration cache.", "warning")
        if _status == QProcess.CrashExit:
            status, final_line = "Interrupted", "Transfer stopped unexpectedly."
        elif success:
            status, final_line = "Complete", "Transfer finished."
        else:
            status, final_line = f"Failed (exit {code})", f"Transfer failed with exit code {code}."
        # The bridge may report a path before its final exit status is known.
        self._last_output = self._pending_output if success else ""
        self._pending_output = ""
        if self._last_output:
            self.jsons.refreshGameOutputs()
            self._queue_live_log([f"Saved to Game exports: {Path(self._last_output).name}"])
        self._queue_live_log([final_line])
        self._flush_live_log()
        self._close_full_transfer_log()
        self._running = False
        self._status = status
        self.changed.emit()
        self.log.append(final_line, "info" if success else "error")

    @Slot()
    def forceStop(self):
        if self._gate:
            self.cancelPreflight()
            return
        if not self._running:
            return
        try:
            process_id = int(self._process.processId())
            p = psutil.Process(process_id)
            for child in p.children(recursive=True):
                child.kill()
            p.kill()
        except Exception:
            self._process.kill()

    @Slot()
    def close(self):
        if self._closed:
            return
        self._closed = True
        self._reset_gate()
        self.changed.emit()
        self._checks.shutdown(wait=False, cancel_futures=True)
        self._startup_timer.stop()
        self._live_timer.stop()
        self._pending_live_lines.clear()
        self._close_full_transfer_log()
        try:
            process_id = int(self._process.processId())
        except Exception:
            process_id = 0
        if process_id:
            try:
                process = psutil.Process(process_id)
                for child in reversed(process.children(recursive=True)):
                    try:
                        child.kill()
                    except psutil.Error:
                        pass
                process.kill()
            except psutil.Error:
                pass
        try:
            if self._process.state() != QProcess.NotRunning:
                self._process.kill()
                self._process.waitForFinished(1500)
        except Exception:
            pass
        self._running = False
        discard_queued_events(self)
