"""CLI-only Fairlady export qualification. Read only the explicit car ZIP and QA
preparation; never discover a game, open a save, bind a socket or start Studio.
Run with the private test runner. Native templates and all outputs are disposable.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
from types import SimpleNamespace
import xml.etree.ElementTree as ET
import zipfile

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "KFPS.UI/tests"))
from test_studio_fitted_export import BCL, CAR, STOCK, FittedArtworkTests
from test_studio_offline_save_codec import project, shape
from kfps_livery_lab.fitted_export import _sample, _triangles
from kfps_livery_lab.garage_build import validate_build
from tools.livery.portable_mesh_converter import _glb_payloads
from tools.livery.render_contract import _archive_masks
from tools.livery.package import validate_full_livery_package


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def stock_points(doc, binary, config, stock, masks, wanted):
    """Choose artwork centres on real, front-facing, masked stock triangles."""
    points = {}
    for node in doc["scenes"][doc.get("scene",0)]["nodes"]:
        mesh = doc["meshes"][doc["nodes"][node]["mesh"]]
        meta = mesh["extras"]
        family, members = meta["kfps_part_type"], meta["kfps_part_option_ids"]
        role = meta["kfps_role"]
        if role not in ("paint", "glass") or (members and stock[family] not in members):
            continue
        eligible = [s for s in config["sections"] if s["kind"] == ("body" if role=="paint" else "glass")
                    and meta["kfps_allowed_sides"] & (1<<s["slot_index"])]
        if not any(s["section"] in wanted-points.keys() for s in eligible):
            continue
        for primitive in mesh["primitives"]:
            uv, normals, xyz, idx = _triangles(doc, binary, primitive)
            atlas = uv[idx].mean(axis=1)*config["uv_scale"]
            tri = xyz[idx]
            valid = ((atlas>=0)&(atlas<=1)).all(axis=1) & (np.linalg.norm(
                np.cross(tri[:,1]-tri[:,0], tri[:,2]-tri[:,0]), axis=1)>0)
            atlas, normal = atlas[valid], normals[idx[valid]].mean(axis=1)
            best, winner = np.full(len(atlas), 127.5), np.full(len(atlas), -1)
            for s in eligible:
                slot = s["slot_index"]
                coverage = _sample(masks[slot//4], atlas, slot%4)
                keep = (normal @ s["facing"] > 0) & (coverage > best)
                best[keep], winner[keep] = coverage[keep], slot
            for s in eligible:
                name = s["section"]
                if name not in wanted-points.keys() or (name=="Spoiler" and family!="RearWing"):
                    continue
                hits = np.flatnonzero(winner==s["slot_index"])
                if not hits.size:
                    continue
                chosen = hits[best[hits].argmax()]
                u,v = atlas[chosen]*[2048,1024]
                a,b,c,d,e,f = s["atlasToLocal"]
                points[name] = {"xy":[round(a*u+b*v+c-1024,3), round(512-(d*u+e*v+f),3)],
                                "mesh":mesh["name"], "part":family, "mask":float(best[chosen])}
    return points


def qualify(archive, prepared_file, build_file):
    prepared = json.loads(prepared_file.read_bytes())
    config = prepared["editor_config"]
    assert {k:config["vehicle"][k] for k in CAR} == CAR
    before = digest(archive)
    assert before == prepared["signature"]["archive_sha256"]
    captures = json.loads(build_file.read_bytes())
    assert captures["vehicle"] == CAR
    fitted = validate_build(captures["build"])["parts"]
    names = prepared["manifest"]["inspection_runtime"]["fidelity"]["part_names"]["names"]
    wing = next(r for r in names if r["part_type"]=="RearWing" and r["id"]==BCL)
    assert wing["manufacturer"] == "Big Country Labs" and wing["status"]=="resolved"
    with zipfile.ZipFile(archive) as source:
        parts = {int(r.attrib["PartId"]):[m.get("path") for m in r.findall("Model")]
                 for r in ET.fromstring(source.read("Manifest.xml")).iter("UpgradeablePart") if r.get("PartEnum")=="RearWing"}
        assert parts[STOCK] and parts[BCL]
    output = Path(tempfile.mkdtemp(prefix="fairlady-evidence-", dir=os.environ["TEMP"]))
    fixture = FittedArtworkTests()
    fixture.setUp()
    try:
        backend, base = fixture.backend, prepared_file.parent
        backend.prepared = prepared
        shutil.copyfile(base/"mesh/vehicle.glb", fixture.mesh)
        assert digest(fixture.mesh) == prepared["mesh_sha256"]
        document, binary = _glb_payloads(fixture.mesh)
        options = document["scenes"][document.get("scene",0)]["extras"]["kfps_part_options"]
        stock = {r["part_type"]:r["id"] for r in options if r["baseline"]}
        assert set(stock)==set(fitted) and stock["RearWing"]==STOCK
        masks, native = [], _archive_masks(SimpleNamespace(archive_path=archive, archive_name=archive.name))
        for i in range(3):
            target = fixture.root/f"mask{i}.png"
            shutil.copyfile(base/f"render/section-masks-{i}.png", target)
            backend.assets[f"api/local-render/mask/{i}"] = (target, "image/png")
            with Image.open(target) as image:
                masks.append(np.asarray(image.convert("RGBA")))
        for s in config["sections"]:
            image, _, mask_hash = native[s["slot"]]
            slot = s["slot_index"]
            assert s["mask_sha256"]==mask_hash and np.array_equal(masks[slot//4][:,:,slot%4],np.asarray(image.convert("L")))
        wanted = {"Front","Back","Left","Right","Top","Spoiler","FrontWindshield"}
        points = stock_points(document,binary,config,stock,masks,wanted)
        assert points.keys()==wanted, "Missing verification placement(s): " + ", ".join(sorted(wanted-points.keys()))
        evidence = {"archive_sha256":before, "mesh_sha256":digest(fixture.mesh), "verified_mask_channels":len(config["sections"]),
                    "wing_label":[wing["manufacturer"],wing["product"]], "wing_model_paths":{i:parts[i] for i in (STOCK,BCL)},
                    "points":points, "captured_fit":fitted, "runs":[]}
        print("Evidence directory:", output, flush=True)
        for build, selection in (("stock",stock), ("bcl",{**stock,"RearWing":BCL}), ("kit-bcl",{**fitted,"RearWing":BCL})):
            for section in sorted(wanted):
                x,y = points[section]["xy"]
                fixture.layout = project(section=section, x=x, y=y, scaleX=.15, scaleY=.15)
                fixture.layout.update(vehicle=dict(CAR), vehicle_parts=dict(selection))
                started = time.monotonic()
                status,data = fixture.route(package=True)
                row = {"build":build, "section":section, "status":status, "seconds":round(time.monotonic()-started,3)}
                if status==200:
                    path = output/f"{build}-{section}.kfpslivery"
                    path.write_bytes(data)
                    manifest = validate_full_livery_package(path, verify_previews=True)
                    assert manifest["vehicle"]["car_id"]==344 and manifest["vehicle"]["model_code"]==CAR["model_code"]
                    with zipfile.ZipFile(path) as result:
                        layers = json.loads(result.read("livery/layers.json"))["layers"]
                        assert len(layers)==1 and layers[0]["source_section"]==section
                        np.testing.assert_allclose(layers[0]["data"][:2], [x,y], atol=.001)
                        row["candidate_sha256"] = hashlib.sha256(result.read("source/fh6/C_livery")).hexdigest()
                else:
                    row["error"] = data["error"]
                print(json.dumps(row), flush=True)
                evidence["runs"].append(row)
        runs = {(r["build"],r["section"]):r for r in evidence["runs"]}
        for (build, section), row in runs.items():
            unchanged = build=="stock" or build=="bcl" and section!="Spoiler" or section=="FrontWindshield"
            assert row["status"]==(200 if unchanged else 422), row
            if unchanged:
                assert row["candidate_sha256"]==runs[("stock",section)]["candidate_sha256"]
            if build!="stock" and section=="Spoiler":
                assert "344006" in row["error"] and "no tagged paintable Spoiler surface" in row["error"]

        # Two visible Spoiler placements, separated by unrelated and hidden art.
        # Grouping and layer numbers must describe the emitted Spoiler layers only.
        x,y = points["Spoiler"]["xy"]
        layout = project([shape(),shape(x=4)], section="Spoiler", x=x, y=y, scaleX=.15, scaleY=.15)
        layout.update(vehicle=dict(CAR), vehicle_parts={**stock, "RearWing":BCL})
        layout["vinyls"][0]["name"] = "Wing numerals"
        layout["vinyls"] += [{"id":i, "name":n, "shapes":[shape()]} for i,n in [
            ("door","Door stripe"),("edge","Wing edge"),("hidden","Hidden wing")]]
        first = layout["placements"][0]
        lx,ly = points["Left"]["xy"]
        layout["placements"].extend([{**first,"id":"left","vinylId":"door","section":"Left","x":lx,"y":ly},
                                     {**first,"id":"hidden","vinylId":"hidden","visible":False},
                                     {**first,"id":"edge","vinylId":"edge","x":x+2}])
        fixture.layout = layout
        evidence["mixed_rejections"] = {}
        for package in (True,False):
            status, data = fixture.route(package=package)
            msg = data["error"]
            assert status==422 and all(s in msg for s in ("Spoiler","344006","Wing numerals [layers 1-2]","Wing edge [layer 3]"))
            assert not any(s in msg for s in ("Left:", "Door stripe","Hidden wing"))
            evidence["mixed_rejections"]["package" if package else "zip"] = msg
            print("Mixed package" if package else "Mixed ZIP", status, msg, flush=True)
        (output/"verification.json").write_text(json.dumps(evidence,indent=2),encoding="utf-8")
        assert before==digest(archive)
        assert fixture.before == tuple((fixture.root/name).read_bytes() for name in ("C_livery","header"))
    finally:
        fixture.doCleanups()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("archive","prepared","build"):
        parser.add_argument("--"+name, required=True,type=Path)
    args = parser.parse_args()
    qualify(args.archive,args.prepared,args.build)
