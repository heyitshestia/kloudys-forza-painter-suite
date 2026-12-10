"""Run Studio's real local template picker and export endpoint with a disposable Garage."""
from contextlib import ExitStack
import http.client
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "tools/livery-studio/src")]
from kfps_livery_lab import (confirmation_preferences, host_bridge, language_preferences, preview_preferences,
                             server, source_editor, theme_context)
from kfps_livery_lab.save_codec import NAMES
from test_studio_package_handoff import make_package
from test_studio_offline_save_codec import project
from tools.livery.package import validate_full_livery_package


class TemplatePickerTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory(prefix="test-template-picker-")))
        for module in (server, host_bridge, confirmation_preferences, language_preferences, preview_preferences, theme_context):
            stack.enter_context(patch.object(module, "LAB_ROOT", self.root))
        stack.enter_context(patch.object(source_editor, "LAB", self.root))
        library = self.root / "library"
        library.mkdir()
        self.file = library / "My exact car.kfpslivery"
        make_package(self.file)
        self.vehicle = {"model_code": "TEST_CAR", "car_id": 3307}
        workspace = self.root / "runs" / "workspace"
        workspace.mkdir(parents=True)
        for module, key, value in [(host_bridge, "PACKAGE_LIBRARY", library),
                                   (host_bridge, "HANDOFF_ROOT", self.root / "runs" / "inbox")]:
            stack.enter_context(patch.object(module, key, value))
        stack.enter_context(patch("kfps_livery_lab.diagnostics.DEFAULT_ROOT", self.root / "logs"))
        masks = ["mask0.png", "mask1.png", "mask2.png"]
        for name in ("mesh.glb", "paint.png", *masks):
            (workspace / name).write_bytes(b"synthetic mesh placeholder; not rendered by the exporter")
        prepared = {"files": {"mesh": "mesh.glb", "paint": "paint.png", "masks": masks},
                    "manifest": {"inspection_runtime": {"local_mesh": True}},
                    "editor_config": {"vehicle": self.vehicle, "paint_size": [2048,1024],
                                      "sections": [{"section": n} for n in NAMES]}}
        self.server = server.LiveryLabServer(prepared, workspace, self.root / "install", renderer=object(),
                                             session_data_root=self.root / "runs/session",
                                             web_root=ROOT / "tools/livery-studio/src/web")
        self.server.start()
        stack.callback(self.server.close)

    def request(self, route, value=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.httpd.server_port, timeout=30)
        try:
            conn.request("GET" if value is None else "POST", f"/{self.server.token}/api/{route}",
                         None if value is None else json.dumps(value),
                         {"Origin": self.server.origin, "Content-Type": "application/json", **(headers or {})})
            reply = conn.getresponse()
            return reply.status, reply.read()
        finally:
            conn.close()

    def test_pick_export_reopen_then_reject_changed_template_without_adopting_it(self):
        value = project()
        value["vehicle"] = self.vehicle
        export = {"title":"Edited design", "project":value}
        self.assertEqual(409, self.request("export-package", export)[0])
        code, listing = self.request("library-template")
        self.assertEqual(200, code)
        choice, = json.loads(listing)["packages"]
        self.assertEqual("My exact car", choice["name"])
        original = self.file.read_bytes()
        code, body = self.request("library-template", {"id": choice["id"]})
        self.assertEqual(200, code, body)
        headers = {"X-KFPS-Library-Template": json.loads(body)["ref"]}
        with patch("kfps_livery_lab.package_handoff._READERS") as readers:
            readers.acquire.return_value = False
            code, body = self.request("export-package", export, headers)
            self.assertEqual(503, code)
            self.assertEqual("template-busy", json.loads(body)["code"])
        for _ in range(2):
            code, body = self.request("export-package", export, headers)
            self.assertEqual(200, code, body[:300])
            output = self.root / "new.kfpslivery"
            output.write_bytes(body)
            manifest = validate_full_livery_package(output)
            self.assertEqual(3307, manifest["livery"]["target_car_id"])
            self.assertEqual(1, manifest["livery"]["logical_placement_count"])
        self.assertEqual(original, self.file.read_bytes())
        self.assertEqual(409, self.request("export-package", export)[0], "no server-wide template adoption")
        self.file.write_bytes(original + b"changed")
        code, body = self.request("export-package", export, headers)
        self.assertEqual(409, code)
        self.assertIn(b"changed", body)

    def test_bad_wrong_car_untrusted_origin_and_empty_library(self):
        key = json.loads(self.request("library-template")[1])["packages"][0]["id"]
        self.assertEqual(403, self.request("library-template", {"id":key}, {"Origin":"null"})[0])
        self.assertEqual(400, self.request("library-template", {"id":"../outside"})[0])
        self.vehicle["car_id"] += 1
        code, body = self.request("library-template", {"id":key})
        self.assertEqual(409, code)
        self.assertIn(b"different car", body)
        self.file.write_bytes(b"not a package")
        self.assertEqual(409, self.request("library-template", {"id":key})[0])
        self.file.unlink()
        self.assertEqual([], json.loads(self.request("library-template")[1])["packages"])
