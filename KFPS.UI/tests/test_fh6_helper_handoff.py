"""Lease protocol and manual consent tests; process, scan and transport are fakes."""
from __future__ import annotations

import ctypes
import os
import sys
import tempfile
import unittest
from contextlib import chdir
from dataclasses import asdict, replace
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools/fh6_rtti_calibrator"))
from rtti_relay_client import (BuildLease, DEFAULT_RELAY_URL, PlaintextTestProtector, RelayError,
                              RelayStateStore, SharedHandoffUnavailable, existing_enrolled_session,
                              publish_profile_to_relay)
from fh6_helper_location import enrollment_marker, standard_state_path
from fh6_build_identity import Build, SCHEMA
from fh6_rtti_registry import EXPECTED_CALIBRATION_COUNTS, normalize_profile

with patch.object(ctypes, "WinDLL", create=True):
    import kfps_fh6_six_step_locator_calibrator as helper

EXACT = Build("fh6", "1.2.3.4", 0x300000, "steam", "x64", SCHEMA, "1" * 64)
BUILD = asdict(EXACT)
ID = "00000000-0000-4000-8000-000000000001"
LEASED = {"protocol": 1, "state": "leased", "build": BUILD, "lease_id": ID, "expires_at": 2000000000}
RELEASED = {"protocol": 1, "state": "released", "build": BUILD}
SESSION = {"endpoint": "https://synthetic.invalid", "device_id": "test", "credential": "test"}
PROFILE = normalize_profile({**BUILD, "update_code": "TEST", "descriptor_offset": 64, "vtable_offsets": [32],
    "evidence": {"workflow": "six_step_template_calibration", "confidence": "high", "scan_count": 6,
                 "distinct_counts": list(EXPECTED_CALIBRATION_COUNTS)}})


class HelperTests(unittest.TestCase):
    def setUp(self):
        self.get = Mock()
        self.enroll = self.enterContext(patch("rtti_relay_client.existing_enrolled_session", return_value=SESSION))
        self.enterContext(patch("rtti_relay_client.ensure_enrolled", side_effect=AssertionError("must not enroll")))
        self.lease = BuildLease(EXACT, requester=self.get)
        self.read = self.enterContext(patch.object(self.lease.reader, "read", return_value=EXACT))
        self.enterContext(patch.object(helper, "BuildLease", return_value=self.lease))
        self.enterContext(patch.object(sys, "argv", ["calibrator", "--shared-build", EXACT.storefront,
            EXACT.game_build, str(EXACT.module_size), EXACT.arch, SCHEMA, EXACT.exe_sha256]))
        self.find = self.enterContext(patch.object(helper, "find_forza_pid", return_value=(17, "Test.exe")))
        module = {"path": "C:/synthetic/Test.exe", "size": 0x300000, "name": "Test.exe"}
        self.module = self.enterContext(patch.object(helper, "find_main_module", return_value=module))
        self.scan = self.enterContext(patch.object(helper, "scan_rtti_evidence", side_effect=AssertionError))
        self.input = self.enterContext(patch("builtins.input"))

    def test_declined_handoff_does_not_enroll_reserve_or_find(self):
        self.input.return_value = ""
        self.assertEqual(helper.main(), 1)
        self.enroll.assert_not_called()
        self.get.assert_not_called()
        self.find.assert_not_called()
        self.scan.assert_not_called()

    def test_missing_enrollment_stops_before_entering_guided_workflow(self):
        self.input.return_value = "YES"
        self.enroll.side_effect = SharedHandoffUnavailable("No existing enrollment found.")
        self.assertEqual(helper.main(), 1)
        self.get.assert_not_called()
        self.find.assert_not_called()
        self.scan.assert_not_called()

    def test_existing_but_revoked_session_never_reenrolls_or_exposes_relay_details(self):
        error = RelayError("synthetic private detail")
        error.__cause__ = HTTPError(SESSION["endpoint"], 403, "revoked", {}, None)
        self.input.return_value = "YES"
        self.get.side_effect = error
        with patch.object(helper, "log") as log:
            self.assertEqual(helper.main(), 1)
            self.assertIn("rejected the existing helper enrollment", log.call_args.args[0])
            self.assertNotIn("synthetic private detail", str(log.call_args_list))
        self.assertEqual([call.args[1] for call in self.get.call_args_list], ["/v1/builds/acquire"])
        self.scan.assert_not_called()

    def test_denied_or_held_or_published_never_scans(self):
        self.input.return_value = "YES"
        for reply in (RelayError("unavailable"), {**LEASED, "state": "already_published"},
                      {**LEASED, "state": "waiting"}):
            self.get.side_effect = [reply]
            self.assertEqual(helper.main(), 1)
            self.scan.assert_not_called()

    def test_wrong_file_or_store_never_claims_or_scans(self):
        self.input.return_value = "YES"
        for other in (replace(EXACT, storefront="xbox"), replace(EXACT, exe_sha256="b"*64)):
            self.read.return_value = other
            self.assertEqual(helper.main(), 1)
            self.get.assert_not_called()
            self.scan.assert_not_called()

    def test_expired_at_prompt_or_interrupted_releases_without_scan(self):
        for interrupted in (True, False):
            self.input.side_effect = ["YES", KeyboardInterrupt() if interrupted else ""]
            self.get.side_effect = [LEASED, RELEASED] if interrupted else [LEASED, RelayError("expired"), RELEASED]
            self.assertEqual(helper.main(), 130 if interrupted else 1)
            self.assertEqual(self.get.call_args.args[1], "/v1/builds/release")
            self.scan.assert_not_called()

    def test_malformed_grant_or_different_renewal_token_is_not_authority(self):
        self.lease.verify_file("C:/synthetic/Test.exe", EXACT.module_size)
        self.get.return_value = {**LEASED, "build": {**BUILD, "game_build": "9.9.9.9"}}
        with self.assertRaises(RelayError):
            self.lease.acquire(SESSION["endpoint"], None)
        self.assertEqual(self.lease.lease_id, "")
        self.get.side_effect = [LEASED, {**LEASED, "lease_id": "00000000-0000-4000-8000-000000000099"}]
        self.lease.acquire(SESSION["endpoint"], None)
        with self.assertRaises(RelayError):
            self.lease.renew()

    def test_lost_grant_response_retries_same_id_and_manual_decline_releases(self):
        lost = RelayError("response lost")
        lost.__cause__ = TimeoutError()
        self.get.side_effect = [lost, LEASED, RELEASED]
        self.input.side_effect = ["YES", "no"]
        self.assertEqual(helper.main(), 1)
        first, retry, release = self.get.call_args_list
        self.assertEqual(first, retry)
        self.assertEqual(release.args[1], "/v1/builds/release")
        self.scan.assert_not_called()

    def test_disposable_guided_stub_observes_each_confirmation_and_grant(self):
        self.input.side_effect = ["YES", *([""] * 6)]
        self.get.side_effect = [LEASED] * 7 + [RELEASED]
        stages = []

        def fake_step(_pid, _module, count):
            stages.append(count)
            self.assertEqual(self.input.call_count, len(stages) + 1)
            self.assertIn(f"step {len(stages)}/6", self.input.call_args.args[0])
            self.assertEqual(self.get.call_args.args[1], "/v1/builds/renew")
            return [], [], 0

        self.scan.side_effect = fake_step
        with tempfile.TemporaryDirectory() as temp, chdir(temp):
            self.assertEqual(helper.main(), 1)  # The stub produces no publishable evidence.
            self.assertFalse(any(Path(temp).iterdir()))
        self.assertEqual(stages, list(EXPECTED_CALIBRATION_COUNTS))
        self.assertEqual([call.args[1] for call in self.get.call_args_list],
                         ["/v1/builds/acquire"] + ["/v1/builds/renew"] * 6 + ["/v1/builds/release"])

    def test_publication_requires_exact_profile_and_existing_six_step_gate(self):
        self.lease.verify_file("C:/synthetic/Test.exe", EXACT.module_size)
        self.get.side_effect = [LEASED, LEASED, {"accepted": True, "profile_id": PROFILE["profile_id"]}]
        self.lease.acquire(SESSION["endpoint"], None)
        self.lease.renew()
        for change in ({"game_build": "different"}, {"module_size": 0x400000}, {"evidence": {}}):
            with self.assertRaises(RelayError):
                publish_profile_to_relay({**PROFILE, **change}, lease=self.lease)
        self.assertTrue(publish_profile_to_relay(PROFILE, lease=self.lease)["published"])
        self.lease.release()
        claim, renew, submit = self.get.call_args_list
        self.assertNotEqual(UUID(claim.kwargs["body"]["request_id"]), UUID(renew.kwargs["body"]["request_id"]))
        self.assertEqual(claim.kwargs["body"]["build"], BUILD)
        self.assertNotIn("lease_id", claim.kwargs["body"])
        self.assertEqual(renew.kwargs["body"]["lease_id"], ID)
        self.assertEqual(submit.args, (SESSION["endpoint"], "/v1/submit"))
        self.assertEqual(submit.kwargs["body"], {"protocol": 1, "device_id": "test", "profile": PROFILE,
                                                "lease_id": ID, "build": BUILD})
        self.enroll.assert_called_once()


class ExistingEnrollmentTests(unittest.TestCase):
    def test_shared_contract_never_uses_an_invitation_or_creates_state(self):
        with tempfile.TemporaryDirectory() as temp, patch.dict(
                os.environ, LOCALAPPDATA=temp, KFPS_RTTI_RELAY_STATE_DIR=""), patch(
                "rtti_relay_client._pending_enrollment", side_effect=AssertionError), patch(
                "rtti_relay_client.ensure_enrolled", side_effect=AssertionError):
            path = standard_state_path()
            self.assertEqual(enrollment_marker(), "missing")
            for url, invitation in ((DEFAULT_RELAY_URL, None), ("https://wrong.invalid", None),
                                    (DEFAULT_RELAY_URL, Path(temp) / "invitation")):
                with self.assertRaises(SharedHandoffUnavailable):
                    existing_enrolled_session(url, invitation)
                self.assertFalse(path.parent.exists())

            store = RelayStateStore(root=path.parent, protector=PlaintextTestProtector())
            state = {"schema": "kfps.rtti.relay-state.v1", "device_secret": "ab"*32,
                     "helper_id": "stub", "credential": "fixture-only", "endpoint": "https://wrong.invalid"}
            store.save(state)
            self.assertEqual(enrollment_marker(), "present")
            with patch("rtti_relay_client.RelayStateStore", return_value=store):
                with self.assertRaises(SharedHandoffUnavailable):
                    existing_enrolled_session(DEFAULT_RELAY_URL, None)
                store.save({**state, "endpoint": DEFAULT_RELAY_URL})
                previous = path.read_bytes()
                session = existing_enrolled_session(DEFAULT_RELAY_URL, None)
                self.assertEqual(session["helper_id"], "stub")
                self.assertEqual(path.read_bytes(), previous)
                path.write_bytes(b"not protected state")
                self.assertEqual(enrollment_marker(), "present")
                with self.assertRaises(SharedHandoffUnavailable):
                    existing_enrolled_session(DEFAULT_RELAY_URL, None)
            with patch.dict(os.environ, KFPS_RTTI_RELAY_STATE_DIR=temp):
                self.assertEqual(enrollment_marker(), "unverified")


if __name__ == "__main__":
    unittest.main()
