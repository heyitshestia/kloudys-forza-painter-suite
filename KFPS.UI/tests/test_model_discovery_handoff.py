"""Synthetic archive identities and launch requests only. No UI, processes, sockets or save files."""
from pathlib import Path
import os
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "KFPS.UI/src"), str(ROOT / "tools/livery-studio/src")]
from PySide6.QtCore import QCoreApplication
from kfps_ui.experimental.full_livery import operations
from kfps_ui.garage_index import normalize_garage
from kfps_ui.garage_service import GarageService
from kfps_livery_lab.launcher import _initial_config
from tools.livery.model_discovery import preference_path, resolve_model
from test_garage_index import car
from model_archive_fixture import write_model


class ModelHandoffTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QCoreApplication.instance() or QCoreApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.game = self.root / "game"
        self.cars = self.game / "media/Cars"
        self.cars.mkdir(parents=True)
        self.paths = SimpleNamespace(vehicle_index=self.root / "local/index.json", app_root=ROOT)
        self.library = Mock(gameFolder=str(self.game), _experiment_paths=self.paths)
        self.library.sourceModel.rows = self.library.packageModel.rows = []
        sources = patch.object(operations, "model_sources", return_value=())
        self.sources = sources.start()
        self.addCleanup(sources.stop)
        self.garage = GarageService(SimpleNamespace(runtime_root=self.root / "runtime", app_root=self.root), Mock(), self.library)
        self.addCleanup(self.garage.close)
        self.garage._set_state({"cars": normalize_garage([car(1, ChassisStiffness=8)]),
                                "scope": "", "scannedAt": "test"})
        self.garage.select("1")
        self.studio, self.preview = [], []
        self.garage.studioRequested.connect(lambda *args: self.studio.append(args))
        self.garage.previewRequested.connect(lambda *args: self.preview.append(args))

    def archive(self, code, payload=b"body", car_id=123):
        return write_model(self.cars, code, car_id, payload)

    def finish(self):
        self.garage._thread.join(5)
        self.assertFalse(self.garage._thread.is_alive())
        self.app.processEvents()
        self.assertFalse(self.garage.busy)

    def test_exact_named_archives_use_clip_id_not_title_or_order(self):
        for car_id, code in ((2487, "HON_S660_16"), (124, "TOY_2000GT_69"), (125, "NIS_GT_R_LM_95")):
            with self.subTest(code=code):
                self.archive("AAA_ALTERNATE", b"other", car_id)
                self.archive(code, car_id=car_id)
                self.assertEqual(code, resolve_model(self.game, car_id, model_code=code).model_code)
                with self.assertRaisesRegex(ValueError, "exactly"):
                    resolve_model(self.game, car_id + 1, model_code=code)

    def test_single_and_byte_equivalent_sources_do_not_prompt(self):
        self.archive("HON_S660_16")
        self.garage.openStudio()
        self.finish()
        self.assertEqual("HON_S660_16", self.studio[0][0]["model_code"])
        alternate = self.root / "other-install"
        write_model(alternate / "media/Cars", "HON_S660_16", 123, repacked=True)
        self.sources.return_value = (("Other game", alternate),)
        self.garage.openPreview()
        self.finish()
        self.assertEqual(self.studio[0][0], self.preview[0][0])
        self.assertFalse(self.garage.modelChoices)

    def test_conflict_blocks_then_both_real_handoff_paths_use_selected_source(self):
        self.archive("AAA_ALTERNATE", b"alternate")
        self.archive("HON_S660_16")
        self.garage.openStudio()
        self.finish()
        self.assertEqual([], self.studio)
        self.assertEqual(["AAA_ALTERNATE", "HON_S660_16"], self.garage.modelChoices)
        self.garage.chooseModelSource("HON_S660_16", True)
        self.finish()
        identity = self.studio[0][0]
        self.assertEqual({"car_id": 123, "model_code": "HON_S660_16"}, identity)
        config = _initial_config({"gameRoot": str(self.game), "kfpsRoot": str(ROOT),
                                  "pythonExe": sys.executable, "archive": "AAA_ALTERNATE.zip"}, identity, None)
        self.assertEqual("HON_S660_16.zip", config["archive"])

        self.garage.openPreview()
        self.finish()
        self.assertEqual(identity, self.preview[0][0])
        asset_seen = []

        class RenderBoundary(Exception):
            pass

        def capture(app, game, asset, body, **kwargs):
            asset_seen.append(asset)
            raise RenderBoundary

        with patch.object(operations, "studio_module", return_value=SimpleNamespace(prepare_garage=capture)), self.assertRaises(RenderBoundary):
            operations.prepare_garage(self.paths, {"identity": identity, "garage_build": self.preview[0][1],
                                                   "game_folder": str(self.game)}, threading.Event())
        self.assertEqual(str(self.cars / "HON_S660_16.zip"), asset_seen[0].archive_path)

        self.garage.reviewModelSource()
        self.finish()
        self.garage.chooseModelSource("AAA_ALTERNATE", True)
        self.finish()
        self.assertEqual((1, 1), (len(self.studio), len(self.preview)))
        self.garage.openStudio()
        self.finish()
        self.assertEqual("AAA_ALTERNATE", self.studio[-1][0]["model_code"])

    def test_same_size_time_replacement_invalidates_saved_and_pending_choices(self):
        self.archive("AAA", b"other")
        path = self.archive("HON_S660_16", b"body")
        self.garage.openStudio()
        self.finish()
        self.garage.chooseModelSource("HON_S660_16", True)
        self.finish()
        receipt = preference_path(self.paths.vehicle_index, self.game, 123)
        self.assertTrue(receipt.is_file())
        for payload in (b"next", b"last"):
            info = path.stat()
            self.archive("HON_S660_16", payload)
            os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns))
            self.assertEqual(info.st_size, path.stat().st_size)
            if payload == b"next":
                self.garage.openPreview()
                self.finish()
                self.assertTrue(self.garage.modelChoices)
                self.assertFalse(receipt.exists())
            else:
                self.garage.chooseModelSource("HON_S660_16", True)
                self.finish()
                self.assertIn("changed", self.garage.status)
        self.assertFalse(self.preview)

    def test_garage_finds_other_install_and_revalidates_its_bytes_at_preview(self):
        alt = self.root / "other-install"
        file = write_model(alt / "media/Cars", "HON_S660_16", 123)
        self.sources.return_value = (("Studio game", alt),)
        self.garage.openPreview()
        self.finish()
        proof = self.garage.resolvedModelSource
        self.assertEqual(str(alt), proof["game_root"])
        identity, body = self.preview[0]
        write_model(file.parent, file.stem, 123, b"new source")
        with patch.object(operations, "studio_module") as render:
            result = operations.prepare_garage(self.paths, {"identity": identity, "garage_build": body,
                "game_folder": proof["game_root"], "model_source": proof}, threading.Event())
        self.assertEqual("missing", result["model_decision"]["state"])
        render.assert_not_called()

    def test_cancel_relink_and_changed_selection_do_not_launch(self):
        self.archive("A")
        self.archive("B", b"different")
        for action in (self.garage.cancelModelChoice, lambda: self.garage.select("2"),
                       lambda: setattr(self.library, "gameFolder", str(self.root / "elsewhere"))):
            self.garage.select("1")
            self.garage.openStudio()
            self.finish()
            self.assertTrue(self.garage.modelChoices)
            action()
            self.garage.chooseModelSource("B", True)
            self.assertFalse(self.garage.modelChoices)
            self.assertFalse(self.studio)


if __name__ == "__main__":
    unittest.main()
