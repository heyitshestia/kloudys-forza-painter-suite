from pathlib import Path
import hashlib
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from model_archive_fixture import members, write_model
from tools.livery import model_archive
from tools.livery.model_discovery import ModelChoiceRequired, ModelMissing, resolve_model

CODE, ID = "HON_S660_16", 2487


class ArchiveAdmissionTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.one, self.two = (Path(temp.name) / n for n in ("one", "two"))
        self.first = write_model(self.one / "media/Cars", CODE, ID)
        self.second = write_model(self.two / "media/Cars", CODE, ID, b"other")

    def resolve(self, **kw):
        return resolve_model(self.one, ID, model_code=CODE, other_games=(("Studio", self.two),), **kw)

    def test_denied_directory_stat_and_member_open_do_not_hide_good_install(self):
        for operation, denied in (("iterdir", self.first.parent), ("stat", self.first), ("open", self.first)):
            original = getattr(Path, operation)
            def refuse(path, *args, **kwargs):
                if path == denied:
                    raise PermissionError("fixture")
                return original(path, *args, **kwargs)
            with self.subTest(operation=operation), patch.object(Path, operation, refuse):
                self.assertEqual(self.second, Path(self.resolve().archive_path))

    def test_damaged_and_incomplete_candidates_do_not_prompt_over_valid_alternative(self):
        good = members(CODE, ID)
        mesh = "Scene/Exterior/Platform/body_a.modelbin"
        for label, entries in (
                ("clip only", {k: v for k, v in good.items() if k.endswith(".clipd")}),
                ("empty scene", {**good, CODE + ".carbin": b""}),
                ("bad mesh header", {**good, mesh: b"bad mesh" * 4}),
                ("missing mesh reference", {**good, "Manifest.xml": b"<Manifest/>"}),
                ("unreadable mask", {**good, "LiveryMasks/Masks.xml": b"not xml"}),
                ("invalid projected texture", {**good, "LiveryMasks/top.swatchbin": b"broken"}),
                ("two clip identities", {**good, "carclips_42.clipd": b"fixture"})):
            with self.subTest(label=label):
                write_model(self.first.parent, CODE, ID, entries=entries)
                self.assertEqual(self.second, Path(self.resolve().archive_path))
        write_model(self.first.parent, CODE, ID, entries={**good, "aux.bin": b"unique fixture bytes"})
        self.first.write_bytes(self.first.read_bytes().replace(b"unique fixture bytes", b"broken fixture bytes", 1))
        self.assertEqual(self.second, Path(self.resolve().archive_path))
        self.second.unlink()
        with self.assertRaises(ModelMissing):
            self.resolve()

    def test_repack_is_equivalent_but_invalidates_old_choice_and_real_differences_prompt(self):
        with self.assertRaises(ModelChoiceRequired) as initial:
            self.resolve(year=2016)
        chosen = initial.exception.models[1]
        self.assertEqual({"game": "FH6", "source": "Studio", "path": str(self.second), "year": "2016"},
                         initial.exception.details[chosen])
        receipt = (initial.exception.revision, chosen)
        self.assertEqual(self.second, Path(self.resolve(expected_hash=hashlib.sha256(self.second.read_bytes()).hexdigest()).archive_path))
        write_model(self.second.parent, CODE, ID, b"other", repacked=True)
        with self.assertRaisesRegex(ValueError, "changed"):
            self.resolve(selection=receipt)
        write_model(self.second.parent, CODE, ID, repacked=True)
        self.assertNotEqual(self.first.read_bytes(), self.second.read_bytes())
        self.assertEqual(self.first, Path(self.resolve().archive_path))
        # A quick inventory (same paths and lengths) is insufficient for equivalence.
        write_model(self.second.parent, CODE, ID, b"xxxx", repacked=True)
        with self.assertRaises(ModelChoiceRequired):
            self.resolve()

    def test_declared_expansion_limits_precede_member_reads_and_cancellation_propagates(self):
        write_model(self.first.parent, CODE, ID, entries={**members(CODE, ID), "large": b"x" * 65536}, repacked=True)
        with patch.object(model_archive, "MAX_EXPANDED", 2048):
            self.assertEqual(self.second, Path(self.resolve().archive_path))
        with patch.object(zipfile.ZipExtFile, "read", side_effect=InterruptedError("stop")):
            with self.assertRaises(InterruptedError):
                self.resolve()


if __name__ == "__main__":
    unittest.main()
