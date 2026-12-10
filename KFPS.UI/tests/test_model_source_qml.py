"""Compile the real page and both chooser surfaces; never create a window or a WebEngine view."""
import os
from pathlib import Path
import unittest

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQml import QQmlComponent, QQmlEngine


class ModelSourceQmlTests(unittest.TestCase):
    def test_real_page_and_choosers_resolve_all_types_without_a_window(self):
        if os.environ.get("QT_QPA_PLATFORM") != "offscreen":
            self.skipTest("Run in the offscreen QML lane.")
        if QGuiApplication.instance() is not None and not isinstance(QGuiApplication.instance(), QGuiApplication):
            self.skipTest("Run separately from QCoreApplication tests.")
        app = QGuiApplication.instance() or QGuiApplication([])
        root = Path(__file__).resolve().parents[1] / "qml"
        engine = QQmlEngine()
        engine.addImportPath(str(root))
        for name in ("pages/LiveryPage.qml", "components/GarageBrowser.qml",
                     "components/GarageModelSource.qml", "components/PackageModelSource.qml"):
            with self.subTest(name=name):
                component = QQmlComponent(engine, QUrl.fromLocalFile(str(root / name)),
                                          QQmlComponent.CompilationMode.PreferSynchronous)
                self.assertTrue(component.isReady(), component.errorString())
        self.assertFalse(app.allWindows())


if __name__ == "__main__":
    unittest.main()
