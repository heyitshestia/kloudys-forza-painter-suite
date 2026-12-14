"""Use disposable profiles only. No game, native dialogs, cloud or user saves."""
from __future__ import annotations

import json
import struct
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import test_steam_offline_transfer as steam
import test_fh5_offline_transfer as xbox
from kfps_ui import cgroup_library_service as ui
from kfps_ui.json_metadata import json_count, json_summary
from tools.cgroup import fh5_destination as discovery
from tools.cgroup.horizon_vinyl_header import parse_vinyl_header


def extended(raw, count=1):
    return raw + bytes(2) + struct.pack("<I", count) + bytes(16)


class AutoImportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = steam.QApplication.instance() or steam.QApplication([])

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / "art.json"
        self.source.write_text(json.dumps(steam.document()), encoding="utf-8")
        self.service = steam.SteamOfflineTransferTests.service(self)
        self.account, self.header = steam.fixture(self.root)

    def run_import(self, store="steam", choose=None):
        if choose is None:
            choose = AssertionError("Unexpected account prompt")
        # Exercise the public threaded route, including actual discovery below
        # the simulated Steam installation and Xbox package directories.
        with patch.object(ui.QMessageBox, "question", return_value=steam.QMessageBox.Yes), \
                patch.object(ui.QInputDialog, "getItem", side_effect=choose) as chooser, \
                patch.object(ui.QFileDialog, "getOpenFileName", side_effect=AssertionError("file picker")), \
                patch.object(ui.QFileDialog, "getExistingDirectory", side_effect=AssertionError("folder picker")), \
                patch.object(ui.game_discovery, "steam_install_roots", return_value=[self.root]), \
                patch.dict(ui.os.environ, {"LOCALAPPDATA": str(self.root)}), \
                patch.object(self.service, "_game_process_running", return_value=True) as running:
            self.service.createLayerGroupFromSelectedJson(str(self.source), "fh5", store)
            deadline = time.monotonic() + 30
            while self.service.running and time.monotonic() < deadline:
                self.app.processEvents()
                time.sleep(0.005)
            self.assertFalse(self.service.running)
            running.assert_not_called()
            return chooser.call_count

    def test_auto_extended_group_ignores_newer_ineligible_groups_and_reopens(self):
        self.header.write_bytes(extended(self.header.read_bytes()))
        for i, data in enumerate((b"broken", xbox.header_bytes(owner=steam.OWNER + 1),
                                  extended(self.header.read_bytes()), xbox.header_bytes(owner=steam.OWNER, count=5))):
            newer = self.header.with_name(f"LayerGroup_0000_2026112012300{i}.header")
            newer.write_bytes(data)
            for suffix in (".C_group", ".thumb.png"):
                newer.with_suffix(suffix).write_bytes(self.header.with_suffix(suffix).read_bytes())
        before = steam.snapshot(self.account)
        self.assertEqual(self.run_import(), 0)
        self.assertEqual("Complete", self.service.status, self.service.summary)
        after = steam.snapshot(self.account)
        self.assertEqual(before, {k: after[k] for k in before})
        self.assertEqual(3, len(after.keys() - before.keys()))
        new, = [name for name in after.keys() - before.keys() if name.endswith(".header")]
        target = steam.steam.inspect_steam_target(self.account / new, "fh5")
        self.assertEqual(6, target.header.layer_count)
        self.assertEqual(steam.OWNER, target.header.creator_id)
        self.assertNotEqual(xbox.ASSET, target.header.asset_id)
        self.assertEqual(bytes(28), after[new][-53:-25])

    def test_extension_is_not_generic_trailing_data_or_a_wgs_layout(self):
        raw = self.header.read_bytes()
        good = extended(raw)
        self.assertEqual(parse_vinyl_header(raw), parse_vinyl_header(good, steam_source=True))
        with self.assertRaises(ValueError):
            parse_vinyl_header(good)
        for version, game in ((4, "fh4"), (4, "fh5")):
            with self.assertRaises(ValueError):
                parse_vinyl_header(extended(xbox.header_bytes(version=version)), game, steam_source=True)
        for bad in (extended(raw, 2), good[:-1], good + bytes(1), good[:-1] + b"X",
                    raw + b"X" + good[-21:], raw[:-53] + b"X" + good[-74:]):
            with self.assertRaises(ValueError):
                parse_vinyl_header(bad, steam_source=True)

    def test_no_eligible_group_reports_one_next_step_without_writing(self):
        self.header.write_bytes(extended(self.header.read_bytes(), 9))
        before = steam.snapshot(self.account)
        self.run_import()
        self.assertEqual("Failed", self.service.status)
        self.assertIn("Save one small", self.service.summary)
        self.assertEqual(before, steam.snapshot(self.account))
        self.assertFalse((self.root / "runtime/fh5-steam-import-backups").exists())

    def test_no_xbox_account_never_falls_back_to_steam(self):
        before = steam.snapshot(self.account)
        self.run_import("wgs")
        self.assertIn("No FH5 Xbox", self.service.summary)
        self.assertEqual(before, steam.snapshot(self.account))

    def test_legacy_flat_json_reopens_in_order_on_both_stores(self):
        # Older generator output has no editor metadata, a transparent
        # background and pixel-space geometry rather than native type words.
        original = json.dumps({"shapes": [
            {"type": 1, "data": [0, 0, 200, 200], "color": [0, 0, 0, 0]},
            {"type": 2, "data": [10, 15, 70, 30, 45], "color": [180, 90, 30]},
            {"type": 8, "data": [80, 90, 30, 10], "color": [10, 30, 60, 170]},
        ]}).encode("utf-8-sig")
        self.source.write_bytes(original)
        self.assertEqual(2, json_count(self.source))
        self.assertEqual(2, json_summary(self.source)[1])
        slot, donor = xbox.fixture(self.root / "Packages")
        for store in ("steam", "wgs"):
            with self.subTest(store=store):
                self.assertEqual(0, self.run_import(store))
                self.assertEqual("Complete", self.service.status, self.service.summary)
                self.assertEqual(original, self.source.read_bytes())
                self.assertIn("2 layers", self.service.summary)
                self.assertNotIn(str(self.root), self.service.summary)
                if store == "steam":
                    new, = [p for p in self.account.glob("*.header") if p != self.header]
                    path = new.with_suffix(".C_group")
                else:
                    path, = [g.cgroup_path for g in xbox.wgs.read_wgs_layer_groups(slot)
                             if g.file_list.path != donor]
                decoded = steam.decode_forza_source(path, allow_locked=False, game="fh5")
                self.assertFalse(decoded.report.get("warnings"))
                self.assertEqual([[180, 90, 30, 255], [10, 30, 60, 170]],
                                 [list(layer["color"]) for layer in decoded.layers])
                self.assertEqual([[10, -15], [80, -90]], [layer["data"][:2] for layer in decoded.layers])

    def test_transparent_mask_is_not_mistaken_for_a_canvas(self):
        shape = {"type": 1, "data": [0, 0, 10, 10], "color": [0, 0, 0, 0], "mask": True}
        self.source.write_text(json.dumps({"shapes": [shape]}), encoding="utf-8-sig")
        self.assertEqual(1, json_count(self.source))
        self.assertEqual(1, json_summary(self.source)[1])

    def test_full_size_legacy_checkpoint_keeps_all_3000_layers_without_raising_limit(self):
        backdrop = {"type": 1, "data": [0, 0, 512, 512], "color": [0, 0, 0, 0]}
        layers = [{"type": 2, "data": [i % 100, i // 100, 4, 8, 20], "color": [25, 50, 80, 255]}
                  for i in range(3000)]
        artwork = {"shapes": [backdrop, *layers]}
        self.source.write_text(json.dumps(artwork), encoding="utf-8")
        self.run_import()
        self.assertEqual("Complete", self.service.status, self.service.summary)
        path, = [p for p in self.account.glob("*.C_group") if p != self.header.with_suffix(".C_group")]
        self.assertEqual(3000, len(steam.decode_forza_source(path, allow_locked=False, game="fh5").layers))
        before = steam.snapshot(self.account)
        for change in ({"mask": True}, {"color": [1, 2, 3, 255]}):
            artwork["shapes"][0] = {**backdrop, **change}
            self.source.write_text(json.dumps(artwork), encoding="utf-8")
            self.run_import()
            self.assertEqual("Failed", self.service.status)
            self.assertIn("3000", self.service.summary)
            self.assertEqual(before, steam.snapshot(self.account))

    def test_corrupt_second_xbox_profile_requires_explicit_choice(self):
        slot, _ = xbox.fixture(self.root / "Packages", owner=11111)
        broken, _ = xbox.fixture(self.root / "Packages", owner=22222)
        (broken / "containers.index").write_bytes(b"bad")
        before = xbox.snapshot(broken)
        self.assertEqual(1, self.run_import("wgs", choose=lambda *args: (args[3][0], True)))
        self.assertEqual("Complete", self.service.status, self.service.summary)
        self.assertEqual(2, len(xbox.wgs.read_wgs_layer_groups(slot)))
        self.assertEqual(before, xbox.snapshot(broken))

    def test_changed_json_during_account_selection_aborts(self):
        steam.fixture(self.root, owner=steam.OWNER + 1)
        before = steam.snapshot(self.account.parent)

        def mutate(*args):
            self.source.write_text(json.dumps(steam.document(12)), encoding="utf-8")
            return args[3][0], True

        self.run_import(choose=mutate)
        self.assertEqual("Failed", self.service.status)
        self.assertIn("JSON changed", self.service.summary)
        self.assertEqual(before, steam.snapshot(self.account.parent))

    def test_edit_during_thumbnail_generation_cannot_mix_revisions(self):
        slot, _ = xbox.fixture(self.root / "Packages")

        def mutate(*args):
            self.source.write_text(json.dumps(steam.document(12)), encoding="utf-8")
            return xbox.png_bytes()

        for store, account in (("steam", self.account), ("wgs", slot)):
            self.source.write_text(json.dumps(steam.document()), encoding="utf-8")
            before = steam.snapshot(account)
            with patch.object(self.service, "_render_save_thumb_bytes", side_effect=mutate):
                self.run_import(store)
            self.assertEqual("Failed", self.service.status)
            self.assertIn("JSON changed", self.service.summary)
            self.assertEqual(before, steam.snapshot(account))

    def test_malformed_json_leaves_both_stores_untouched(self):
        slot, _ = xbox.fixture(self.root / "Packages")
        self.source.write_bytes(b'{"shapes":[')
        for store, account in (("steam", self.account), ("wgs", slot)):
            before = steam.snapshot(account)
            self.run_import(store)
            self.assertEqual("Failed", self.service.status)
            self.assertEqual(before, steam.snapshot(account))

    def test_two_accounts_choose_second_or_cancel_without_guessing(self):
        other, _ = steam.fixture(self.root, owner=steam.OWNER + 1)
        first = steam.snapshot(self.account)
        second = steam.snapshot(other)
        self.assertEqual(1, self.run_import(choose=lambda *args: ("", False)))
        self.assertEqual("Cancelled", self.service.status)
        self.assertIn("cancelled", self.service.summary)
        self.assertEqual(second, steam.snapshot(other))
        self.assertEqual(1, self.run_import(choose=lambda *args: (args[3][1], True)))
        self.assertEqual("Complete", self.service.status, self.service.summary)
        self.assertEqual(first, steam.snapshot(self.account))
        self.assertEqual(3, len(steam.snapshot(other)) - len(second))

    def test_do_not_silently_switch_to_only_eligible_account(self):
        _, bad = steam.fixture(self.root, owner=steam.OWNER + 1)
        bad.write_bytes(b"bad")
        before = steam.snapshot(self.account.parent)
        self.assertEqual(1, self.run_import(choose=lambda *args: ("", False)))
        self.assertEqual(before, steam.snapshot(self.account.parent))

    def test_account_changed_in_chooser_must_be_revalidated(self):
        other, _ = steam.fixture(self.root, owner=steam.OWNER + 1)
        before = steam.snapshot(other)

        def mutate(*args):
            self.header.write_bytes(b"concurrent edit")
            return args[3][0], True

        self.run_import(choose=mutate)
        self.assertIn("changed", self.service.summary)
        self.assertEqual(before, steam.snapshot(other))
        self.assertEqual(1, len(list(self.account.glob("*.header"))))

    def test_xbox_selection_repeated_import_keeps_original_and_steam_untouched(self):
        account, _ = xbox.fixture(self.root / "Packages", owner=11111)
        second, _ = xbox.fixture(self.root / "Packages", owner=22222)
        first = xbox.snapshot(account)
        original = steam.snapshot(self.account)
        for expected in (2, 3):
            self.assertEqual(1, self.run_import("wgs", choose=lambda *args: (args[3][1], True)))
            self.assertEqual("Complete", self.service.status, self.service.summary)
            self.assertEqual(expected, len(xbox.wgs.read_wgs_layer_groups(second)))
        self.assertEqual(first, xbox.snapshot(account))
        self.assertEqual(original, steam.snapshot(self.account))

    def test_wrong_game_and_invalid_store_not_considered(self):
        account, _ = steam.fixture(self.root, game="fh4")
        with self.assertRaisesRegex(ValueError, "No FH5"):
            discovery.discover_destinations([account.parent], "steam", lambda: None)
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            discovery.discover_destinations([self.account.parent], "pgs", lambda: None)
