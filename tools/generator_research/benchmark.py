"""Opt-in study; run via run.ps1, never via a Studio or generator process."""

import hashlib
import io
import json
from pathlib import Path
import sys
from time import perf_counter

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]

import numpy as np
from PIL import Image, ImageDraw, __version__ as pillow_version
from geometry_json import load_normalized_geometry
from json_preview_renderer import render_typecode_layers_canvas
from tools.cgroup import cgroup_codec as codec
from pen import SCALE, generate, geometry, pen_field, replay


BUDGETS = (64, 256, 1024)
MODES = ("rectangles", "fixed", "variable")
SHOWCASE = "docs/examples/kfps-showcase/"
# Split, inputs and parameters are fixed before evaluating the holdouts.
CASES = (
    ("dev", "moon", SHOWCASE+"painted-moon-source.png", "1f8bc30305fd36af48d7c6a1c0223630dd777290d37ae1d00e0ef4988d5cc779"),
    ("dev", "logo", "assets/kfps-logo.png", "2db09aed88d67e7bf869cea922c4884454c08e1c82c9ce1f7f0eab30a728fb30"),
    ("holdout", "character", SHOWCASE+"character-detail-source.png", "c520fd75c4476f8e6e7a237e147a274b8e22f21822cdcbaa5f837efe43d28770"),
    ("holdout", "line-art", SHOWCASE+"white-line-art-source.png", "1195756419ec11fa14dac76da9385aae0819c9a64c93caa24a8c5bb83fb9d846"),
    # Supplemental holdout after noting baked checkerboards in the showcase PNGs.
    ("holdout", "cables", "KFPS.UI/assets/mini-kloudy-splash/cables.png", "31c662e36ab37da8bc0e47384833f746a026e4419b732f5f57d255f530bf800a"),
)
MATTE = (32, 32, 32)
LONG_EDGE = 384


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path, obj):
    path.write_text(json.dumps(obj, separators=(",", ":"), allow_nan=False)+"\n", encoding="ascii")


def opaque(im):
    bg = Image.new("RGBA", im.size, (*MATTE, 255))
    return Image.alpha_composite(bg, im.convert("RGBA")).convert("RGB")


def load_case(path, expected):
    if digest(path) != expected:
        raise ValueError(f"source digest mismatch: {path.name}")
    with Image.open(path, formats=("PNG",)) as original:
        im = opaque(original)
    im.thumbnail((LONG_EDGE,LONG_EDGE), Image.Resampling.LANCZOS)
    return np.asarray(im)


def edge_mask(image):
    # Both sides of any horizontal/vertical source transition >=24 in any RGB channel.
    rgb = image.astype(np.int16)
    mask = np.zeros(rgb.shape[:2], dtype=bool)
    for axis in (0,1):
        diff = np.abs(np.diff(rgb, axis=axis)).max(axis=2) >= 24
        if axis == 0:
            mask[:-1] |= diff
            mask[1:] |= diff
        else:
            mask[:,:-1] |= diff
            mask[:,1:] |= diff
    return mask


def score(ref, native, ideal):
    diff = native.astype(np.float64)-ref
    edge = edge_mask(ref)
    return {
        "native_rgb_rmse": float(np.sqrt(np.mean(diff**2))),
        "native_edge_mae": float(abs(diff[edge]).mean()) if edge.any() else None,
        "edge_pixels": int(edge.sum()),
        "ideal_rgb_rmse": float(np.sqrt(np.mean((ideal.astype(float)-ref)**2))),
        "ideal_to_native_mae": float(abs(native.astype(float)-ideal).mean()),
    }


def roundtrip(folder, shapes, size, *, raw_precision=False, check_pixels=False):
    w, h = size
    sentinel = {"type": 1, "data": [0,0,w*SCALE,h*SCALE], "color": [0,0,0,0], "score": 0}
    path = folder / "geometry.json"
    payload = {"shapes": [sentinel] + [dict(s, score=0) for s in shapes]}
    dump(path, payload)
    normalized = load_normalized_geometry(path)
    if (len(normalized["shapes"]) != len(payload["shapes"]) or
            (not raw_precision and normalized != payload)):
        raise ValueError("geometry reader changed or dropped a primitive")
    group = folder / "C_group"
    codec.write_cgroup_file(group, codec.build_flat_cgroup_from_json(path))
    decoded = codec.read_flat_cgroup(group)
    if not (decoded["count"] == len(decoded["layers"]) == len(shapes)):
        raise ValueError("native layer count mismatch")
    native_shapes = []
    for original, layer in zip(shapes, decoded["layers"], strict=True):
        word = {2: 101, 8: 102, 16: 102}[original["type"]]
        x, y, a, b, *angle = original["data"]
        divisor = 127 if word == 101 else 63
        expected = [x,-y,a/divisor,b/divisor,(-(angle or [0])[0])%360,0]
        if (layer["shape_id"] != word or layer["color_rgba"] != original["color"]
                or layer.get("mask") or not np.allclose(layer["data"], expected, rtol=1e-7, atol=1e-7)):
            raise ValueError("native identity, colour, order or transform changed")
        native_shapes.append({"type": 0x100000+word, "data": layer["data"], "color": layer["color_rgba"]})
    # The thumbnail API auto-fits visible layers. Use a fixed world-space viewport.
    body = render_typecode_layers_canvas(native_shapes, w*2, h*2, (0,-h*SCALE,w*SCALE,0),
                                         strict_assets=True)
    if not body:
        raise ValueError("native artwork missing")
    if check_pixels:
        before = []
        for i, shape in enumerate(shapes):
            layer = codec.layer_from_shape(shape, i)
            before.append({"type":0x100000+layer.shape_id, "color":list(layer.color_rgba),
                           "data":[layer.x,layer.y,layer.sx,layer.sy,layer.rotation,layer.skew]})
        pre = render_typecode_layers_canvas(before,w*2,h*2,(0,-h*SCALE,w*SCALE,0),strict_assets=True)
        with Image.open(io.BytesIO(pre)) as a, Image.open(io.BytesIO(body)) as b:
            diff = abs(np.asarray(a).astype(np.int16)-np.asarray(b))
            dump(folder/"roundtrip.json",dict(changed_2x_pixels=int(diff.any(axis=2).sum()),
                                              max_channel_delta=int(diff.max())))
    with Image.open(io.BytesIO(body), formats=("PNG",)) as im:
        if im.getchannel("A").getextrema() != (255,255):
            raise ValueError("native opaque study has uncovered pixels")
        opaque(im).resize((w,h), Image.Resampling.LANCZOS).save(folder / "native.png")
    with Image.open(folder / "native.png", formats=("PNG",)) as saved:
        return np.array(saved)


def evaluate(folder, image, field, budget, mode):
    folder.mkdir()
    ideal, shapes, strokes = generate(image, field, budget, mode)
    if not 0 < len(shapes) <= budget:
        raise ValueError("invalid primitive accounting")
    dump(folder / "strokes.json", strokes)
    Image.fromarray(ideal).save(folder / "intent.png")
    h, w = image.shape[:2]
    native = roundtrip(folder, shapes, (w,h))
    with Image.open(folder / "intent.png", formats=("PNG",)) as saved:
        metrics = score(image, native, np.asarray(saved))
    radii = [r for s in strokes for r in s["radii"]]
    return dict(budget=budget, mode=mode, layers=len(shapes), strokes=len(strokes),
                dabs=len(radii), varying_strokes=sum(len(set(s["radii"]))>1 for s in strokes),
                native_bytes=(folder/"C_group").stat().st_size, **metrics,
                sha256={p.name: digest(p) for p in sorted(folder.iterdir())})


def contact_plate(folder):
    """Two sparse gestures approaching the same boundary, over a black witness layer."""
    folder.mkdir()
    h, w = 48, 128
    yy, xx = np.indices((h,w))
    right = xx >= 54 + yy//4
    ref = np.zeros((h,w,3), np.uint8)
    ref[~right,0] = 255
    ref[right,2] = 255
    field = pen_field(ref)
    ideal = np.zeros_like(ref)
    shapes = [geometry(2, [w*SCALE//2,h*SCALE//2,w*SCALE,h*SCALE,0], (0,0,0))]
    contacts = []
    for path in ([(8,24,.25),(36,24,1.),(105,24,1.)], [(118,24,.5),(93,24,1.),(30,24,1.)]):
        dabs = replay(field, path)
        x, y, _ = path[0]
        ink = ref[y,x]
        for dab in dabs:
            sl, mask = dab.footprint()
            ideal[sl][mask] = ink
            shapes.append(dab.shape(ink))
        contacts.append(dict(events=path, rgb=ink.tolist(), dabs=[[d.x,d.y,d.r] for d in dabs]))
    native = roundtrip(folder, shapes, (w,h))
    for name, pixels in (("reference",ref),("intent",ideal)):
        Image.fromarray(pixels).save(folder / f"{name}.png")
    # Red and blue independently identify the two pens, including when both contribute.
    def leakage(pixels):
        wrong = np.where(right, pixels[:,:,0], pixels[:,:,2])
        return {"over_8": int((wrong>8).sum()), "over_127": int((wrong>127).sum()), "max": int(wrong.max())}
    result = dict(contacts=contacts, layers=len(shapes), ideal_wrong_side=leakage(ideal),
                  native_wrong_side=leakage(native))
    if result["ideal_wrong_side"]["max"] != 0:
        raise ValueError("pen intent crossed its colour boundary")
    dump(folder/"contacts.json", result)
    return result


def comparison(case_dir, size):
    w, h = size
    sheet = Image.new("RGB", (4*w,(h+20)*len(BUDGETS)), (24,24,24))
    draw = ImageDraw.Draw(sheet)
    for i, budget in enumerate(BUDGETS):
        for j, mode in enumerate(("reference", *MODES)):
            path = case_dir / ("reference.png" if j == 0 else f"{budget}-{mode}/native.png")
            top = i*(h+20)
            draw.text((j*w+4,top+2), f"{case_dir.name} / {mode} / {budget}", fill="white")
            with Image.open(path, formats=("PNG",)) as saved:
                sheet.paste(saved, (j*w,top+20))
    path = case_dir/"comparison.png"
    sheet.save(path)
    with Image.open(path, formats=("PNG",)) as saved:
        if not np.array_equal(np.asarray(saved), np.asarray(sheet)):
            raise ValueError("comparison sheet did not roundtrip")


def study(lane, split):
    rows = []
    inputs = []
    timings = []
    contact = contact_plate(lane/"contact")
    for partition, name, relative, sha in CASES:
        if split != "all" and split != partition:
            continue
        image = load_case(ROOT / relative, sha)
        field = pen_field(image)
        case_dir = lane / name
        case_dir.mkdir()
        Image.fromarray(image).save(case_dir / "reference.png")
        inputs.append(dict(name=name, split=partition, path=relative, sha256=sha,
                           reference_sha256=digest(case_dir/"reference.png"), size=list(image.shape[1::-1])))
        for budget in BUDGETS:
            for mode in MODES:
                started = perf_counter()
                row = evaluate(case_dir / f"{budget}-{mode}", image, field, budget, mode)
                timings.append(dict(case=name, budget=budget, mode=mode, seconds=perf_counter()-started))
                rows.append(dict(case=name, split=partition, **row))
                edge = row["native_edge_mae"]
                print(f"{partition} {name:10} {budget:4} {mode:10} layers={row['layers']:4} "
                      f"RMSE={row['native_rgb_rmse']:.3f} edgeMAE={round(edge,3) if edge is not None else 'n/a'}",
                      flush=True)
        comparison(case_dir, image.shape[1::-1])
    dump(lane/"timings.json", timings)
    # Presence of summary means every requested row was reopened and verified.
    dump(lane/"summary.json", dict(schema=1, python=sys.version.split()[0], numpy=np.__version__,
                                   pillow=pillow_version, inputs=inputs, rows=rows, contact=contact,
                                   source_sha256={p: digest(HERE/p) for p in ("pen.py","benchmark.py")}))


def main():
    mode, raw_lane = sys.argv[1:]
    lane = Path(raw_lane).resolve()
    if lane.is_relative_to(ROOT):
        raise ValueError("output must be outside the checkout")
    lane.mkdir()
    def offline(event, args):
        if event.startswith(("socket.", "subprocess.", "os.startfile", "os.spawn", "os.exec")) or event == "os.system":
            raise RuntimeError(f"not permitted in offline benchmark: {event}")
    sys.addaudithook(offline)
    if mode == "test":
        import unittest
        import test_pen
        result = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(test_pen))
        return int(not result.wasSuccessful())
    if mode not in ("all", "dev", "holdout"):
        raise ValueError("unknown study split")
    study(lane, mode)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
