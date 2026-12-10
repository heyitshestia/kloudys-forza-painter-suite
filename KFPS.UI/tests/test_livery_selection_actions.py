"""Export and install explanations must describe the operation that can actually run."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "KFPS.UI/src")]
from kfps_ui.experimental.full_livery.selection import package_action, saved_action
from tools.livery.package import compatibility_decision


class GarageActionTests(unittest.TestCase):
    def test_saved_preview_needs_no_project_or_game_folder(self):
        source = {"carId": 3307, "exportable": True}
        result = saved_action(source, selected=True, can_export=True)
        self.assertEqual("export", result["action"])
        self.assertIn("saved-livery preview", result["message"])
        for row, selected, gate, expected in ((None, False, True, "empty"), ({}, True, True, "unscanned"),
                (source, True, False, "disabled"), ({**source, "carId": 0}, True, True, "unknown-car"),
                ({**source, "carId": -4}, True, True, "unknown-car"),
                ({**source, "exportable": False, "privacyDetail": "Foreign groups"}, True, True, "restricted")):
            with self.subTest(state=expected):
                result = saved_action(row, selected=selected, can_export=gate)
                self.assertEqual((expected, ""), (result["state"], result["action"]))

    def test_only_exact_verified_packages_offer_install(self):
        package = {"sharing": {"exportable": True}, "files": [{"path": "source/fh6/header"}],
                   "livery": {"target_car_id": 3307}, "compatibility": {"fh6": {"status": "exact-car"}}}
        def action(manifest=package, game="fh6", car=3307, **options):
            return package_action(manifest, selected=True, can_install=True,
                                  decision=compatibility_decision(manifest, game, target_car_id=car), **options)
        self.assertEqual("install", action()["action"])
        self.assertIn("new FH6 design", action()["message"])
        self.assertEqual("preview", action({})["action"])
        self.assertEqual("incompatible", action(game="fh5")["state"])
        self.assertEqual("incompatible", action(car=3308)["state"])
        self.assertEqual("missing-header", action({**package, "files": []})["state"])
        self.assertEqual("private-preview", action({**package, "sharing": {"preview_only": True}})["state"])
        self.assertEqual("restricted", action({**package, "sharing": {}})["state"])
        self.assertEqual({"state": "rejected", "action": "choose-package", "message": "Invalid ZIP"},
                         action(failure="Invalid ZIP"))
