"""User-initiated Windows elevation of the calibration window only."""

from __future__ import annotations

import hashlib
import json
import os
import re
import secrets
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path


_EVENT = "Local\\KFPS-FH6-"
_OUTCOMES = {20: "published", 21: "waiting", 22: "cancelled", 23: "changed", 24: "access_denied"}



# A failed or interrupted elevated window can return a fixed reason and step.
# No child-supplied text, paths or opaque data enter the parent's support log.
_FAILURES = ("setup_failed", "access_denied", "changed", "incomplete", "unavailable",
             "busy", "invalid", "upload_failed", "conflict", "unverified", "cancelled")


def _failure_code(reason, step):
    if reason not in _FAILURES or not 0 <= step <= 6:
        return 22
    return 100 + 7 * _FAILURES.index(reason) + step


def _outcome(code):
    if 100 <= code < 100 + len(_FAILURES) * 7:
        index, step = divmod(code - 100, 7)
        return _FAILURES[index], step
    return _OUTCOMES.get(code, "launch_failed")


@contextmanager
def _handle(handle):
    try:
        yield handle
    finally:
        handle.Close()


def is_admin():
    if os.name != "nt":
        return False
    from win32com.shell import shell
    return bool(shell.IsUserAnAdmin())


def _identity(target, birth, build):
    # Bind the handoff to one running installation, never an input path or command.
    data = json.dumps([target.pid, birth, asdict(build)], sort_keys=True)
    return hashlib.sha256(data.encode("ascii")).hexdigest()


def _launch(root, nonce, identity):
    from win32com.shell import shell, shellcon
    from kfps_editor.baseline import safe_file

    interpreter = safe_file(root, "python/pythonw.exe")
    entry = safe_file(root, "KFPS.UI/src/kfps_ui/fh6_admin.py")
    if entry != Path(__file__).resolve() or root.drive.startswith("\\\\"):
        raise ValueError("Invalid calibrator installation")
    args = ["-I", "-B", "-X", f"pycache_prefix={root / 'runtime' / ('.calibration-' + nonce)}",
            str(entry), nonce, identity]
    return shell.ShellExecuteEx(
        lpVerb="runas", lpFile=str(interpreter), lpDirectory=str(root),
        lpParameters=subprocess.list2cmdline(args), nShow=1,
        fMask=shellcon.SEE_MASK_NOCLOSEPROCESS | shellcon.SEE_MASK_FLAG_DDEWAIT,
    )["hProcess"]


def launch_calibrator(pending, build, cancelled):
    import pythoncom
    import pywintypes
    import win32event
    import win32process

    if cancelled.is_set() or is_admin():
        return "cancelled"
    pending.verify()
    nonce = secrets.token_hex(16)
    name = _EVENT + nonce
    pythoncom.CoInitialize()
    try:
        # A one-way stop signal. No commands, credentials or profile bytes
        # cross the privilege boundary. The normal client rechecks the relay.
        with _handle(win32event.CreateEvent(None, True, False, name)) as stop:
            try:
                process = _launch(Path(__file__).resolve().parents[3], nonce,
                                  _identity(pending.target, pending.birth, build))
            except pywintypes.error as exc:
                return "cancelled" if exc.winerror == 1223 else "launch_failed"
            with _handle(process):
                while win32event.WaitForSingleObject(process, 200) == win32event.WAIT_TIMEOUT:
                    if cancelled.is_set():
                        win32event.SetEvent(stop)
                        return "cancelled"
                    try:
                        pending.verify()
                    except Exception:
                        win32event.SetEvent(stop)
                        return "changed"
                return _outcome(win32process.GetExitCodeProcess(process))
    finally:
        pythoncom.CoUninitialize()


def _owner_active(name):
    import pywintypes
    import win32con
    import win32event

    try:
        with _handle(win32event.OpenEvent(win32con.SYNCHRONIZE, False, name)) as stop:
            return win32event.WaitForSingleObject(stop, 0) == win32event.WAIT_TIMEOUT
    except pywintypes.error:
        return False


def _run_window(root, owner, identity):
    from PySide6.QtCore import QTimer, QUrl
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle
    from game_adapters import detect_single_running_game
    from kfps_ui.fh6_build_preflight import running_build
    from kfps_ui.log_service import LogService
    from kfps_ui.transfer_service import TransferService, _Pending, _birth

    if not _owner_active(owner):
        return 22
    target = detect_single_running_game()
    birth = _birth(target.pid)
    build = running_build(target)
    if _identity(target, birth, build) != identity or not _owner_active(owner):
        return 23

    QQuickStyle.setStyle("Basic")
    app = QGuiApplication([sys.executable])
    app.setQuitOnLastWindowClosed(False)
    log = LogService()
    service = TransferService(None, log, None, calibration_only=True)
    engine = QQmlApplicationEngine()
    engine.addImportPath(str(root / "KFPS.UI/qml"))
    engine.rootContext().setContextProperty("transferService", service)
    timer = QTimer()

    def monitor():
        if not _owner_active(owner):
            app.exit(22)
        elif service.preflightState == "waiting":
            app.exit(21)
        elif not service.calibrationOpen:
            app.exit(20 if service.preflightState == "resume_choice"
                     else _failure_code(*service.last_calibration_issue))

    try:
        service.startStandaloneCalibration(_Pending(target, birth, (), "", "", None), build)
        engine.load(QUrl.fromLocalFile(str(root / "KFPS.UI/qml/components/FH6CalibrationWindow.qml")))
        if not engine.rootObjects():
            return 25
        timer.timeout.connect(monitor)
        timer.start(200)
        return app.exec()
    finally:
        timer.stop()
        service.close()
        log.close()


def main():
    if (os.name != "nt" or not sys.flags.isolated or not sys.dont_write_bytecode
            or not sys.pycache_prefix or len(sys.argv) != 3
            or not re.fullmatch("[0-9a-f]{32}", sys.argv[1])
            or not re.fullmatch("[0-9a-f]{64}", sys.argv[2])):
        return 25
    root = Path(__file__).resolve().parents[3]
    if Path(sys.executable).resolve() != root / "python/pythonw.exe":
        return 25
    for key in list(os.environ):
        if key.upper().startswith(("KFPS_", "QT_", "QML", "PYSIDE", "SHIBOKEN", "PYTHON")):
            del os.environ[key]
    os.environ["QML_DISABLE_DISK_CACHE"] = "1"
    sys.path[:0] = [str(root / "KFPS.Editor/src"), str(root / "KFPS.UI/src"), str(root)]
    if not is_admin():
        return 24
    return _run_window(root, _EVENT + sys.argv[1], sys.argv[2])


if __name__ == "__main__":
    try:
        result = main()
    except PermissionError:
        result = 24
    except Exception:
        result = 25
    raise SystemExit(result)
