"""Destroy the QML scene before its Python context objects leave scope."""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QCoreApplication, QEvent, Qt, QTimer, Slot


class PageLoadTimer(QTimer):
    """Give the selected asynchronous page extra construction time between frames."""

    def __init__(self, window, engine):
        super().__init__(window)
        self._engine = engine
        self.setTimerType(Qt.PreciseTimer)
        self.timeout.connect(self._advance)
        window.pageLoadingChanged.connect(self._sync)
        self._sync()

    @Slot()
    def _sync(self):
        if self.parent().property("pageLoading"):
            self.start(1)
        else:
            self.stop()

    @Slot()
    def _advance(self):
        window = self.parent()
        # Respect a custom controller (e.g. a host driving its own render loop).
        controller = self._engine.incubationController()
        if controller and controller is not window.incubationController():
            self.stop()
            return
        # A Loader can also be waiting on the QML compiler, with nothing to build.
        if not window.isExposed() or not controller or not controller.incubatingObjectCount():
            if self.interval() != 16:
                self.setInterval(16)
            return
        if self.interval() != 1:
            self.setInterval(1)
        controller.incubateFor(6)


def dispose_qml_application(engine, shutdown: Callable[[], None] | None = None) -> None:
    try:
        if shutdown is not None:
            shutdown()
    finally:
        # The loop may have stopped or never started after an admission failure.
        engine.deleteLater()
        QCoreApplication.sendPostedEvents(engine, QEvent.DeferredDelete)


def exec_qml_application(app, engine, shutdown: Callable[[], None] | None = None) -> int:
    try:
        return app.exec()
    finally:
        dispose_qml_application(engine, shutdown)
