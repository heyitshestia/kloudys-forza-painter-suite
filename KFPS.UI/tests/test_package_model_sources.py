"""Exercise package actions through source selection; no process, renderer, socket or window."""
from contextlib import ExitStack
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import zipfile

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "KFPS.UI"
sys.path[:0] = [str(ROOT), str(UI / "src"), str(ROOT / "tools/livery-studio/src")]
from PySide6.QtCore import QCoreApplication
from kfps_ui.app_paths import AppPaths
from kfps_ui.editor_service import EditorService
from kfps_ui.experimental.full_livery import operations
from kfps_ui.experimental.full_livery.feature_gate import FullLiveryFeatureGate
from kfps_ui.full_livery_service import FullLiveryService
from kfps_ui.log_service import LogService
from kfps_livery_lab import host_bridge, launcher, package_handoff
from test_studio_package_handoff import make_package
from model_archive_fixture import write_model
from tools.livery.package import validate_livery_inspection_artifact


class PackageModelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.root = Path(self.stack.enter_context(tempfile.TemporaryDirectory()))
        self.game, self.studio_game = self.root / "linked", self.root / "studio-game"
        self.paths = AppPaths(self.root, UI, UI / "qml", UI / "assets", self.root / "runtime", Path(sys.executable))
        log = LogService()
        self.stack.callback(log.close)
        with patch.object(FullLiveryService, "_resolve_initial_game_folder", return_value=str(self.game)):
            self.s = FullLiveryService(self.paths, log, demo=True)
        self.stack.callback(self.s.close)
        self.s._active = True
        self.s._gate = FullLiveryFeatureGate("candidate", "test")
        self.pkg = self.s._package_root / "fixture.kfpslivery"
        make_package(self.pkg)
        self.manifest = validate_livery_inspection_artifact(self.pkg)
        self.code = self.manifest["vehicle"]["model_code"]
        self.ident = self.manifest["livery"]["target_car_id"]
        self.s._package_details[str(self.pkg)] = {"carId": self.ident, "modelCode": self.code}
        self.s.browsePackage(str(self.pkg))
        studio = self.root / "tool"
        (studio / "settings").mkdir(parents=True)
        (studio / "settings/local-launch.json").write_text(json.dumps({"gameRoot": str(self.studio_game),
                                                                      "kfpsRoot": str(self.root)}))
        self.stack.enter_context(patch.object(operations, "studio_package", return_value=studio))
        self.stack.enter_context(patch.object(operations, "installed_game_sources", return_value=()))
        self.dispatch = self.stack.enter_context(patch.object(self.s._tasks, "start", return_value=True))
        self.viewer = self.stack.enter_context(patch.object(self.s._inspector, "start"))
        self.adapter = Mock()
        self.adapter.prepare_readonly.return_value = {"readonly_descriptor": "fixture-descriptor"}
        self.stack.enter_context(patch.object(operations, "studio_module", return_value=self.adapter))
        self.studio = []
        self.s.packageStudioModelReady.connect(lambda *args: self.studio.append(args))
        self.cancel = threading.Event()

    def archive(self, game, body, code=None, car_id=None):
        return write_model(game / "media/Cars", code or self.code, car_id or self.ident, body)

    def finish(self, expected):
        call = self.dispatch.call_args
        op, data = call.args
        self.assertEqual(expected, op)
        paths = SimpleNamespace(app_root=self.root, vehicle_index=self.s._experiment_paths.vehicle_index,
                                package_root=self.s._package_root)
        if op == "open-package":
            payload = {"manifest": self.manifest, "path": str(self.pkg), "remember": False}
        elif op == "prepare-mesh":
            payload = operations.prepare_mesh(paths, data, self.cancel)
        else:
            payload = operations.resolve_package_studio_model(paths, data, self.cancel)
        self.s._sync_task_state()
        self.s._route_worker_result({"kind": call.kwargs["kind"], **call.kwargs["metadata"], "ok": True, "payload": payload})
        self.app.processEvents()
        return payload

    def test_preview_choice_remembered_by_studio_and_bound_to_real_package_request(self):
        self.archive(self.game, b"old")
        selected = self.archive(self.studio_game, b"new")
        before = self.pkg.read_bytes()
        self.assertTrue(self.s.previewBrowsedPackage())
        self.finish("open-package")
        self.finish("prepare-mesh")
        self.viewer.assert_not_called()
        decision = self.s.packageModelDecision
        self.assertEqual("choice", decision["state"])
        self.s.choosePackageModel(decision["choices"][1], True)
        self.finish("prepare-mesh")
        self.viewer.assert_called_once()
        self.assertEqual(self.studio_game, self.adapter.prepare_readonly.call_args.args[1])
        self.assertEqual(str(selected), self.adapter.prepare_readonly.call_args.args[2].archive_path)
        self.s.browsePackage(str(self.pkg))
        self.s.resolvePackageForStudio()
        self.finish("resolve-package-model")
        path, source, digest = self.studio[0]
        self.assertEqual(str(self.studio_game), source["game_root"])
        self.assertEqual(hashlib.sha256(before).hexdigest(), digest)

        with patch.object(EditorService, "refresh"):
            editor = EditorService(self.paths, Mock(), Mock(), self.s.log)
        self.stack.callback(editor.close)
        # Substitute the checked-out bridge for a packaged installation under the temporary root.
        with patch.object(host_bridge, "_handoff_root", return_value=self.root), \
                patch("kfps_ui.editor_service._studio_module_path", return_value=Path(host_bridge.__file__)), \
                patch("kfps_ui.editor_service.importlib.util.spec_from_file_location", return_value=Mock()), \
                patch("kfps_ui.editor_service.importlib.util.module_from_spec", return_value=host_bridge), \
                patch.object(host_bridge, "_package_handoff", return_value=package_handoff), \
                patch.object(editor, "_launch_studio_worker") as launch:
            editor._launch_package_studio_worker(path, None, source, digest)
            launch.assert_called_once()
            vehicle = launch.call_args.args[0]["layout"]["vehicle"]
            config = {"gameRoot": str(self.game), "kfpsRoot": str(ROOT), "pythonExe": sys.executable, "archive": selected.name}
            actual = launcher._source_config(config, vehicle, launch.call_args.kwargs["model_source"], self.cancel)
            self.assertEqual((str(self.studio_game), selected.name), (actual["gameRoot"], actual["archive"]))
            self.archive(self.studio_game, b"changed")
            with self.assertRaisesRegex(ValueError, "changed"):
                launcher._source_config(config, vehicle, source, self.cancel)
        self.assertEqual(before, self.pkg.read_bytes())

    def test_missing_then_exact_equivalent_revisit_and_invalidate(self):
        self.archive(self.game, b"other ID", car_id=19)
        self.s.resolvePackageForStudio()
        self.finish("resolve-package-model")
        self.assertEqual("missing", self.s.packageModelDecision["state"])
        self.assertFalse(self.studio)
        self.archive(self.studio_game, b"same")
        self.s.resolvePackageForStudio()
        self.finish("resolve-package-model")
        self.assertEqual(str(self.studio_game), self.studio[-1][1]["game_root"])
        self.archive(self.game, b"same")
        self.s.resolvePackageForStudio()
        self.finish("resolve-package-model")
        self.assertEqual(str(self.game), self.studio[-1][1]["game_root"])
        self.s.reviewPackageModel()
        self.finish("resolve-package-model")
        self.s.choosePackageModel(self.s.packageModelDecision["choices"][1], True)
        self.finish("resolve-package-model")
        self.assertEqual(2, len(self.studio))
        self.archive(self.game, b"changed")
        self.s.resolvePackageForStudio()
        self.finish("resolve-package-model")
        self.assertEqual("choice", self.s.packageModelDecision["state"])
        self.s.browsePackage("")
        self.s.choosePackageModel("stale", True)
        self.assertEqual({}, self.s.packageModelDecision)
        self.assertEqual(2, len(self.studio))


if __name__ == "__main__":
    unittest.main()
