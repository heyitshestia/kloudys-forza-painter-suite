import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image
from benchmark import contact_plate, evaluate, load_case, roundtrip, score
from pen import generate, geometry, pen_field, replay
from tools.cgroup import cgroup_codec as codec


class Contact(unittest.TestCase):
    def test_sparse_drag_cannot_jump_one_pixel_boundary(self):
        image = np.full((31,50,3), (255,0,0), dtype=np.uint8)
        image[:,24] = (0,128,0)  # similar brightness, different chroma
        field = pen_field(image)
        dabs = replay(field, [(6,15,1), (44,15,1)])
        self.assertEqual(dabs[-1].x, 23)
        self.assertEqual(dabs[-1].r, 0)
        self.assertGreater(len({d.r for d in dabs}), 2)
        for d in dabs:
            sl, mask = d.footprint()
            self.assertTrue((image[sl][mask][:,0] == 255).all())
        # A second pen-down latches its own ink; it cannot overwrite either neighbour.
        other = replay(field, [(24,1,1), (24,29,1)])
        self.assertEqual({d.r for d in other}, {0})
        self.assertEqual({d.x for d in other}, {24})

    def test_pressure_lift_and_fixed_width(self):
        field = pen_field(np.zeros((61,61,3), dtype=np.uint8))
        ramp = [(12,30,.1), (32,30,1), (42,30,0), (50,30,1)]
        dabs = replay(field, ramp)
        self.assertLess(dabs[0].r, max(d.r for d in dabs))
        self.assertLess(dabs[-1].x, 42)
        self.assertEqual({d.r for d in replay(field, ramp, variable=False)}, {2})
        self.assertEqual(replay(field, [(3,3,0)]), [])
        for bad in ([], [(-1,4,1)], [(1,1,1.1)]):
            with self.assertRaises(ValueError):
                replay(field, bad)


class Native(unittest.TestCase):
    def test_two_pen_native_witness(self):
        with tempfile.TemporaryDirectory() as tmp:
            plate = contact_plate(Path(tmp)/"contact")
            self.assertEqual(plate["ideal_wrong_side"]["max"], 0)
            red, blue = plate["contacts"]
            self.assertEqual(red["dabs"][-1], [59,24,0])
            self.assertEqual(blue["dabs"][-1], [60,24,0])
            self.assertEqual(plate["layers"], 1 + len(red["dabs"]) + len(blue["dabs"]))

    def test_strict_native_colour_order_orientation_and_radius(self):
        with tempfile.TemporaryDirectory() as tmp:
            native = roundtrip(Path(tmp), [
                geometry(2,[80,60,160,120,0],(10,20,30)),
                geometry(2,[40,44,64,28,90],(220,0,50)),
                geometry(8,[112,84,24,24,0],(0,250,10)),
            ], (40,30))
            for x,y,rgb in ((10,6,(220,0,50)),(3,11,(10,20,30)),(28,21,(0,250,10)),
                            (37,21,(10,20,30)),(28,8,(10,20,30))):
                self.assertTrue(np.allclose(native[y,x], rgb, atol=4), (x, y, native[y,x], rgb))
            self.assertGreater(native[21,32,1], 200)  # radius six, not diameter six

    def test_bad_container_fails_before_scoring(self):
        read = codec.read_flat_cgroup
        def truncated(path):
            path.write_bytes(path.read_bytes()[:-1])
            return read(path)
        with tempfile.TemporaryDirectory() as tmp, patch.object(codec, "read_flat_cgroup", truncated):
            folder = Path(tmp)
            with self.assertRaisesRegex(ValueError, "length header"):
                roundtrip(folder, [geometry(2,[8,8,16,16,0],(20,55,80))], (4,4))
            self.assertFalse((folder/"native.png").exists())

    def test_budget_replay_and_reopened_hashes(self):
        yy, xx = np.indices((41,53))
        image = np.stack((xx*5%256, yy*7%256, (xx+2*yy)*3%256), axis=2).astype(np.uint8)
        field = pen_field(image)
        with tempfile.TemporaryDirectory() as tmp:
            for mode in ("rectangles","fixed","variable"):
                one = evaluate(Path(tmp)/(mode+"-1"), image, field, 24, mode)
                self.assertEqual(evaluate(Path(tmp)/(mode+"-2"), image, field, 24, mode), one)
                self.assertLessEqual(one["layers"], 24)
                if mode == "variable":
                    self.assertGreater(one["dabs"], 0)
            path = Path(tmp)/"source.png"
            Image.fromarray(image).save(path)
            with self.assertRaisesRegex(ValueError, "digest mismatch"):
                load_case(path, "wrong")
            with self.assertRaises(FileExistsError):
                evaluate(Path(tmp)/"variable-1", image, field, 24, "variable")

    def test_flat_input_has_no_artificial_layers_or_edges(self):
        ref = np.full((13,17,3), 28, np.uint8)
        for mode in ("rectangles","fixed","variable"):
            ideal, shapes, strokes = generate(ref, pen_field(ref), 13, mode)
            self.assertEqual((len(shapes), strokes), (1, []))
            self.assertIsNone(score(ref, ideal, ideal)["native_edge_mae"])
            self.assertTrue(np.array_equal(ideal, ref))
