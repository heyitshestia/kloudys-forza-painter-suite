"""Synthetic, headless product-path tests. No network, process discovery, or launches."""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import socket
import ssl
import struct
import sys
import tempfile
import time
import unittest
from concurrent.futures import Future
from dataclasses import asdict, replace
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit
from urllib.error import HTTPError, URLError

UI = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(UI / "src"), str(UI.parent)]

from PySide6.QtCore import QCoreApplication, QProcess
from fh6_rtti_registry import (
    PROFILE_PIN_ENV, RegistryError, empty_registry, load_runtime_profiles, normalize_profile, registry_bytes, registry_with_profile,
)
from game_adapters import ADAPTERS, RunningGameProcess
from kfps_ui.fh6_build_preflight import ApprovalClient, ApprovalIssue, Build, OFFLINE_MAX_AGE, TemporaryOutage, _get, running_build
from live_memory_locator.fh6_recovery import merge_local_profiles, merge_compatible_profile_variants
from kfps_ui.transfer_service import TransferService
from kfps_ui import fh6_admin
from tools.fh6_rtti_calibrator import fh6_build_identity as identity

APP = QCoreApplication.instance() or QCoreApplication([])
BUILD = Build("fh6", "1.2.3.4", 0x300000, "xbox", "x64", identity.SCHEMA, "1" * 64)
PACKAGE = identity.XboxPackage("fh6", BUILD.game_build, "xbox", "x64", identity.SCHEMA,
                               "Microsoft.ForteBaseGame_1.2.3.4_x64__8wekyb3d8bbwe")
TARGET = RunningGameProcess(ADAPTERS["fh6"], 1234, "ForzaHorizon6.exe")
PROFILE = normalize_profile({**asdict(BUILD), "descriptor_offset": 64,
                             "vtable_offsets": [32], "update_code": "TEST"})
REGISTRY = registry_bytes(registry_with_profile(empty_registry(), PROFILE))


def status(state, **extra):
    data = {"protocol": 1, "build": asdict(BUILD), "state": state, **extra}
    encoded = json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode()
    return 200, '"' + hashlib.sha256(encoded).hexdigest() + '"', encoded


REVISION = hashlib.sha256(json.dumps(PROFILE, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":")).encode()).hexdigest()
APPROVED = status("approved", profile_id=PROFILE["profile_id"], profile_sha256=REVISION)


def community(profile):
    raw = json.dumps(profile, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()
    return status("community", profile=profile, profile_id=profile["profile_id"],
                  profile_sha256=hashlib.sha256(raw).hexdigest())


def trial_reply(target, **changes):
    previous = replace(target, game_build="1.2.3.3", **(
        {"package_full_name": target.package_full_name.replace("1.2.3.4", "1.2.3.3")}
        if isinstance(target, identity.XboxPackage) else {"exe_sha256": "f" * 64, "module_size": BUILD.module_size}))
    source = normalize_profile({**PROFILE, "game_build": previous.game_build, "evidence": {
        "workflow": "six_step_template_calibration", "confidence": "high", "scan_count": 6,
        "distinct_counts": [3000, 2997, 2994, 2991, 2988, 2985]}})
    trial = json.loads(community(source)[2])
    del trial["protocol"], trial["state"]
    trial.update(build=asdict(previous))
    trial.update(changes)
    return status("unknown", build=asdict(target), trial=trial)


def image_header():
    header = bytearray(256)
    header[:2] = b"MZ"
    struct.pack_into("<I", header, 60, 128)
    header[128:132] = b"PE\0\0"
    struct.pack_into("<H", header, 132, 0x8664)
    struct.pack_into("<H", header, 148, 112)
    struct.pack_into("<H", header, 152, 0x20B)
    struct.pack_into("<I", header, 208, BUILD.module_size)
    return header


class Fixture(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.get = Mock()
        self.clock = Mock(return_value=1000)
        def seal(data):
            return data + hmac.digest(b"synthetic-only", data, "sha256")
        def unseal(data):
            if not hmac.compare_digest(seal(data[:32]), data):
                raise ValueError
            return data[:32]
        self.options = dict(protect=seal, unprotect=unseal, now=self.clock)
        self.client = ApprovalClient(self.root, self.get, **self.options)
        self.enterContext(patch.dict(os.environ, KFPS_DISABLE_RTTI_UPDATE="0"))


class ApprovalTests(Fixture):
    def test_preflight_uses_the_registry_client_identity_and_revalidates(self):
        with patch("kfps_ui.fh6_build_preflight.build_opener") as opener:
            response = opener.return_value.open.return_value
            response.status = 200
            response.read.return_value = b"{}"
            _get("https://synthetic.invalid/v1/builds/status?game=fh6", '"cached"', 4096)
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.get_header("User-agent"), "KFPS-RTTI-Updater/1")
            self.assertEqual(request.get_header("Cache-control"), "no-cache")
            self.assertEqual(request.get_header("If-none-match"), '"cached"')
            self.assertEqual(request.get_header("X-kfps-local-trial"), "1")
            _get("https://synthetic.invalid/v1/RTTI.dat", "", 4096)
            self.assertIsNone(opener.return_value.open.call_args.args[0].get_header("X-kfps-local-trial"))

    def approve(self):
        self.get.side_effect = [APPROVED, (200, "", REGISTRY)]
        self.assertEqual(self.client.check(BUILD), "approved")

    def test_exact_conditional_revalidation_and_restart(self):
        self.get.side_effect = [APPROVED, (200, "", REGISTRY), (304, APPROVED[1], b""), (304, APPROVED[1], b"")]
        self.assertEqual(self.client.check(BUILD), "approved")
        query = parse_qs(urlsplit(self.get.call_args_list[0].args[0]).query)
        self.assertEqual(query, {k: [str(v)] for k, v in asdict(BUILD).items()})
        self.assertEqual(self.client.check(BUILD), "approved")
        self.assertEqual(self.get.call_args_list[2].args[1], APPROVED[1])
        # A restarted client revalidates the status; accepted bytes are kept
        # independently of the mutable global runtime registry.
        self.assertEqual(ApprovalClient(self.root, self.get, **self.options).check(BUILD), "approved")
        self.assertEqual(self.get.call_args_list[3].args[1], APPROVED[1])
        self.assertEqual(self.client._record(BUILD)["profile"], PROFILE)
        self.assertFalse(self.client.path.exists())

    def test_conditional_cache_does_not_cross_version_size_store_or_file_hash(self):
        for other in (replace(BUILD, game_build="1.2.3.5"), replace(BUILD, module_size=0x400000),
                      replace(BUILD, storefront="steam"), replace(BUILD, exe_sha256="2"*64)):
            self.approve()
            self.get.side_effect = [(304, '"tag"', b"")]
            with self.assertRaises(ValueError):
                self.client.check(other)
            self.assertEqual(self.get.call_args.args[1], "")

    def test_fresh_miss_clears_approval_and_never_uses_disk_as_authority(self):
        for state, extra in (("in_progress", {"expires_at": 2000000000}), ("unknown", {}), ("ambiguous", {})):
            self.approve()
            self.get.side_effect = [status(state, **extra), (304, '"tag"', b"")]
            self.assertEqual(self.client.check(BUILD), state)
            with self.assertRaises(ValueError):
                self.client.check(BUILD)

    def test_mismatch_unavailable_or_malformed_never_authorizes(self):
        for response in (
            (304, '"tag"', b""), (500, "", b""), (200, "", b"not json"),
            status("approved", build={**asdict(BUILD), "module_size": float(BUILD.module_size)}),
            status("approved", build=asdict(replace(BUILD, game_build="1.0.0.0"))),
            status("approved", build={k: getattr(BUILD, k) for k in ("game", "game_build", "module_size")},
                   profile_id=PROFILE["profile_id"], profile_sha256=REVISION),
            status("approved", profile_id=PROFILE["profile_id"]),
            status("in_progress"), status("leased"), status("approved", profile_id="wrong"),
        ):
            with self.subTest(response=response):
                self.get.return_value = response
                with self.assertRaises(ValueError):
                    self.client.check(BUILD)
                self.assertFalse(self.client.path.exists())

    def test_preserves_cache_on_wrong_registry_identity_or_build(self):
        self.client.path.parent.mkdir(parents=True)
        before = registry_bytes(empty_registry())
        self.client.path.write_bytes(before)
        for change in ({"game_build": "Other"}, {"module_size": 0x500000}, {"update_code": "OTHER"},
                       {"calibrator_version": "other"}):
            payload = registry_bytes(registry_with_profile(empty_registry(), {**PROFILE, **change}))
            self.get.side_effect = [APPROVED, (200, "", payload)]
            with self.assertRaises(ValueError):
                self.client.check(BUILD)
            self.assertEqual(self.client.path.read_bytes(), before)

    def test_pins_exact_revision_without_modifying_other_versions(self):
        old = normalize_profile({**PROFILE, "game_build": "Old", "update_code": "OLD"})
        cache = registry_with_profile(registry_with_profile(empty_registry(), PROFILE), old)
        self.client.path.parent.mkdir(parents=True)
        self.client.path.write_bytes(registry_bytes(cache))
        self.get.side_effect = [APPROVED]
        self.assertEqual(self.client.check(BUILD), "approved")
        self.assertEqual(json.loads(self.client.path.read_bytes())["profiles"], [old, PROFILE])
        self.assertEqual(json.loads(self.client.pin)["profile"], PROFILE)

    def test_two_weak_tuple_profiles_only_the_bound_revision_is_selected(self):
        extra = normalize_profile({**PROFILE, "update_code": "CONFLICT"})
        ambiguous = registry_bytes(registry_with_profile(registry_with_profile(empty_registry(), extra), PROFILE))
        self.client.path.parent.mkdir(parents=True)
        self.client.path.write_bytes(ambiguous)
        self.get.side_effect = [APPROVED]
        self.assertEqual(self.client.check(BUILD), "approved")
        self.assertEqual(json.loads(self.client.path.read_bytes())["profiles"], [PROFILE, extra])

    def test_invalid_store_arch_schema_version_or_hash_is_not_a_key(self):
        for change in ({"storefront": ""}, {"arch": "arm64"}, {"calibration_schema": ""},
                       {"exe_sha256": "A"*64}, {"game_build": "01.2.3.4"}, {"game_build": "1.2.65536.4"}):
            with self.assertRaises(ValueError):
                replace(BUILD, **change)

    def test_disabled_means_no_request(self):
        with patch.dict(os.environ, KFPS_DISABLE_RTTI_UPDATE="1"), self.assertRaises(ValueError):
            self.client.check(BUILD)
        self.get.assert_not_called()

    def test_tampered_or_cross_store_disk_record_never_supplies_a_validator(self):
        self.approve()
        record_path = self.client._record_path(BUILD)
        record = json.loads(record_path.read_bytes())
        other = replace(BUILD, storefront="steam")
        self.client._record_path(other).write_bytes(record_path.read_bytes())
        self.assertFalse(self.client.has_exact_cache(other))
        record["profile"]["created_utc"] = "different"
        record_path.write_text(json.dumps(record))
        self.assertFalse(self.client.has_exact_cache(BUILD))
        self.get.side_effect = [(304, APPROVED[1], b"")]
        with self.assertRaises(ValueError):
            self.client.check(BUILD)
        self.assertEqual(self.get.call_args.args[1], "")

    def test_registry_wire_fields_cannot_be_filled_dropped_or_duplicated(self):
        for edit in ("missing", "extra", "duplicated"):
            raw = json.loads(REGISTRY)
            if edit == "missing":
                del raw["profiles"][0]["calibrator_version"]
            elif edit == "extra":
                raw["profiles"][0]["extra"] = "not approved"
            else:
                raw["profiles"].append(raw["profiles"][0])
            self.get.side_effect = [APPROVED, (200, "", json.dumps(raw).encode())]
            with self.assertRaises(ValueError):
                self.client.check(BUILD)

    def test_last_known_only_for_real_transport_failure_or_502_503_504(self):
        self.approve()
        for err, expected in ((TimeoutError(), TemporaryOutage), (socket.gaierror(), TemporaryOutage),
                              (ConnectionRefusedError(), TemporaryOutage), (ssl.SSLError(), URLError)):
            with patch("kfps_ui.fh6_build_preflight.build_opener") as opener:
                opener.return_value.open.side_effect = URLError(err)
                with self.assertRaises(expected):
                    _get("https://synthetic.invalid", "", 4096)
        self.clock.return_value += OFFLINE_MAX_AGE - 1
        for response in (TemporaryOutage(), (502, "", b""), (503, "", b""), (504, "", b"")):
            self.get.side_effect = [response]
            restarted = ApprovalClient(self.root, self.get, **self.options)
            self.assertEqual(restarted.check(BUILD), "last_known")
            self.assertEqual(json.loads(restarted.pin)["profile_sha256"], REVISION)
            self.assertEqual(restarted._record(BUILD)["accepted_at"], 1000)
        self.clock.return_value += 2
        self.get.side_effect = [TemporaryOutage()]
        with self.assertRaises(TemporaryOutage):
            self.client.check(BUILD)

    def test_definitive_negative_invalid_or_security_failure_revokes_offline_fallback(self):
        for response in (status("ambiguous"), status("unknown"), status("in_progress", expires_at=2000000000),
                         status("approved", profile_id=PROFILE["profile_id"], profile_sha256="b"*64),
                         (200, "", b"bad"), (403, "", b""), (404, "", b""), (429, "", b""),
                         status("approved", build=asdict(replace(BUILD, storefront="steam"))),
                         URLError(ssl.SSLError())):
            self.approve()
            self.get.side_effect = [response, (200, "", REGISTRY)]
            try:
                self.assertNotEqual(self.client.check(BUILD), "last_known")
            except (ValueError, URLError):
                pass
            self.get.side_effect = [TemporaryOutage()]
            with self.assertRaises(TemporaryOutage):
                self.client.check(BUILD)
            self.assertFalse(self.client.pin)

    def test_tampering_or_clock_rollback_never_grants_offline(self):
        self.approve()
        self.clock.return_value = 999
        self.get.side_effect = [TemporaryOutage()]
        with self.assertRaises(TemporaryOutage):
            self.client.check(BUILD)
        record = self.client._record(BUILD)
        record["accepted_at"] = 998
        self.client._record_path(BUILD).write_text(json.dumps(record))
        self.get.side_effect = [TemporaryOutage()]
        with self.assertRaises(TemporaryOutage):
            self.client.check(BUILD)

    def test_metadata_comes_only_from_selected_executable(self):
        header = image_header()
        package = self.root / "Microsoft.ForteBaseGame_1.2.3.4_x64__8wekyb3d8bbwe"
        package.mkdir()
        path = package / TARGET.process_name
        path.write_bytes(header)
        with patch("kfps_ui.fh6_build_preflight.psutil.Process") as meta, patch.object(
                identity, "_registered_package", return_value=package) as registration, patch.object(
                identity, "_registered_steam_folder", return_value=True) as steam, patch.object(
                identity, "_file_version", return_value=BUILD.game_build), patch.object(
                identity, "_stream_sha256", wraps=identity._stream_sha256) as hashed:
            meta.return_value.exe.return_value = str(path)
            expected = replace(BUILD, storefront="steam", exe_sha256=hashlib.sha256(header).hexdigest())
            with patch.object(Path, "open", side_effect=PermissionError("unreadable image")):
                self.assertEqual(running_build(TARGET), PACKAGE)
            hashed.assert_not_called()
            registration.return_value = None
            with self.assertRaises(ValueError):
                running_build(TARGET)
            unpackaged = self.root / "steamapps/common/Test" / TARGET.process_name
            unpackaged.parent.mkdir(parents=True)
            unpackaged.write_bytes(header)
            meta.return_value.exe.return_value = str(unpackaged)
            # Exercise both a settled install and multiple writes in one clock tick.
            with unpackaged.open("rb") as stream:
                stamp = identity.file_handle_stamp(stream)
            with patch.object(identity, "time_ns", return_value=stamp[-1] + 3_000_000_000):
                self.assertEqual(running_build(TARGET), expected)
                self.assertEqual(running_build(TARGET), expected)
                hashed.assert_called_once()
            steam.return_value = False
            with self.assertRaises(ValueError):
                running_build(TARGET)
            steam.return_value = True
            before = unpackaged.stat()
            with patch.object(identity, "time_ns", return_value=stamp[-1]), patch.object(
                    identity, "file_handle_stamp", return_value=stamp):
                self.assertEqual(running_build(TARGET), expected)
                header[-1] = 77
                unpackaged.write_bytes(header)
                os.utime(unpackaged, ns=(before.st_atime_ns, before.st_mtime_ns))
                self.assertEqual(running_build(TARGET).exe_sha256, hashlib.sha256(header).hexdigest())
            self.assertEqual(running_build(TARGET).exe_sha256, hashlib.sha256(header).hexdigest())
            self.assertNotEqual(running_build(TARGET).exe_sha256, expected.exe_sha256)
            struct.pack_into("<H", header, 132, 0xaa64)
            unpackaged.write_bytes(header)
            with self.assertRaises(ValueError):
                running_build(TARGET)
            unpackaged.write_bytes(b"malformed")
            with self.assertRaises(ValueError):
                running_build(TARGET)


    def test_registered_package_identity_requires_the_selected_root_and_exact_fh6_name(self):
        manifest = self.root / "AppxManifest.xml"
        path = self.root / TARGET.process_name
        with patch.object(identity, "_registered_package", return_value=self.root) as registration:
            for name in ("OtherGame", "Microsoft.ForteBaseGame"):
                manifest.write_text(f'<Package><Identity Name="{name}" Version="1.2.3.4" /></Package>')
                package = identity.xbox_package_for(path)
                self.assertEqual(package, PACKAGE if name == "Microsoft.ForteBaseGame" else None)
            registration.return_value = self.root.parent
            self.assertIsNone(identity.xbox_package_for(path))
            registration.return_value = None
            self.assertIsNone(identity.xbox_package_for(path))
        for change in ({"arch": "x86"}, {"storefront": "steam"}, {"game_build": "1.2.3.5"},
                       {"package_full_name": "Microsoft.Other_1.2.3.4_x64__8wekyb3d8bbwe"}):
            with self.assertRaises(ValueError):
                replace(PACKAGE, **change)

    def test_package_cache_pin_and_status_cannot_cross_store_or_version(self):
        profile = normalize_profile({**PROFILE, "evidence": {
            "workflow": "six_step_template_calibration", "confidence": "high", "scan_count": 6,
            "distinct_counts": [3000, 2997, 2994, 2991, 2988, 2985]}})
        same_version = replace(BUILD, storefront="steam")
        newer = replace(PACKAGE, game_build="1.2.3.5",
                        package_full_name=PACKAGE.package_full_name.replace("1.2.3.4", "1.2.3.5"))
        code, tag, raw = community(profile)
        result = json.loads(raw)
        result["build"] = asdict(PACKAGE)
        reply = code, tag, json.dumps(result).encode()
        self.get.side_effect = [reply, TemporaryOutage(), reply, reply, reply]
        self.assertEqual(self.client.check(PACKAGE), "community")
        self.assertFalse(self.client.has_exact_cache(PACKAGE))
        pin = self.client.pin
        with patch.dict(os.environ, {PROFILE_PIN_ENV: pin}):
            self.assertEqual(load_runtime_profiles(self.root, {})[0][0]["profile_id"], profile["profile_id"])
        self.client.finish_candidate(True)
        self.assertEqual(self.client.check(PACKAGE), "last_known")
        for other in (same_version, BUILD, newer):
            self.assertFalse(self.client.has_exact_cache(other))
            with self.assertRaises(ApprovalIssue):
                self.client.check(other)
            self.assertFalse(self.client.pin)
        record = json.loads(pin)
        record["build"]["storefront"] = "steam"
        with patch.dict(os.environ, {PROFILE_PIN_ENV: json.dumps(record)}), self.assertRaises(RegistryError):
            load_runtime_profiles(self.root, {})


class TransferTests(Fixture):
    def setUp(self):
        super().setUp()
        self.service = TransferService(SimpleNamespace(runtime_root=self.root, app_root=self.root,
            ui_root=UI, python_executable=sys.executable), Mock(), Mock())
        self.addCleanup(self.service.close)
        self.service._approval = self.client
        self.detect = self.enterContext(patch("kfps_ui.transfer_service.detect_single_running_game", return_value=TARGET))
        self.birth = self.enterContext(patch("kfps_ui.transfer_service._birth", return_value=12.34))
        self.metadata = self.enterContext(patch("kfps_ui.transfer_service.running_build", return_value=BUILD))
        self.post = self.enterContext(patch("kfps_ui.fh6_calibration._request_json", side_effect=AssertionError))
        self.launch = self.enterContext(patch.object(self.service._process, "start"))

    def finish_check(self):
        # Drive the actual timer callback without running a window or event loop.
        from concurrent.futures import wait
        self.assertFalse(wait([self.service._check], timeout=3).not_done)
        self.service._tick_gate()

    def test_approved_import_passes_existing_user_request_to_bridge(self):
        src = self.root / "synthetic.json"
        src.write_text("{}")
        self.service.jsons.selectedPath = str(src)
        self.get.side_effect = [APPROVED, (200, "", REGISTRY)]
        self.service.importJson(str(src), 10, True)
        self.service.exportJson(20)
        self.launch.assert_not_called()
        self.finish_check()
        self.detect.assert_called_once()
        self.assertEqual(self.launch.call_args.args[1][2:],
                         ["import", "--game", "fh6", "--pid", "1234", "--layer-count", "10",
                          "--json", str(src), "--clear-unused"])
        self.assertEqual(self.service._process.processEnvironment().value("KFPS_DISABLE_RTTI_UPDATE"), "1")
        pin = self.service._process.processEnvironment().value(PROFILE_PIN_ENV)
        other = normalize_profile({**PROFILE, "update_code": "UNRELATED"})
        with patch.dict(os.environ, {PROFILE_PIN_ENV: pin}), patch(
                "live_memory_locator.fh6_recovery.load_local_profiles", side_effect=AssertionError):
            profiles, meta = load_runtime_profiles(self.root, other, downloader=Mock(side_effect=AssertionError))
            self.assertEqual(meta["refresh"]["result"], "pinned")
            self.assertEqual([normalize_profile(p) for p in merge_local_profiles(self.root, [other, *profiles])], [PROFILE])
            with self.assertRaises(ValueError):
                merge_compatible_profile_variants(self.root, other)
        with patch.dict(os.environ, {PROFILE_PIN_ENV: "{}"}), self.assertRaises(RegistryError):
            load_runtime_profiles(self.root, other)

    def test_voluntary_wait_resumes_only_original_export_once(self):
        self.get.side_effect = [status("unknown"), status("in_progress", expires_at=2000000000),
                                APPROVED, (200, "", REGISTRY), (304, '"tag"', b"")]
        self.service.exportJson(10)
        self.finish_check()
        self.assertEqual(self.service.preflightState, "missing")
        self.assertIn("six-step", self.service.preflightDetail)
        self.assertIn("automatically", self.service.preflightDetail)
        self.post.assert_not_called()
        self.launch.assert_not_called()
        self.service.waitForApproval()
        for _ in range(2):
            self.service._tick_gate()
            self.finish_check()
        self.assertTrue(self.service.running)
        self.service._tick_gate()
        self.launch.assert_called_once()
        self.assertEqual(self.launch.call_args.args[1][2:], ["export", "--game", "fh6", "--pid", "1234", "--layer-count", "10"])

    def test_not_now_discards_request_without_checking_enrollment(self):
        self.get.side_effect = [status("unknown")]
        self.service.exportJson(12)
        self.finish_check()
        self.service.declineCalibration()
        self.service.calibrationHandoff()
        self.assertEqual(self.service.status, "Calibration declined")
        self.assertIsNone(self.service._pending_transfer)
        self.post.assert_not_called()
        self.launch.assert_not_called()
        self.assertEqual(self.get.call_count, 1)

    def test_trial_rejects_mixed_stores_future_versions_and_corrupt_profiles(self):
        trial = json.loads(trial_reply(BUILD)[2])["trial"]
        for changes in ({"build": {**trial["build"], "storefront": "steam"}},
                        {"build": asdict(PACKAGE)}, {"build": asdict(BUILD)},
                        {"build": {**trial["build"], "game_build": "1.2.3.5"}},
                        {"profile_sha256": "1" * 64}, {"profile": PROFILE}):
            with self.subTest(changes=changes), patch("kfps_ui.fh6_build_preflight._check_trial_once") as check:
                self.get.return_value = trial_reply(BUILD, **changes)
                self.service.exportJson(17)
                self.finish_check()
                self.assertEqual(self.service.preflightState, "retry")
                check.assert_not_called()
                self.service.cancelPreflight()
        self.post.assert_not_called()
        self.launch.assert_not_called()

    def _trial_fixture(self, target):
        self.metadata.return_value = target
        self.get.return_value = trial_reply(target)
        self.session = self.enterContext(patch("native.process_memory_session"))
        self.enterContext(patch("fh6_probe.get_base_address", return_value=1000))
        self.enterContext(patch("fh6_probe.read_pe_image_size", return_value=BUILD.module_size + 4096))
        self.enterContext(patch("fh6_probe.read_u64", return_value=1200))
        self.enterContext(patch("fh6_probe.read_u32", side_effect=lambda _, address: {
            1200: 1, 1212: 64, 1220: 200}[address]))
        return self.enterContext(patch("fh6_probe.read_process_memory", return_value=b"TEST"))

    def _assert_compatible(self, target):
        self.service.exportJson(715)
        self.finish_check()
        self.launch.assert_called_once()
        self.assertIn("verified locally", self.service.status)
        self.assertEqual(self.launch.call_args.args[1][-1], "715")
        pin = self.service._process.processEnvironment().value(PROFILE_PIN_ENV)
        self.assertEqual(json.loads(pin)["build"], asdict(target))
        with patch.dict(os.environ, {PROFILE_PIN_ENV: pin}):
            profiles, meta = load_runtime_profiles(self.root, {})
            self.assertEqual(meta["refresh"]["result"], "pinned")
            self.assertEqual((profiles[0]["game_build"], profiles[0]["module_size"]),
                             (target.game_build, BUILD.module_size + 4096))
        self.service._finished(0, QProcess.NormalExit)
        self.assertFalse(self.client.has_exact_cache(target))
        self.assertFalse(self.client.path.exists())
        self.assertFalse(self.client.rejected)
        self.post.assert_not_called()

    def _steam_trial(self, *, registered=True):
        self.trial = json.loads(trial_reply(replace(BUILD, storefront="steam"))[2])["trial"]
        self.latest = (200, "", json.dumps({"protocol": 1, "state": "trial", "trial": self.trial}).encode())
        self.get.return_value = self.latest
        self.exe = self.root / "steamapps/common/FH6" / TARGET.process_name
        self.exe.parent.mkdir(parents=True)
        self.exe.write_bytes(image_header())
        self.manifest = self.root / "steamapps/appmanifest_2483190.acf"
        self.metadata.side_effect = running_build
        proc = self.enterContext(patch("kfps_ui.fh6_build_preflight.psutil.Process"))
        proc.return_value.exe.return_value = str(self.exe)
        self.enterContext(patch.object(identity, "_registered_steam_folder", return_value=registered))
        self.version = self.enterContext(patch.object(identity, "_file_version", side_effect=ValueError("private")))
        self.session = self.enterContext(patch("native.process_memory_session", side_effect=AssertionError))

    def test_missing_steam_registration_uses_manifest_for_transfer_only(self):
        self._steam_trial(registered=False)
        self.manifest.write_text('"AppState"\n{\n\t"appid"\t"2483190"\n\t"installdir"\t"FH6"\n"Depots"\n{\n}\n}')
        with self.assertRaises(ValueError):
            running_build(TARGET)  # No relaxed identification for calibration.
        src = self.root / "synthetic.json"
        src.write_text("{}")
        self.service.jsons.selectedPath = str(src)
        self.service.importJson(str(src), 25, True)
        self.finish_check()
        self.get.assert_called_once()
        self.assertTrue(self.get.call_args.args[0].endswith("/builds/latest?storefront=steam"))
        self.session.assert_not_called()  # Validation belongs to the normal transfer, not two lookups.
        self.launch.assert_called_once()
        self.assertEqual(self.launch.call_args.args[1][2:], [
            "import", "--game", "fh6", "--pid", "1234", "--layer-count", "25", "--json", str(src), "--clear-unused"])
        self.assertIn("trying the latest Steam calibration", self.service.liveLog)
        pin = self.service._process.processEnvironment().value(PROFILE_PIN_ENV)
        self.assertTrue(json.loads(pin)["source_only"])
        self.assertNotIn(self.root.name, pin)
        with patch.dict(os.environ, {PROFILE_PIN_ENV: pin}):
            profiles, meta = load_runtime_profiles(self.root, {})
            self.assertEqual(meta["refresh"]["result"], "pinned")
            self.assertEqual(normalize_profile(profiles[0]), self.trial["profile"])
            self.assertEqual(profiles[0]["_registry_source"], "transfer_candidate")
            with self.assertRaises(ValueError):
                merge_compatible_profile_variants(self.root, PROFILE)
        self.service._finished(0, QProcess.NormalExit)
        self.assertFalse(self.client.path.parent.exists())
        self.post.assert_not_called()

    def test_missing_version_or_failed_digest_tries_latest_for_each_export(self):
        self._steam_trial()
        for fail_version in (True, False):
            self.version.side_effect = ValueError() if fail_version else None
            self.version.return_value = BUILD.game_build
            with patch.object(identity, "_stream_sha256", side_effect=OSError("read interrupted")):
                self.service.exportJson(715)
                self.finish_check()
            self.launch.assert_called_once()
            self.assertEqual(self.launch.call_args.args[1][2:], ["export", "--game", "fh6", "--pid", "1234",
                                                                 "--layer-count", "715"])
            self.service._finished(0, QProcess.NormalExit)
            self.launch.reset_mock()
        self.assertEqual(self.get.call_count, 2)
        self.session.assert_not_called()
        self.assertFalse(self.client.path.parent.exists())
        self.post.assert_not_called()

    def test_missing_metadata_cannot_override_invalid_store_image_or_permission_failure(self):
        self._steam_trial(registered=False)
        for manifest in ('', '"AppState"\n{\n"appid" "2483190"\n"installdir" "Other"\n}',
                         '"AppState"\n{\n"appid" "111"\n"installdir" "FH6"\n}',
                         '"AppState"\n{\n"nested"\n{\n"appid" "2483190"\n"installdir" "FH6"\n}\n}'):
            self.manifest.write_text(manifest)
            self.service.exportJson(25)
            self.finish_check()
            self.assertEqual(self.service.status, "FH6 source unavailable")
        with patch.object(identity, "_registered_steam_folder", return_value=True):
            with patch.object(identity, "_package_version", return_value=BUILD.game_build):
                self.service.exportJson(25)
                self.finish_check()
                self.assertEqual(self.service.status, "FH6 source unavailable")
            with patch.object(identity, "file_handle_stamp", side_effect=PermissionError("private")):
                self.service.exportJson(25)
                self.finish_check()
            self.assertIn("denied", self.service.liveLog)
            self.exe.write_bytes(b"bad")
            self.service.exportJson(25)
            self.finish_check()
            self.assertEqual(self.service.status, "FH6 source unavailable")
        self.get.assert_not_called()
        self.session.assert_not_called()
        self.launch.assert_not_called()
        self.post.assert_not_called()

    def test_latest_trial_rejects_bad_responses_without_calibration_or_reusing_pin(self):
        self._steam_trial()
        source = self.trial["build"]
        for payload in [
                {"state": "unknown"}, {"state": "ambiguous"}, {"state": "approved", "trial": self.trial},
                *({"state": "trial", "trial": {**self.trial, **patches}} for patches in (
                    {"build": asdict(PACKAGE)}, {"build": {**source, "storefront": "xbox"}},
                    {"build": {**source, "module_size": BUILD.module_size + 1}}, {"profile": PROFILE},
                    {"profile_sha256": "0"*64}, {"profile_id": "wrong"}))]:
            with self.subTest(state=payload["state"]):
                self.client.pin = "stale"
                self.get.return_value = (200, "", json.dumps({"protocol": 1, **payload}).encode())
                self.service.exportJson(25)
                self.finish_check()
                self.assertEqual(self.service.preflightState, "retry")
                self.assertFalse(self.client.pin)
                self.assertFalse(self.client.rejected)
                self.service.cancelPreflight()
        self.assertFalse(self.client.path.parent.exists())
        self.session.assert_not_called()
        self.launch.assert_not_called()
        self.post.assert_not_called()

    def test_versionless_xbox_uses_only_xbox_for_both_live_operations(self):
        exe = self.root / "XboxGames/Forza Horizon 6/Content" / TARGET.process_name
        exe.parent.mkdir(parents=True)
        manifest = exe.parent / "MicrosoftGame.config"
        self.metadata.side_effect = running_build
        proc = self.enterContext(patch("kfps_ui.fh6_build_preflight.psutil.Process"))
        proc.return_value.exe.return_value = str(exe)
        self.enterContext(patch.object(identity, "_registered_package", return_value=None))
        source = self.root / "input.json"
        source.write_text("{}")
        self.service.jsons.selectedPath = str(source)
        for version, record in (("", PACKAGE), ("1.2.3.4", BUILD)):
            manifest.write_text(f'<Game><Identity Name="Microsoft.ForteBaseGame" Version="{version}"/></Game>')
            with self.assertRaises(ValueError):
                running_build(TARGET)
            trial = json.loads(trial_reply(record)[2])["trial"]
            self.get.return_value = (200, "", json.dumps({"protocol": 1, "state": "trial", "trial": trial}).encode())
            if version:
                self.service.exportJson(25)
            else:
                self.service.importJson(str(source), 25, False)
            self.finish_check()
            self.launch.assert_called_once()
            self.assertIn("latest Xbox PC calibration", self.service.liveLog)
            self.assertTrue(self.get.call_args.args[0].endswith("/builds/latest?storefront=xbox"))
            pin = self.service._process.processEnvironment().value(PROFILE_PIN_ENV)
            with patch.dict(os.environ, {PROFILE_PIN_ENV: pin}):
                profiles, _ = load_runtime_profiles(self.root, {})
                self.assertEqual(profiles[0]["_registry_source"], "transfer_candidate")
                self.assertEqual(normalize_profile(profiles[0]), trial["profile"])
            self.service._finished(0, QProcess.NormalExit)
            self.launch.reset_mock()
        self.assertFalse(self.client.path.parent.exists())
        self.post.assert_not_called()

    def test_unrelated_or_conflicting_xbox_installation_is_not_a_version_miss(self):
        exe = self.root / "XboxGames/Forza Horizon 6/Content" / TARGET.process_name
        exe.parent.mkdir(parents=True)
        self.metadata.side_effect = running_build
        with patch("kfps_ui.fh6_build_preflight.psutil.Process") as proc, patch.object(
                identity, "_registered_package", return_value=self.root):
            proc.return_value.exe.return_value = str(exe)
            for name, version in (("OtherGame", ""), ("Microsoft.ForteBaseGame", "1.2.3.4")):
                (exe.parent / "MicrosoftGame.config").write_text(
                    f'<Game><Identity Name="{name}" Version="{version}"/></Game>')
                self.service.exportJson(25)
                self.finish_check()
                self.assertEqual(self.service.status, "FH6 source unavailable")
        self.get.assert_not_called()
        self.launch.assert_not_called()

    def test_transient_version_failure_is_not_a_change_of_game(self):
        self._steam_trial()
        self.version.side_effect = [OSError("busy"), BUILD.game_build]
        with patch.object(identity, "_stream_sha256", side_effect=AssertionError):
            self.service.exportJson(25)
            self.finish_check()
        self.get.assert_called_once()
        self.launch.assert_called_once()
        self.assertIn("latest Steam calibration", self.service.liveLog)
        self.post.assert_not_called()

    def test_cancel_during_latest_lookup_discards_late_response(self):
        from threading import Event
        entered, resume = Event(), Event()
        self._steam_trial()

        def delayed(*args):
            entered.set()
            resume.wait(2)
            return self.latest

        self.get.side_effect = delayed
        self.service.exportJson(25)
        future = self.service._check
        try:
            self.assertTrue(entered.wait(2))
            self.service.cancelPreflight()
        finally:
            resume.set()
        future.exception(timeout=3)
        self.service._tick_gate()
        self.assertFalse(self.client.pin)
        self.assertFalse(self.client.path.parent.exists())
        self.launch.assert_not_called()
        self.post.assert_not_called()

    def test_changed_image_during_latest_trial_cannot_launch(self):
        self._steam_trial()

        def changed(*args):
            self.exe.write_bytes(image_header() + b"changed")
            return self.latest

        self.get.side_effect = changed
        self.service.exportJson(25)
        self.finish_check()
        self.assertEqual(self.service.status, "Request changed")
        self.assertFalse(self.client.pin)
        self.launch.assert_not_called()
        self.post.assert_not_called()

    def test_previous_steam_revision_still_works_with_new_executable_and_size(self):
        target = replace(BUILD, storefront="steam", module_size=BUILD.module_size + 4096)
        self._trial_fixture(target)
        self._assert_compatible(target)
        self.session.assert_called_once_with(TARGET.pid, writable=False)

    def test_previous_revision_only_continues_the_unchanged_import(self):
        read = self._trial_fixture(PACKAGE)
        src = self.root / "synthetic.json"
        src.write_text("{}")
        self.service.jsons.selectedPath = str(src)

        def replaced(*args):
            src.write_text('{"replaced":true}')
            return b"TEST"

        read.side_effect = replaced
        self.service.importJson(str(src), 29, True)
        self.finish_check()
        self.assertEqual(self.service.status, "Request changed")
        self.launch.assert_not_called()
        self.assertFalse(self.client.rejected)
        read.side_effect = None
        self.service.importJson(str(src), 29, True)
        self.finish_check()
        self.launch.assert_called_once()
        self.assertEqual(self.launch.call_args.args[1][2:],
                         ["import", "--game", "fh6", "--pid", "1234", "--layer-count", "29",
                          "--json", str(src), "--clear-unused"])
        self.post.assert_not_called()

    def test_xbox_trial_recovers_after_one_bad_observation(self):
        read = self._trial_fixture(PACKAGE)
        read.side_effect = [b"FAIL", b"TEST"]
        self._assert_compatible(PACKAGE)
        self.assertEqual(read.call_count, 2)

    def test_trial_incomplete_or_denied_never_marks_stale(self):
        read = self._trial_fixture(PACKAGE)
        for outcomes in ([PermissionError("private")], [b"T"], [b"\0" * 4], [b"FAIL", OSError("private")]):
            with self.subTest(outcomes=outcomes):
                read.side_effect = outcomes
                self.service.exportJson(715)
                self.finish_check()
                self.assertEqual(self.service.preflightState, "retry")
                self.assertIn("Nothing was marked", self.service.preflightDetail)
                self.assertNotIn("private", self.service.preflightDetail)
                self.assertFalse(self.client.rejected)
                self.service.cancelPreflight()
        self.assertFalse((self.client.path.parent / "trials").exists())
        self.launch.assert_not_called()
        self.post.assert_not_called()

    def test_steam_access_denied_at_session_open_is_not_a_stale_calibration(self):
        target = replace(BUILD, storefront="steam", module_size=BUILD.module_size + 4096)
        read = self._trial_fixture(target)
        self.session.return_value.__enter__.side_effect = PermissionError(13, "private")
        self.service.exportJson(715)
        self.finish_check()
        self.assertEqual(self.service.preflightState, "retry")
        self.assertIn("Windows denied access", self.service.preflightDetail)
        self.assertIn("Game saves", self.service.preflightDetail)
        self.assertNotIn("private", self.service.preflightDetail)
        diagnostic = self.service.log.calibration_event.call_args.kwargs["diagnostic"]
        self.assertEqual((diagnostic.endpoint, diagnostic.reason), ("trial", "access_denied"))
        self.assertFalse((self.client.path.parent / "trials").exists())
        read.assert_not_called()
        self.launch.assert_not_called()
        self.post.assert_not_called()

    def test_trial_missing_fields_are_not_proof_of_staleness(self):
        self._trial_fixture(PACKAGE)
        with patch("fh6_probe.read_u32", return_value=None):
            self.service.exportJson(715)
            self.finish_check()
        self.assertEqual(self.service.preflightState, "retry")
        self.assertFalse(self.client.rejected)
        self.launch.assert_not_called()
        self.post.assert_not_called()

    def test_mismatch_marker_is_local_until_consent_then_bound_to_acquire(self):
        target = replace(BUILD, module_size=BUILD.module_size + 4096)
        read = self._trial_fixture(target)
        read.return_value = b"FAIL"
        self.service.exportJson(12)
        self.finish_check()
        self.assertEqual(self.service.preflightState, "missing")
        self.assertIn("no longer matches", self.service.preflightDetail)
        self.assertEqual(read.call_count, 2)
        marker, = (self.client.path.parent / "trials").glob("*.json")
        digest = json.loads(self.get.return_value[2])["trial"]["profile_sha256"]
        self.assertEqual(json.loads(marker.read_text())["stale_profile_sha256"], digest)
        self.post.assert_not_called()
        self.service.declineCalibration()
        self.post.assert_not_called()
        self._guide_fixture()
        self.module.return_value["size"] = target.module_size
        identity.FileIdentityReader.read.return_value = target
        self.post.side_effect = None
        self.post.return_value = {"protocol": 1, "build": asdict(target), "state": "waiting"}
        self.service.exportJson(12)
        self.finish_check()
        self.service.calibrationHandoff()
        self.finish_check()
        self._pump("waiting")
        self.assertEqual(self.post.call_args.kwargs["body"]["stale_profile_sha256"], digest)
        self.assertEqual(read.call_count, 6)
        self.launch.assert_not_called()

    def test_trial_cancelled_during_first_check_is_not_reported(self):
        from threading import Event
        entered, resume = Event(), Event()
        read = self._trial_fixture(PACKAGE)

        def delayed(*args):
            entered.set()
            resume.wait(2)
            return b"FAIL"

        read.side_effect = delayed
        self.service.exportJson(715)
        future = self.service._check
        try:
            self.assertTrue(entered.wait(2))
            self.service.cancelPreflight()
        finally:
            resume.set()
        future.exception(timeout=3)
        self.service._tick_gate()
        self.assertEqual(read.call_count, 1)
        self.assertFalse((self.client.path.parent / "trials").exists())
        self.assertFalse(self.client.rejected)
        self.post.assert_not_called()
        self.launch.assert_not_called()

    def test_trial_concurrent_lease_preempts_local_failure(self):
        read = self._trial_fixture(PACKAGE)
        read.return_value = b"FAIL"
        self.service.exportJson(715)
        self.finish_check()
        self.assertEqual(self.service.preflightState, "missing")
        self.get.return_value = status("in_progress", build=asdict(PACKAGE), expires_at=2000000000)
        self.service.calibrationHandoff()
        self.finish_check()
        self.assertEqual(self.service.preflightState, "waiting")
        self.assertFalse(self.client.rejected)
        self.assertEqual(read.call_count, 2)
        self.post.assert_not_called()
        self.launch.assert_not_called()

    def test_trial_recovers_during_prompt_without_uploading_or_replacing_value(self):
        read = self._trial_fixture(PACKAGE)
        read.side_effect = [b"FAIL", b"FAIL", b"TEST", b"TEST"]
        self.service.exportJson(715)
        self.finish_check()
        marker, = (self.client.path.parent / "trials").glob("*.json")
        with patch.object(Path, "unlink", side_effect=PermissionError()):
            self.service.calibrationHandoff()
            self.finish_check()
        self.assertEqual(self.service.preflightState, "resume_choice")
        self.assertIn("now matches", self.service.preflightDetail)
        self.assertIsNone(self.client.rejected)
        self.launch.assert_not_called()
        self.assertTrue(marker.exists())
        self.service.retryPreflight()
        self.finish_check()
        self.assertFalse(marker.exists())
        self.launch.assert_called_once()
        self.assertEqual(self.launch.call_args.args[1][-1], "715")
        self.post.assert_not_called()

    def test_trial_abandoned_when_game_changes_between_reads(self):
        read = self._trial_fixture(PACKAGE)
        read.return_value = b"FAIL"
        self.metadata.side_effect = [PACKAGE, PACKAGE, BUILD]
        self.service.exportJson(23)
        self.finish_check()
        self.assertEqual(self.service.status, "Request changed")
        self.assertFalse(self.client.rejected)
        self.post.assert_not_called()
        self.launch.assert_not_called()

    def _guide_fixture(self):
        from tools.fh6_rtti_calibrator import kfps_fh6_six_step_locator_calibrator as helper

        self.real_scan = helper.scan_rtti_evidence
        self.scan = self.enterContext(patch.object(helper, "scan_rtti_evidence",
            side_effect=lambda pid, module, count, *, guide: ([{"key": "fixture", "layer_count": count,
                "source": "live_group_candidate", "candidate": {"group": 1, "table": 2, "vtable": 0x140000020},
                "rtti": {"descriptor_offset": 64, "vtables": [0x140000000 + 32], "type_name": "TEST"}}], [], 1)))
        module = {"name": "fixture.exe", "path": "fixture.exe", "size": BUILD.module_size, "base": 0x140000000}
        self.enterContext(patch.object(helper, "save_result", side_effect=AssertionError))
        self.module = self.enterContext(patch.object(helper, "find_main_module", return_value=module))
        self.enterContext(patch.object(helper, "find_forza_pid", side_effect=AssertionError))
        self.enterContext(patch.object(identity.FileIdentityReader, "read", return_value=BUILD))
        self.enterContext(patch.object(helper, "relay_publish_readiness", side_effect=AssertionError))
        self.enterContext(patch.object(helper, "publish_profile_to_relay", side_effect=AssertionError))

    def _start_guide(self, acquire="leased", submit="shared", *, setup_error=None):
        self._guide_fixture()
        self.module.side_effect = setup_error
        self.get.side_effect = [status("unknown"), status("unknown")]

        def respond(url, route, *, body, timeout):
            action = route.split("/")[-1]
            self.assertIn("/builds/community/", route)
            self.assertEqual(set(body) - {"profile"}, {"protocol", "build", "token"})
            self.assertEqual(body["build"], asdict(BUILD))
            return {"build": asdict(BUILD), "protocol": 1, "state": {
                "acquire": acquire, "renew": "leased", "submit": submit, "release": "released"}[action]}
        self.post.side_effect = respond
        self.service.exportJson(25)
        self.finish_check()
        self.post.assert_not_called()
        self.service.calibrationHandoff()
        self.finish_check()

    def _pump(self, gate):
        end = time.monotonic() + 4
        while self.service.preflightState != gate and time.monotonic() < end:
            self.service._tick_gate()
            if not self.service.running or self.service.preflightState == "calibration_failed":
                break
            time.sleep(.005)
        self.assertEqual(self.service.preflightState, gate, self.service.liveLog)

    def _denied(self, elevated=False):
        self.elevate = self.enterContext(patch.object(fh6_admin, "launch_calibrator", return_value="cancelled"))
        self.enterContext(patch.object(fh6_admin, "is_admin", return_value=elevated))
        self._start_guide(setup_error=PermissionError("private setup error"))
        self._pump("calibration_failed" if elevated else "admin_required")
        self.post.assert_not_called()
        self.elevate.assert_not_called()
        self.launch.assert_not_called()
        self.scan.assert_not_called()
        self.assertNotIn("private", self.service.liveLog)

    def test_denial_never_reserves_or_asks_windows_without_a_click(self):
        self._denied()
        self.assertIn("administrator", self.service.preflightDetail)
        self.assertIn("UAC", self.service.preflightDetail)
        self.service.closeCalibration()
        self.service.requestAdminCalibration()
        self.elevate.assert_not_called()
        self.assertFalse(self.service.running)

    def test_admin_denial_and_unrelated_setup_errors_do_not_loop(self):
        self._denied(elevated=True)
        self.assertIn("Game saves", self.service.preflightDetail)
        self.service.requestAdminCalibration()
        self.elevate.assert_not_called()

    def test_unavailable_game_not_misreported_as_permission_or_template_issue(self):
        self._start_guide(setup_error=RuntimeError("private setup error"))
        self._pump("calibration_failed")
        self.assertIn("identify", self.service.preflightDetail)
        self.assertNotIn("template", self.service.preflightDetail)
        self.post.assert_not_called()

    def test_uac_cancel_is_terminal_and_double_click_is_ignored(self):
        self._denied()
        self.service.requestAdminCalibration()
        self.service.requestAdminCalibration()
        self.finish_check()
        self.elevate.assert_called_once()
        self.post.assert_not_called()
        self.assertIn("cancelled", self.service.liveLog)
        self.assertFalse(self.service.running)
        self.launch.assert_not_called()

    def test_elevated_result_must_match_current_build_and_require_resume(self):
        self._denied()
        self.elevate.return_value = "published"
        profile = normalize_profile({**PROFILE, "evidence": {
            "workflow": "six_step_template_calibration", "confidence": "high", "scan_count": 6,
            "distinct_counts": [3000, 2997, 2994, 2991, 2988, 2985]}})
        self.get.side_effect = [community(profile), community(profile)]
        self.service.requestAdminCalibration()
        self.finish_check()
        self.assertEqual(self.service.preflightState, "admin_recheck")
        self.finish_check()
        self.assertEqual(self.service.preflightState, "resume_choice")
        self.launch.assert_not_called()
        self.service.retryPreflight()
        self.finish_check()
        self.launch.assert_called_once()

    def test_changed_game_invalidates_elevated_return(self):
        self._denied()
        self.elevate.return_value = "published"
        self.service.requestAdminCalibration()
        self.birth.return_value += 1
        self.finish_check()
        self.assertFalse(self.service.running)
        self.assertIn("changed", self.service.liveLog)
        self.launch.assert_not_called()

    def test_admin_host_has_no_transfer_or_local_output_path(self):
        self._guide_fixture()
        from kfps_ui.transfer_service import _Pending
        service = TransferService(None, Mock(), None, calibration_only=True)
        self.addCleanup(service.close)
        with patch.object(service._process, "start") as start:
            service.exportJson(25)
            service.importJson("synthetic.json", 25, True)
            service._start(["export"], "unexpected")
            start.assert_not_called()
        self.post.side_effect = None
        self.post.return_value = {"build": asdict(BUILD), "protocol": 1, "state": "leased"}
        service.startStandaloneCalibration(_Pending(TARGET, 12.34, (), "", "", None), BUILD)
        self.assertIsNone(service._guide.results_root)
        future = service._check
        service.closeCalibration()
        self.assertEqual(future.result(timeout=3), "cancelled")
        self.scan.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Windows consent flow")
    def test_real_windows_event_and_fixed_launch_parameters_with_shell_intercepted(self):
        import pywintypes
        from threading import Event
        from win32com.shell import shell
        from kfps_ui.transfer_service import _Pending
        pending = _Pending(TARGET, 12.34, (), "", "", None)
        names = []

        def decline(**kw):
            self.assertEqual(kw["lpVerb"], "runas")
            self.assertEqual(Path(kw["lpFile"]), UI.parent / "python/pythonw.exe")
            self.assertIn("fh6_admin.py", kw["lpParameters"])
            self.assertNotIn("synthetic.json", kw["lpParameters"])
            nonce = kw["lpParameters"].split()[-2]
            names.append(fh6_admin._EVENT + nonce)
            self.assertTrue(fh6_admin._owner_active(names[-1]))
            raise pywintypes.error(1223, "ShellExecuteEx", "cancelled")

        sys.path.insert(0, str(UI.parent / "KFPS.Editor/src"))
        self.addCleanup(sys.path.remove, str(UI.parent / "KFPS.Editor/src"))
        # A source checkout does not ship the bundled interpreter. Substitute
        # only that file; the real helper still goes through safe_file.
        from kfps_editor.baseline import safe_file

        def runtime_file(root, name):
            if name == "python/pythonw.exe" and not (root / name).is_file():
                return root / name
            return safe_file(root, name)

        with patch("kfps_editor.baseline.safe_file", side_effect=runtime_file), patch.object(
                shell, "ShellExecuteEx", side_effect=decline), patch.object(fh6_admin, "is_admin", return_value=False):
            self.assertEqual(fh6_admin.launch_calibrator(pending, BUILD, Event()), "cancelled")
        self.assertFalse(fh6_admin._owner_active(names[0]))

    def _use_test_template(self):
        # Exercise the actual scan dispatch and group checks over one synthetic
        # template. No game, Windows process access, or relay is involved.
        from tools.fh6_rtti_calibrator import kfps_fh6_six_step_locator_calibrator as helper

        self.scan.side_effect = self.real_scan
        group, table = 0x10000, 0x11000
        module = self.module.return_value
        template = SimpleNamespace(count=3000, table=table, vtable=module["base"] + 32, name="TEST",
                                   readable=True, score=1)
        region = dict(base=group, end=group + 65536, size=65536)

        def query(handle, address, info, size):
            if not template.readable or not group <= address < region["end"]:
                return 0
            info._obj.BaseAddress = group
            info._obj.RegionSize = region["size"]
            info._obj.State = helper.MEM_COMMIT
            info._obj.Type = helper.MEM_PRIVATE
            info._obj.Protect = 4
            return size

        def read(handle, address, size):
            data = bytearray(region["size"])
            struct.pack_into("<Q", data, 0, template.vtable)
            struct.pack_into("<H", data, helper.GROUP_COUNT_OFF, template.count)
            struct.pack_into("<QQQ", data, helper.GROUP_TABLE_OFF, template.table,
                             template.table + template.count * 8, template.table + 3000 * 8)
            offset = address - group
            return bytes(data[offset:offset + size])

        def fake(name, **kwargs):
            return self.enterContext(patch.object(helper, name, **kwargs))

        fake("k32", new=SimpleNamespace(VirtualQueryEx=query))
        self.opened = fake("open_process", return_value=object())
        self.closed = fake("close_handle")
        self.regions = fake("iter_regions", return_value=[region])
        self.patterns = fake("fast_descriptor_search", return_value=(None, []))
        self.discovery = fake("scan_layout_candidates", wraps=helper.scan_layout_candidates)
        fake("read_memory", side_effect=read)
        fake("score_table", side_effect=lambda *a: (template.score, []))
        fake("derive_rtti_from_group", side_effect=lambda *a: {
            "descriptor_offset": 64, "vtables": [template.vtable], "type_name": template.name})
        return template

    def _package_guide(self):
        self._guide_fixture()
        self.metadata.return_value = PACKAGE
        self.registered = self.enterContext(patch("kfps_ui.fh6_calibration.xbox_package_for", return_value=PACKAGE))
        self.get.side_effect = [(200, "", json.dumps(
            {"protocol": 1, "state": "unknown", "build": asdict(PACKAGE)}).encode())] * 2

        def respond(url, route, *, body, timeout):
            self.assertEqual(body["build"], asdict(PACKAGE))
            self.assertNotIn("exe_sha256", body["build"])
            return {"build": asdict(PACKAGE), "protocol": 1, "state": {
                "acquire": "leased", "renew": "leased", "submit": "shared", "release": "released"
            }[route.split("/")[-1]]}

        self.post.side_effect = respond
        self.service.exportJson(25)
        self.finish_check()
        self.assertIn("Xbox PC", self.service.preflightDetail)
        self.post.assert_not_called()
        self.service.calibrationHandoff()
        self.finish_check()
        self._pump("step")

    def test_registered_xbox_wizard_share_resume_and_private_diagnostics(self):
        import gzip
        from kfps_ui.log_service import LogService
        from kfps_ui.support_log_bundle import collect_retained_log_bundle

        log = LogService()
        self.addCleanup(log.close)
        self.service.log = log
        self._package_guide()
        template = self._use_test_template()
        for count in (3000, 2997, 2994, 2991, 2988, 2985):
            self._pump("step")
            template.count = count
            self.service.confirmCalibrationStep()
        self._pump("resume_choice")
        self.launch.assert_not_called()
        sent = self.post.call_args.kwargs["body"]
        p = sent["profile"]
        self.assertEqual(p["game_build"], PACKAGE.game_build)
        self.assertEqual(p["module_size"], BUILD.module_size)
        self.assertEqual(self.discovery.call_count, 1)
        result = json.loads(community(p)[2])
        result["build"] = asdict(PACKAGE)
        self.get.side_effect = [(200, "", json.dumps(result).encode())]
        self.service.retryPreflight()
        self.finish_check()
        self.launch.assert_called_once()
        self.service._finished(0, QProcess.NormalExit)
        self.assertTrue(self.client.has_exact_cache(PACKAGE))
        self.assertFalse(self.client.has_exact_cache(BUILD))
        self.assertFalse(self.client.has_exact_cache(replace(BUILD, storefront="steam")))
        log.calibration_event("check", "secret path", step=3, attempt="abcdef01", store="xbox",
                              version="1.2.3.4", elapsed_ms=123)
        text, _ = log.diagnostic_snapshot()
        _, blob = collect_retained_log_bundle(self.root, session_logs={"app": text})
        archive = gzip.decompress(blob).decode()
        for part in ("store=xbox version=1.2.3.4", "stage=check result=started step=6",
                     "stage=wizard result=shared", "stage=transfer result=complete", "elapsed_ms="):
            self.assertIn(part, archive)
        for private in (sent["token"], "fixture.exe", "secret path", "descriptor_offset", "package_full_name"):
            self.assertNotIn(private, archive)

    def test_package_change_during_wizard_cancels_and_releases(self):
        self._package_guide()
        self.registered.return_value = replace(PACKAGE, game_build="1.2.3.5",
            package_full_name=PACKAGE.package_full_name.replace("1.2.3.4", "1.2.3.5"))
        self.service.confirmCalibrationStep()
        self._pump("")
        self.assertEqual(self.service.status, "Calibration stopped")
        self.scan.assert_not_called()
        self.launch.assert_not_called()
        self.assertTrue(self.post.call_args.args[1].endswith("/release"))

    def test_elevated_failure_logs_only_known_stage_and_step(self):
        from kfps_ui.log_service import LogService
        self.service.log = LogService()
        self.addCleanup(self.service.log.close)
        self._denied()
        code = fh6_admin._failure_code("upload_failed", 6)
        self.elevate.return_value = fh6_admin._outcome(code)
        self.service.requestAdminCalibration()
        self.finish_check()
        text, _ = self.service.log.diagnostic_snapshot()
        self.assertIn("stage=helper result=upload_failed step=6", text)
        self.assertNotIn("private setup error", text)
        self.assertIn("upload", self.service.preflightDetail)
        self.assertEqual(fh6_admin._outcome(9999), "launch_failed")
        self.assertEqual(fh6_admin._failure_code("fake", 3), 22)
        self.launch.assert_not_called()

    def test_one_discovery_then_five_fresh_checks_of_the_same_template(self):
        self._start_guide()
        template = self._use_test_template()
        for count in (3000, 2997, 2994, 2991, 2988, 2985):
            self._pump("step")
            template.count = count
            self.service.confirmCalibrationStep()
        self._pump("resume_choice")
        self.assertEqual(self.discovery.call_count, 1)
        self.assertEqual(self.regions.call_count, 2)
        self.patterns.assert_not_called()
        self.assertEqual(self.opened.call_count, 6)
        self.assertEqual(self.closed.call_count, 6)
        self.assertEqual(self.post.call_args.kwargs["body"]["profile"]["evidence"]["scan_count"], 6)
        self.launch.assert_not_called()

    def test_bad_cached_check_never_searches_elsewhere_or_replaces_the_anchor(self):
        self._start_guide()
        template = self._use_test_template()
        self._pump("step")
        self.service.confirmCalibrationStep()
        self._pump("step")
        guide = self.service._guide
        anchor = guide.anchor
        self.assertIsNotNone(anchor)
        template.count = 2997
        for field, value in (("count", 3000), ("count", 2994), ("table", template.table + 8),
                             ("vtable", template.vtable + 8), ("readable", False),
                             ("score", 0), ("name", "OTHER")):
            with self.subTest(field=field, value=value):
                original = getattr(template, field)
                setattr(template, field, value)
                self.service.confirmCalibrationStep()
                self._pump("step")
                self.assertEqual(self.service.calibrationStep, 2)
                self.assertTrue(self.service.calibrationRetry)
                self.assertIs(guide.anchor, anchor)
                self.assertEqual(self.discovery.call_count, 1)
                self.assertEqual(self.regions.call_count, 2)
                self.assertEqual(self.opened.call_count, self.closed.call_count)
                setattr(template, field, original)
        self.service.confirmCalibrationStep()
        self._pump("step")
        self.assertEqual(self.service.calibrationStep, 3)
        self.assertEqual(self.discovery.call_count, 1)
        future = self.service._check
        self.service.closeCalibration()
        self.assertEqual(future.result(timeout=3), "cancelled")
        self.assertIsNone(guide.anchor)
        self.assertNotIn("submit", [c.args[1].split("/")[-1] for c in self.post.call_args_list])

    def test_cancel_during_discovery_stops_before_reading_the_next_region(self):
        from threading import Event
        from tools.fh6_rtti_calibrator import kfps_fh6_six_step_locator_calibrator as helper

        self._start_guide()
        self._use_test_template()
        self._pump("step")
        self.regions.return_value *= 3
        started, resume = Event(), Event()

        def pause(*args):
            started.set()
            resume.wait(3)
            return b""

        helper.read_memory.side_effect = pause
        future = self.service._check
        self.service.confirmCalibrationStep()
        try:
            self.assertTrue(started.wait(3))
            self.service.closeCalibration()
        finally:
            resume.set()
        self.assertEqual(future.result(timeout=3), "cancelled")
        helper.read_memory.assert_called_once()
        self.closed.assert_called_once()
        self.assertEqual(self.post.call_args.args[1].split("/")[-1], "release")
        self.launch.assert_not_called()

    def test_restart_discards_anchor_and_rechecks_the_new_template_from_step_one(self):
        self._start_guide()
        template = self._use_test_template()
        self._pump("step")
        previous = self.service._guide
        self.service.confirmCalibrationStep()
        self._pump("step")
        self.assertEqual(self.service.calibrationStep, 2)
        self.get.side_effect = [status("unknown")]
        self.service.restartCalibration()
        self.finish_check()
        self._pump("step")
        self.assertIsNone(previous.anchor)
        self.assertIsNone(self.service._guide.anchor)
        self.assertEqual(self.service.calibrationStep, 1)
        template.table += 32
        self.service.confirmCalibrationStep()
        self._pump("step")
        self.assertEqual(self.discovery.call_count, 2)
        self.assertEqual(self.service._guide.anchor.table, template.table)
        self.assertEqual(self.service.calibrationStep, 2)
        future = self.service._check
        self.service.closeCalibration()
        self.assertEqual(future.result(timeout=3), "cancelled")

    def test_open_guide_manual_steps_and_resume_after_returning_to_the_group(self):
        self._start_guide()
        for step in range(1, 7):
            self._pump("step")
            self.assertEqual(f"Step {step} of 6", self.service.status)
            self.assertEqual(self.scan.call_count, step - 1)
            self.service.confirmCalibrationStep()
            self.service.confirmCalibrationStep()
        self._pump("resume_choice")
        self.launch.assert_not_called()
        self.assertEqual(self.scan.call_count, 6)
        self.assertEqual(len({c.kwargs["body"]["token"] for c in self.post.call_args_list}), 1)
        self.assertEqual(self.post.call_args.args[1].split("/")[-1], "submit")
        profile = self.post.call_args.kwargs["body"]["profile"]
        self.assertNotIn("fixture.exe", str(profile))
        self.assertEqual(profile["game_build"], BUILD.game_build)
        self.assertEqual(profile["evidence"]["scan_count"], 6)
        self.get.side_effect = [community(profile)]
        self.service.retryPreflight()
        self.finish_check()
        self.launch.assert_called_once()
        self.assertFalse(self.client.has_exact_cache(BUILD))
        self.service._finished(0, QProcess.NormalExit)
        self.get.side_effect = TemporaryOutage
        self.assertEqual(self.client.check(BUILD), "last_known")

    def test_public_reservation_lost_after_consent_enters_wait_without_any_steps(self):
        self._start_guide(acquire="waiting")
        self._pump("waiting")
        self.assertEqual(self.service.status, "Calibration in progress")
        self.scan.assert_not_called()
        self.assertEqual(self.post.call_count, 1)
        self.launch.assert_not_called()

    def test_cancel_during_step_releases_reservation_and_never_uploads(self):
        self._start_guide()
        self._pump("step")
        future = self.service._check
        self.service.cancelPreflight()
        self.assertEqual(future.result(timeout=3), "cancelled")
        self.assertEqual([c.args[1].split("/")[-1] for c in self.post.call_args_list], ["acquire", "release"])
        self.assertFalse(self.service.running)
        self.scan.assert_not_called()
        self.launch.assert_not_called()

    def test_game_change_between_steps_stops_without_an_upload(self):
        self._start_guide()
        self._pump("step")
        future = self.service._check
        self.birth.return_value = 15
        self.service.confirmCalibrationStep()
        future.result(timeout=3)
        self._pump("")
        self.assertEqual(self.service.status, "Request changed")
        self.assertIn("game or input changed", self.service.liveLog)
        self.scan.assert_not_called()
        self.assertTrue(self.post.call_args.args[1].endswith("/release"))

    def test_public_decline_mid_step_does_not_resume_a_different_selection(self):
        self._guide_fixture()
        src = self.root / "source.json"
        src.write_text("{}")
        self.get.side_effect = [status("unknown"), status("unknown")]
        self.post.side_effect = None
        self.post.return_value = {"build": asdict(BUILD), "protocol": 1, "state": "leased"}
        self.service.jsons.selectedPath = str(src)
        self.service.importJson(str(src), 15, False)
        self.finish_check()
        self.service.calibrationHandoff()
        self.finish_check()
        self._pump("step")
        future = self.service._check
        self.service.jsons.selectedPath = ""
        self.service.confirmCalibrationStep()
        future.result(timeout=3)
        self.assertFalse(self.service.calibrationOpen)
        self.assertFalse(self.service.running)
        self.scan.assert_not_called()
        self.launch.assert_not_called()

    def test_bad_step_preserves_accepted_work_and_rejects_different_group(self):
        self._start_guide(submit="duplicate")
        self._pump("step")
        self.service.confirmCalibrationStep()
        self._pump("step")
        self.assertEqual(self.service.calibrationStep, 2)
        original = self.scan.side_effect
        for wrong in ([], [{"source": "fast_descriptor_pattern", "key": "fixture", "layer_count": 2997}],
                      [{"source": "live_group_candidate", "layer_count": 2997, "key": "fixture",
                        "candidate": {"group": 1, "table": 3, "vtable": 0x140000020}}]):
            self.scan.side_effect = [(wrong, [], 0)]
            self.service.confirmCalibrationStep()
            self._pump("step")
            self.assertEqual(self.service.calibrationStep, 2)
            self.assertTrue(self.service.calibrationRetry)
            self.assertEqual(self.service.status, "This step was not accepted")
        self.scan.side_effect = original
        for _ in range(5):
            self._pump("step")
            self.service.confirmCalibrationStep()
        self._pump("resume_choice")
        self.assertIn("already shared", self.service.preflightDetail)
        self.service.closeCalibration()
        self.assertFalse(self.service.calibrationOpen)
        self.assertEqual(self.service.preflightState, "resume_choice")
        self.launch.assert_not_called()

    def test_upload_timeout_retries_the_same_bytes_preserves_result_and_releases(self):
        from tools.fh6_rtti_calibrator.rtti_relay_client import RelayError
        from fh6_rtti_registry import load_registry_file
        self._start_guide()
        self._pump("step")
        respond = self.post.side_effect

        def timeout(url, route, **kw):
            if route.endswith("/submit"):
                raise RelayError("private") from TimeoutError("private")
            return respond(url, route, **kw)

        self.post.side_effect = timeout
        for _ in range(6):
            self._pump("step")
            self.service.confirmCalibrationStep()
        self._pump("calibration_failed")
        self.assertIn("Could not confirm the upload", self.service.preflightDetail)
        self.assertNotIn("private", self.service.liveLog)
        sends = [c.kwargs["body"] for c in self.post.call_args_list if c.args[1].endswith("/submit")]
        self.assertEqual(len(sends), 2)
        self.assertEqual(sends[0], sends[1])
        self.assertEqual(load_registry_file(self.service._results / "RTTI.dat")["profiles"], [sends[0]["profile"]])
        self.assertTrue(self.post.call_args.args[1].endswith("/release"))
        self.service.closeCalibration()
        self.assertFalse(self.service.running)
        self.launch.assert_not_called()

    def test_anonymous_bad_evidence_and_unconfirmed_cache_cannot_resume(self):
        self.get.side_effect = [community(PROFILE)]
        self.service.exportJson(12)
        self.finish_check()
        self.assertEqual(self.service.preflightState, "retry")
        self.launch.assert_not_called()
        self.assertFalse(self.client.has_exact_cache(BUILD))

    def test_handoff_loses_race_to_holder_or_publication_without_launch(self):
        for response, outcome in ((status("in_progress", expires_at=2000000000), "waiting"),
                                  (APPROVED, "resume_choice")):
            self.get.side_effect = [status("unknown"), response, (200, "", REGISTRY)]
            self.service.exportJson(18)
            self.finish_check()
            self.service.calibrationHandoff()
            self.finish_check()
            self.assertEqual(self.service.preflightState, outcome)
            self.assertNotIn("--shared-build", self.service.preflightDetail)
            self.post.assert_not_called()
            self.launch.assert_not_called()
            self.service.cancelPreflight()

    def test_cancel_during_handoff_ignores_late_miss(self):
        self.get.side_effect = [status("unknown")]
        self.service.exportJson(11)
        self.finish_check()
        late = Future()
        late.set_running_or_notify_cancel()
        with patch.object(self.service._checks, "submit", return_value=late):
            self.service.calibrationHandoff()
            self.service.cancelPreflight()
            late.set_result((BUILD, "unknown", ""))
            self.service._tick_gate()
        self.assertFalse(self.service.running)
        self.post.assert_not_called()
        self.launch.assert_not_called()

    def test_unreadable_game_file_is_not_a_registry_retry_or_a_store_identity(self):
        self.metadata.side_effect = running_build
        for location, label in (("XboxGames", "XboxGames installation"), ("steamapps", "Steam library installation")):
            with patch("kfps_ui.fh6_build_preflight.psutil.Process") as proc, patch(
                    "kfps_ui.fh6_build_preflight._reader.read", side_effect=PermissionError("private path")):
                proc.return_value.exe.return_value = str(self.root / location / TARGET.process_name)
                self.service.exportJson(20)
                self.finish_check()
            self.assertEqual(self.service.status, "FH6 source unavailable")
            self.assertIn(label, self.service.preflightDetail)
            self.assertIn("offline transfer", self.service.preflightDetail)
            self.assertNotIn(str(self.root), self.service.preflightDetail)
            self.assertFalse(self.service.running)
            self.assertIsNone(self.service._build)
            self.get.assert_not_called()
            self.post.assert_not_called()
            self.launch.assert_not_called()

    def test_transient_status_retry_recovers_and_launches_only_once(self):
        self.get.side_effect = [(503, "", b""), APPROVED, (200, "", REGISTRY)]
        self.service.exportJson(17)
        self.finish_check()
        self.assertEqual(self.get.call_count, 3)
        self.assertEqual(self.get.call_args_list[0], self.get.call_args_list[1])
        self.launch.assert_called_once()
        self.post.assert_not_called()
        events = self.service.log.calibration_event.call_args_list
        retry, = [e for e in events if e.args == ("lookup", "retry")]
        self.assertEqual(retry.kwargs["diagnostic"].http, 503)

    def test_change_during_retry_does_not_query_or_transfer_another_build(self):
        self.metadata.side_effect = [BUILD, replace(BUILD, storefront="steam")]
        self.get.side_effect = TemporaryOutage
        self.service.exportJson(17)
        self.finish_check()
        self.assertEqual(self.service.status, "Request changed")
        self.get.assert_called_once()
        self.launch.assert_not_called()
        self.post.assert_not_called()

    def test_cancel_stops_retry_before_network_or_transfer(self):
        from threading import Event
        started = Event()

        def outage(*args):
            started.set()
            raise TemporaryOutage()

        self.get.side_effect = outage
        self.service.exportJson(17)
        future = self.service._check
        self.assertTrue(started.wait(2))
        self.service.cancelPreflight()
        self.assertIsNotNone(future.exception(timeout=2))
        self.service._tick_gate()
        self.assertEqual(self.service.status, "Cancelled")
        self.get.assert_called_once()
        self.launch.assert_not_called()
        self.post.assert_not_called()

    def test_failures_have_safe_reasons_in_ui_and_actual_private_log_bundle(self):
        import gzip
        from kfps_ui.log_service import LogService
        from kfps_ui.support_log_bundle import collect_retained_log_bundle

        log = LogService()
        self.addCleanup(log.close)
        self.service.log = log
        for error, phrase, reason, calls in (
            (URLError(ssl.SSLError("secret-host")), "secure connection", "tls", 1),
            (HTTPError("secret-host", 429, "secret-host", {}, None), "Too many", "http http=429", 1),
            (HTTPError("secret-host", 403, "secret-host", {}, None), "denied", "http http=403", 1),
            (URLError(socket.gaierror("secret-host")), "could not find", "dns", 2),
            (URLError(TimeoutError("secret-host")), "timed out", "timeout", 2),
            (ConnectionRefusedError("secret-host"), "could not reach", "connection", 2),
            (HTTPError("secret-host", 503, "secret-host", {"Retry-After": "60"}, None),
             "HTTP 503", "http http=503", 1),
        ):
            with self.subTest(reason=reason), patch("kfps_ui.fh6_build_preflight.build_opener") as opener:
                self.client.get = _get
                opener.return_value.open.side_effect = error
                self.service.exportJson(28)
                self.finish_check()
                self.assertEqual(self.service.preflightState, "retry")
                self.assertIn(phrase, self.service.preflightDetail)
                self.assertNotIn("secret-host", self.service.preflightDetail)
                self.assertEqual(opener.return_value.open.call_count, calls)
                self.service.cancelPreflight()
        text, _ = log.diagnostic_snapshot()
        _, blob = collect_retained_log_bundle(self.root, session_logs={"app": text})
        archive = gzip.decompress(blob).decode()
        for reason in ("tls", "http http=429", "http http=403", "dns", "timeout", "connection", "http http=503"):
            self.assertIn("endpoint=status reason=" + reason, archive)
        self.assertIn("stage=lookup result=retry", archive)
        self.assertNotIn("secret-host", archive)
        self.assertNotIn(BUILD.exe_sha256, archive)
        self.launch.assert_not_called()
        self.post.assert_not_called()

    def test_registry_outage_rechecks_status_and_never_uses_a_stale_response(self):
        self.get.side_effect = [APPROVED, (502, "", b""), APPROVED, (504, "", b"")]
        self.service.exportJson(18)
        self.finish_check()
        self.assertEqual(self.get.call_count, 4)
        self.assertEqual(self.service.preflightState, "retry")
        self.assertIn("HTTP 504", self.service.preflightDetail)
        last = self.service.log.calibration_event.call_args.kwargs["diagnostic"]
        self.assertEqual((last.endpoint, last.http), ("registry", 504))
        self.assertFalse(self.client.pin)
        self.launch.assert_not_called()

    def test_cache_error_is_not_a_server_outage(self):
        self.get.side_effect = [APPROVED, (200, "", REGISTRY)]
        with patch("kfps_ui.fh6_build_preflight._write", side_effect=PermissionError("private-path")):
            self.service.exportJson(19)
            self.finish_check()
        self.assertIn("local approval files", self.service.preflightDetail)
        self.assertNotIn("private-path", self.service.preflightDetail)
        self.assertEqual(self.get.call_count, 2)
        self.launch.assert_not_called()

    def test_offline_exact_cache_reconnect_revalidates_and_resumes_original_import(self):
        self.get.side_effect = [APPROVED, (200, "", REGISTRY), TemporaryOutage(), TemporaryOutage(),
                                (304, APPROVED[1], b"")]
        self.client.check(BUILD)
        self.clock.return_value += OFFLINE_MAX_AGE + 1
        src = self.root / "original.json"
        src.write_text("{}")
        self.service.jsons.selectedPath = str(src)
        self.service.importJson(str(src), 17, False)
        self.finish_check()
        self.assertEqual(self.service.preflightState, "retry")
        self.assertIn("exact accepted profile is cached", self.service.preflightDetail)
        self.launch.assert_not_called()
        self.service.retryPreflight()
        self.finish_check()
        self.launch.assert_called_once()
        self.assertEqual(self.launch.call_args.args[1][2:], [
            "import", "--game", "fh6", "--pid", "1234", "--layer-count", "17", "--json", str(src)])

    def test_recent_exact_cache_launches_pinned_operation_on_outage(self):
        self.get.side_effect = [APPROVED, (200, "", REGISTRY), TemporaryOutage()]
        self.client.check(BUILD)
        self.service._force_fh6_recovery_pending = True
        self.service.exportJson(24)
        self.finish_check()
        self.launch.assert_called_once()
        self.assertIn("cached approval", self.service.status)
        pin = json.loads(self.service._process.processEnvironment().value(PROFILE_PIN_ENV))
        self.assertFalse(self.service._process.processEnvironment().contains("KFPS_FORCE_LOCAL_RTTI_RECOVERY"))
        self.assertEqual((pin["build"], pin["profile"]), (asdict(BUILD), PROFILE))

    def test_expired_or_released_lease_returns_to_helper_choice_without_launch(self):
        self.get.side_effect = [status("in_progress", expires_at=2000000000), status("unknown")]
        self.service.exportJson(33)
        self.finish_check()
        self.service._tick_gate()
        self.finish_check()
        self.assertEqual(self.service.preflightState, "missing")
        self.assertFalse(self.service._gate_timer.isActive())
        self.launch.assert_not_called()

    def test_wait_does_not_resume_after_pid_reuse_build_change_or_input_change(self):
        src = self.root / "original.json"
        # Force the timestamp collision seen on Windows CI, independent of disk speed.
        self.enterContext(patch("kfps_ui.transfer_service.file_handle_stamp", return_value=(1, 2, 2, 4, 5)))
        for change in ("pid", "store", "hash", "contents", "selection", "removed"):
            with self.subTest(change=change):
                src.write_text("{}")
                self.service.jsons.selectedPath = str(src)
                self.metadata.return_value = BUILD
                self.birth.return_value = 10
                self.get.side_effect = [status("in_progress", expires_at=2000000000), APPROVED, (200, "", REGISTRY)]
                self.service.importJson(str(src), 23, True)
                self.finish_check()
                if change == "pid":
                    self.birth.return_value = 11
                elif change == "store":
                    self.metadata.return_value = replace(BUILD, storefront="steam")
                elif change == "hash":
                    self.metadata.return_value = replace(BUILD, exe_sha256="b"*64)
                elif change == "contents":
                    stamp = src.stat()
                    src.write_text("[]")
                    os.utime(src, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
                elif change == "selection":
                    other = self.root / "other.json"
                    other.write_text("{}")
                    self.service.jsons.selectedPath = str(other)
                else:
                    src.unlink()
                self.service._tick_gate()
                self.finish_check()
                self.assertEqual(self.service.status, "Request changed")
                self.launch.assert_not_called()

    def test_in_progress_or_declined_handoff_can_cancel_without_scan(self):
        for response in (status("in_progress", expires_at=2000000000), status("unknown")):
            self.get.side_effect = [response]
            self.service.exportJson(10)
            self.finish_check()
            self.assertIn(self.service.preflightState, ("waiting", "missing"))
            self.service.forceStop()
            self.service._tick_gate()
            self.assertFalse(self.service.running)
            self.assertFalse(self.service._gate_timer.isActive())
            self.launch.assert_not_called()

    def test_cancel_or_close_during_lookup_ignores_late_completion(self):
        for end in (self.service.cancelPreflight, self.service.close):
            late = Future()
            late.set_running_or_notify_cancel()
            with patch.object(self.service._checks, "submit", return_value=late):
                self.service.exportJson(42)
                end()
                late.set_result((BUILD, "approved"))
                self.service._tick_gate()
            self.launch.assert_not_called()

    def test_metadata_service_and_conflict_fail_closed(self):
        self.metadata.side_effect = OSError("private path")
        self.service.exportJson(10)
        self.finish_check()
        self.get.assert_not_called()
        self.assertNotIn("private path", self.service.liveLog)
        self.metadata.side_effect = None
        for response in (status("ambiguous"), OSError("private network error")):
            self.get.side_effect = [response]
            self.service.retryPreflight()
            self.finish_check()
            self.assertEqual(self.service.preflightState, "retry")
            self.launch.assert_not_called()
            self.assertNotIn("private network error", self.service.liveLog)
        self.service.cancelPreflight()
        self.assertFalse(self.service.running)


if __name__ == "__main__":
    unittest.main()
