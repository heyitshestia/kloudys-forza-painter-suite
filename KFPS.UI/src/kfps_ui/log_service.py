from __future__ import annotations

import queue
import re
import json
from collections import deque
import threading
from datetime import datetime, timezone
import uuid

from PySide6.QtCore import QObject, Property, QTimer, Signal, Slot

from .models import DictListModel


class LogService(QObject):
    textChanged = Signal()
    statusChanged = Signal()

    def __init__(self, parent=None, *, runtime_root=None):
        super().__init__(parent)
        self._closed = False
        self._model = DictListModel(["timestamp", "text", "level", "line"])
        self._pending: queue.SimpleQueue[tuple[str, str]] = queue.SimpleQueue()
        self._lines: list[str] = []
        self._status = "Ready"
        self._diagnostic_lines = deque()
        self._diagnostic_chars = 0
        self._diagnostic_lock = threading.Lock()
        from .workspace_diagnostics import MAX_EVENTS
        self._workspace_events = deque(maxlen=MAX_EVENTS)
        self._workspace_serial = 0
        self._workspace_session = "c" + uuid.uuid4().hex[:15]
        self._workspace_identity = {}
        self._writer = None
        if runtime_root is not None:
            from .app_log import AppLogWriter
            self._writer = AppLogWriter(runtime_root)
        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._flush)
        self._timer.start()


    @Property(QObject, constant=True)
    def model(self):
        return self._model

    def append(self, text: str, level: str = "info", update_status: bool = True):
        if self._closed:
            return
        text = str(text or "").rstrip()
        if not text:
            return
        for line in text.splitlines():
            self._pending.put((line, level))
            diagnostic = f"[{datetime.now().isoformat(timespec='milliseconds')}] {line}"
            self._retain_diagnostic(diagnostic)
        if update_status:
            self._status = text.splitlines()[-1][:130]
            self.statusChanged.emit()

    def _retain_diagnostic(self, diagnostic):
        if len(diagnostic) > 8192:
            diagnostic = "[oversized log line removed]"
        with self._diagnostic_lock:
            self._diagnostic_lines.append(diagnostic)
            self._diagnostic_chars += len(diagnostic)
            while len(self._diagnostic_lines) > 2500 or self._diagnostic_chars > 1024 * 1024:
                self._diagnostic_chars -= len(self._diagnostic_lines.popleft())
        if self._writer:
            self._writer.append(diagnostic)

    def calibration_event(self, stage, outcome, *, attempt, store, version, step, elapsed_ms, diagnostic=None):
        """Retain bounded support metadata, not request payloads or exception text."""
        if self._closed or stage not in {
                "import", "export", "identity", "lookup", "wizard", "check", "helper", "transfer", "request"}:
            return
        if outcome not in {
                "started", "cancelled", "declined", "changed", "retry", "waiting", "unknown", "approved",
                  "compatible", "candidate", "stale",
                "community", "last_known", "cached_offline", "denied", "unavailable", "in_progress", "source",
                "mismatch", "invalid", "ambiguous", "setup_failed", "incomplete", "access_denied",
                "busy", "conflict", "upload_failed", "shared", "duplicate", "already_published",
                "published", "launch_failed", "accepted", "unverified", "complete", "failed", "restart"}:
            return
        if store not in ("steam", "xbox", "unknown") or not re.fullmatch(r"[a-f0-9]{8}", attempt):
            return
        if version != "unknown" and not re.fullmatch(r"[0-9]{1,5}(?:\.[0-9]{1,5}){3}", version):
            return
        if type(step) is not int or not 0 <= step <= 6 or type(elapsed_ms) is not int:
            return
        extra = ""
        if diagnostic is not None and stage == "lookup":
            if (diagnostic.endpoint in {"status", "registry", "cache", "identity", "trial"}
                    and diagnostic.reason in {"http", "dns", "tls", "connection", "timeout", "storage", "disabled",
                                              "denied", "invalid", "mismatch", "unavailable", "unexpected", "inconclusive",
                                                "access_denied", "no_trial"}
                    and type(diagnostic.http) is int and (diagnostic.http == 0 or 400 <= diagnostic.http <= 599)):
                extra = f" endpoint={diagnostic.endpoint} reason={diagnostic.reason}"
                if diagnostic.http:
                    extra += f" http={diagnostic.http}"
        self._retain_diagnostic(
            f"[{datetime.now().isoformat(timespec='milliseconds')}] FH6 calibration attempt={attempt} "
            f"store={store} version={version} stage={stage} result={outcome} step={step} "
            f"elapsed_ms={min(max(0, elapsed_ms), 86400000)}{extra}")

    def configure_diagnostics(self, version, mode):
        from .workspace_diagnostics import SCHEMA, clean_event
        safe = clean_event({"schema": SCHEMA, "event": "app.startup", "outcome": "started",
                            "version": version, "mode": mode})
        with self._diagnostic_lock:
            self._workspace_identity = {key: safe[key] for key in ("version", "mode") if key in safe}

    def diagnostic(self, event, outcome, **fields):
        from .workspace_diagnostics import COMPONENT_REVISION, SCHEMA, clean_event
        if self._closed:
            return
        with self._diagnostic_lock:
            self._workspace_serial += 1
            if event == "app.startup":
                fields["component_revision"] = COMPONENT_REVISION
            value = clean_event({**self._workspace_identity, **fields, "schema": SCHEMA,
                "event": event, "outcome": outcome, "session": self._workspace_session,
                "serial": self._workspace_serial, "utc": datetime.now(timezone.utc).isoformat(timespec="milliseconds")})
            if value is None:
                return
            self._workspace_events.append(value)
        # Keep machine-readable evidence out of the UI status and pending-row queue.
        self._retain_diagnostic(json.dumps(value, separators=(",", ":"), allow_nan=False))

    def workspace_snapshot(self):
        from .workspace_diagnostics import clean_snapshot
        with self._diagnostic_lock:
            return clean_snapshot(list(self._workspace_events))

    def workspace_identity(self):
        from .workspace_diagnostics import COMPONENT_REVISION, clean_identity
        with self._diagnostic_lock:
            return clean_identity({**self._workspace_identity, "session": self._workspace_session,
                                   "component_revision": COMPONENT_REVISION})

    @Slot(str)
    def log(self, text: str): self.append(text)

    def _flush(self):
        if self._closed:
            return
        rows = []
        for _ in range(48):
            try:
                text, level = self._pending.get_nowait()
            except Exception:
                break
            stamp = datetime.now().strftime("%H:%M:%S")
            line = f"[{stamp}] {text}"
            self._lines.append(line)
            rows.append({"timestamp": stamp, "text": text, "level": level, "line": line})
        if not rows:
            return
        if len(self._lines) > 2500:
            del self._lines[: len(self._lines) - 2500]
        self._model.append_many(rows, max_rows=2500)
        self.textChanged.emit()

    @Property(str, notify=textChanged)
    def plainText(self): return "\n".join(self._lines)
    @Property(str, notify=statusChanged)
    def status(self): return self._status

    def diagnostic_snapshot(self):
        with self._diagnostic_lock:
            text = "\n".join(self._diagnostic_lines)
        return text, self._writer.status() if self._writer else {"enabled": False}

    @Slot()
    def clear(self):
        self._lines.clear(); self._model.replace([]); self.textChanged.emit()

    @Slot()
    def close(self):
        if self._closed:
            return
        self._closed = True
        self._timer.stop()
        if self._writer:
            self._writer.close()
