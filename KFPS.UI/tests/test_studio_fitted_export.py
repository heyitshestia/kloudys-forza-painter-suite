"""Socket-free Studio POSTs with a synthetic GLB, masks and owned template.

The Fairlady car/wing IDs come from garage-build-browser.mjs; the triangles
below deliberately exercise the comparison, not the shape of the real car.
"""
import copy
from datetime import datetime, timezone
from email.message import Message
import io
import json
from pathlib import Path
import struct
import sys
import tempfile
import threading
from types import SimpleNamespace
import unittest
import zipfile

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_studio_offline_save_codec import NAMES, project, template_bytes
from kfps_livery_lab.export_service import ExportService
from kfps_livery_lab.server import LiveryLabServer
from tools.livery.fh6_save_installer import build_destination_header
from tools.livery.package import validate_full_livery_package

CAR = {"car_id": 344, "model_code": "NIS_FairladyZ_03"}
STOCK, BCL = 344000, 344006


def write_mesh(path, *, stock_slot=5, fitted_role="trim", fitted_slot=5, stock_uv=None):
    binary, views, accessors, meshes = bytearray(), [], [], []

    def attribute(values, fmt, kind, component):
        while len(binary) % 4:
            binary.append(0)
        body = struct.pack("<" + fmt*len(values), *values)
        views.append({"buffer": 0, "byteOffset": len(binary), "byteLength": len(body)})
        binary.extend(body)
        accessors.append({"bufferView": len(views)-1, "type": kind, "componentType": component, "count": 3})
        return len(accessors)-1

    def mesh(family, ids, role, slot, uv=None):
        pos = attribute((0,0,0, 0,1,0, 0,0,1), "f", "VEC3", 5126)
        normal = attribute((1,1,0)*3, "f", "VEC3", 5126)
        tex = attribute(uv or (.25,.25, .75,.25, .25,.75), "f", "VEC2", 5126)
        index = attribute((0,1,2), "H", "SCALAR", 5123)
        meshes.append({"primitives":[{"attributes":{"POSITION":pos, "NORMAL":normal, "TEXCOORD_3":tex},
                                      "indices":index}], "extras":{
            "kfps_part_type":family, "kfps_part_option_ids":ids, "kfps_allowed_sides":1<<slot if role=="paint" else 0,
            "kfps_role":role, "kfps_livery_mapping":"native-uv3-car-mask" if role=="paint" else "unavailable-native-uv3-or-mask",
            "kfps_projection_sides":0}})

    mesh("CarBody", [], "paint", 3)
    mesh("CarBody", [], "paint", 5)  # Cannot stand in for a selected carbon wing.
    mesh("RearWing", [STOCK], "paint", stock_slot, stock_uv)
    mesh("RearWing", [BCL], fitted_role, fitted_slot)
    options = [{"id":ident, "part_type":"RearWing", "stock":ident==STOCK, "supported":True}
               for ident in (STOCK, BCL)]
    doc = {"asset":{"version":"2.0"}, "scene":0, "scenes":[{"nodes":list(range(len(meshes))),
        "extras":{"kfps_part_options":options}}], "nodes":[{"mesh":i} for i in range(len(meshes))],
        "meshes":meshes, "bufferViews":views, "accessors":accessors, "buffers":[{"byteLength":len(binary)}]}
    meta = json.dumps(doc).encode()
    meta += b" " * (-len(meta)%4)
    binary.extend(bytes(-len(binary)%4))
    path.write_bytes(struct.pack("<4sIIII", b"glTF", 2, 28+len(meta)+len(binary), len(meta), 0x4e4f534a)
                     + meta + struct.pack("<II", len(binary), 0x004e4942) + binary)


class FittedArtworkTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        art, header = self.root/"C_livery", self.root/"header"
        art.write_bytes(template_bytes(344))
        header.write_bytes(build_destination_header(title="Fixture", creator_tag=b"TEST0001",
            creator_name="Fixture", car_id=344, placement_count=11, now=datetime.now(timezone.utc)))
        self.before = (art.read_bytes(), header.read_bytes())
        self.mesh = self.root/"fitted.glb"
        write_mesh(self.mesh)
        self.backend = b = LiveryLabServer.__new__(LiveryLabServer)
        b.state_lock, b.render_lock = threading.RLock(), threading.Lock()
        b.token, b.httpd, b.workspace = "a"*43, SimpleNamespace(server_port=1234), self.root
        b.export_service, b.car_workspace, b.mask_pixels_cache = ExportService(art,CAR,NAMES), None, {}
        b.assets = {"api/local-mesh":(self.mesh,"model/gltf-binary")}
        for page, rgba in enumerate([(0,0,0,255), (0,255,0,0)]):
            mask = self.root/f"mask{page}.png"
            Image.new("RGBA", (64,64), rgba).save(mask)
            b.assets[f"api/local-render/mask/{page}"] = (mask,"image/png")
        b.prepared = {"editor_config":{"vehicle":CAR, "uv_scale":[1,1], "sections":[
            {"section":s, "slot_index":i, "kind":"body", "facing":f}
            for s,i,f in (("Left",3,[1,0,0]), ("Spoiler",5,[0,1,0]))]},
            "manifest":{"inspection_runtime":{"render_contract":{"mask_size":[64,64]}}}}
        self.layout = project(x=67, y=-24)
        self.layout.update(vehicle=dict(CAR), vehicle_parts={"RearWing":BCL})

    def route(self, package=False):
        route = "export-package" if package else "export-experiment"
        body = json.dumps({"project":self.layout,"title":"Test fit"} if package else self.layout).encode()
        headers = Message()
        headers["Host"], headers["Content-Type"], headers["Content-Length"] = "127.0.0.1:1234", "application/json", str(len(body))
        # handle() writes replies, including errors, through the real route exception boundary.
        replies = []
        self.backend.reply = lambda _,status,data,*args: replies.append((status,data))
        self.backend.handle(SimpleNamespace(command="POST", path=f"/{self.backend.token}/api/{route}",
                                           headers=headers, rfile=io.BytesIO(body)))
        self.assertEqual(len(replies),1)
        return replies[0]

    def test_invariant_panel_exports_with_carbon_wing_decodes_and_validates(self):
        self.layout["placements"].append({**self.layout["placements"][0], "id":"hidden", "section":"Spoiler", "visible":False})
        before = copy.deepcopy(self.layout)
        status, data = self.route(True)
        self.assertEqual(200, status, data if status!=200 else "")
        package = self.root/"fitted.kfpslivery"
        package.write_bytes(data)
        manifest = validate_full_livery_package(package, verify_previews=True)
        self.assertEqual((344, "NIS_FairladyZ_03"), tuple(manifest["vehicle"][key] for key in ("car_id","model_code")))
        with zipfile.ZipFile(package) as archive:
            self.assertIsNone(archive.testzip())
            layers = json.loads(archive.read("livery/layers.json"))["layers"]
            self.assertEqual([("Left",[67,-24])], [(r["source_section"],r["data"][:2]) for r in layers])
        self.assertEqual(before, self.layout)
        self.assertEqual(self.before, tuple((self.root/name).read_bytes() for name in ("C_livery","header")))

    def test_carbon_wing_cannot_borrow_body_or_stock_spoiler_mapping(self):
        self.layout["placements"][0]["section"] = "Spoiler"
        for stock_slot in (5,3):
            with self.subTest(stock_slot=stock_slot):
                write_mesh(self.mesh, stock_slot=stock_slot)
                status, error = self.route(True)
                self.assertEqual(422,status)
                self.assertRegex(error["error"], r"Spoiler.*RearWing.*344006")

    def test_added_or_disappearing_panel_blocks_even_with_common_mapped_body(self):
        for opts in ({"stock_slot":3}, {"fitted_role":"paint", "fitted_slot":3}):
            with self.subTest(opts=opts):
                write_mesh(self.mesh, **opts)
                status,error = self.route()
                self.assertEqual(422,status)
                self.assertRegex(error["error"], r"Left.*RearWing.*344000.*344006")

    def test_errors_label_emitted_art_only_bound_names_and_overflow_as_plain_text(self):
        source = self.layout["vinyls"][0]
        source["name"] = "Wing\n<script>" + "x"*100
        source["shapes"] *= 2
        first = self.layout["placements"][0]
        first["section"] = "Spoiler"
        self.layout["placements"].extend([{**first, "id":"ignored", "name":"invisible", "opacity":0},
            {**first, "id":"two", "name":"Stripe"}, {**first, "id":"three", "name":"overflow"}])
        for package in (True,False):
            status,data = self.route(package)
            msg = data["error"]
            self.assertEqual(422,status)
            self.assertTrue(all(s in msg for s in ("Wing [script]", "[layers 1-2]", "Stripe [layers 3-4]", "(+1 more)")))
            self.assertFalse(any(s in msg for s in ("<",">","\n","invisible","overflow","x"*36)))
            self.assertLess(len(msg),300)

    def test_changed_triangle_in_same_slot_must_be_disjoint_from_mask_not_just_centroid(self):
        path = self.backend.assets["api/local-render/mask/0"][0]
        mask = Image.new("RGBA",(64,64))
        mask.putpixel((26,26),(0,0,0,255))  # Healthy shared panel centroid.
        # Preserve its full 2x2 bilinear footprint.
        for x in (26,27):
            for y in (26,27):
                mask.putpixel((x,y),(0,0,0,255))
        mask.save(path)
        write_mesh(self.mesh, stock_slot=3, stock_uv=(.7,.7,.95,.7,.7,.95))
        self.assertEqual(200,self.route()[0])
        mask.putpixel((49,46),(0,0,0,255))  # Strictly inside, away from vertices and centroid.
        mask.save(path)
        self.assertEqual(422,self.route()[0])

    def test_unavailable_evidence_identity_and_ids_fail_closed(self):
        self.layout["placements"][0]["mesh_anchor"] = "wing_e"
        status,error = self.route()
        self.assertEqual(422,status)
        self.assertRegex(error["error"], "p on Left.*mesh_anchor")
        del self.layout["placements"][0]["mesh_anchor"]
        for value in (True, 123, "344006"):
            self.layout["vehicle_parts"]["RearWing"]=value
            status,error=self.route()
            self.assertEqual(422,status)
            self.assertIn("RearWing",error["error"])
        self.layout["vehicle_parts"]={"RearWing":BCL}
        self.layout["vehicle"]["model_code"]="OTHER"
        self.assertEqual(422,self.route()[0])
        self.layout["vehicle"]=dict(CAR)
        self.mesh.unlink()
        self.assertEqual(422,self.route()[0])
