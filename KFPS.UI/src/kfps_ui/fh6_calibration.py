"""One opt-in, user-paced FH6 community calibration. No account or enrollment."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from queue import SimpleQueue
import secrets
from threading import Event
from urllib.error import HTTPError
from uuid import uuid4

from fh6_rtti_registry import (
    EXPECTED_CALIBRATION_COUNTS, empty_registry, normalize_profile, registry_with_profile, write_registry_file,
)
from tools.fh6_rtti_calibrator.fh6_build_identity import FileIdentityReader, SCHEMA, XboxPackage, xbox_package_for
from tools.fh6_rtti_calibrator.rtti_relay_client import DEFAULT_RELAY_URL, RelayError, _request_json


class _Stop(Exception):
    pass


def complete_profile(raw, build):
    profile = normalize_profile(raw)
    evidence = profile["evidence"]
    if (profile != raw or profile["game_build"] != build.game_build
            or (not isinstance(build, XboxPackage) and profile["module_size"] != build.module_size)
            or evidence["workflow"] != "six_step_template_calibration"
            or evidence["confidence"] not in ("high", "very_high")
            or evidence["scan_count"] < 6
            or tuple(evidence["distinct_counts"]) != EXPECTED_CALIBRATION_COUNTS):
        raise ValueError("Incomplete community calibration")
    return profile


@dataclass(frozen=True)
class _TemplateIdentity:
    key: str
    group: int
    table: int
    vtable: int


class Calibration:
    def __init__(self, pending, build, cancelled, results_root):
        self.results_root = results_root
        self.results = None
        self.pending = pending
        self.build = build
        self.cancelled = cancelled
        self.steps = SimpleQueue()
        self.token = secrets.token_hex(32)
        self.reader = FileIdentityReader()
        self.module_size = None if isinstance(build, XboxPackage) else build.module_size
        self.completed = 0
        self.retrying = False
        self.anchor: _TemplateIdentity | None = None
        self.profile = None
        self.rejected = None
        self._release_needed = False

    def check_cancelled(self):
        if self.cancelled.is_set():
            raise _Stop("cancelled")

    def _active(self):
        self.check_cancelled()
        try:
            self.pending.verify()
        except Exception:
            raise _Stop("changed") from None

    def _request(self, action):
        body = {"protocol": 1, "build": asdict(self.build), "token": self.token}
        if action == "acquire" and self.rejected:
            body["stale_profile_sha256"] = self.rejected
        if action == "submit":
            body["profile"] = self.profile
        for attempt in range(2):
            if action != "release":
                self._active()
            try:
                reply = _request_json(DEFAULT_RELAY_URL, "/v1/builds/community/" + action, body=body, timeout=5)
            except RelayError as exc:
                cause = exc.__cause__
                code = cause.code if isinstance(cause, HTTPError) else None
                if code == 409:
                    raise _Stop("conflict") from None
                if code == 429:
                    raise _Stop("busy") from None
                if attempt or action == "release" or code not in (None, 502, 503, 504) or not isinstance(cause, OSError):
                    raise _Stop("upload_failed" if action == "submit" else "unavailable") from None
                continue
            if (not isinstance(reply, dict) or type(reply.get("protocol")) is not int or reply["protocol"] != 1
                    or reply.get("build") != body["build"]
                    or (not isinstance(self.build, XboxPackage) and type(reply["build"]["module_size"]) is not int)):
                raise _Stop("invalid")
            return reply.get("state")

    def target(self):
        self._active()
        return self.pending.target.pid, None

    def verify(self, module):
        self._active()
        if not module.get("path") or type(module.get("size")) is not int:
            raise _Stop("changed")
        if isinstance(self.build, XboxPackage):
            if xbox_package_for(module["path"]) != self.build:
                raise _Stop("changed")
            if self.module_size is None:
                self.module_size = module["size"]
        elif self.reader.read(module["path"], SCHEMA, self.cancelled) != self.build:
            raise _Stop("changed")
        if not self.module_size or self.module_size != module["size"]:
            raise _Stop("changed")

    def prepare(self, module):
        # A local setup failure must not occupy the shared slot. A lost
        # acquisition response, however, may already have reserved it.
        self.verify(module)
        self._release_needed = True
        state = self._request("acquire")
        if state in ("waiting", "already_published"):
            self._release_needed = False
            raise _Stop(state)
        if state != "leased":
            raise _Stop("invalid")
        self._active()

    def confirm(self, step, count, module):
        self.verify(module)
        if step != self.completed + 1 or count != EXPECTED_CALIBRATION_COUNTS[step - 1]:
            raise _Stop("invalid")
        # A distinct event prevents a second click from confirming the next step.
        confirmed = Event()
        self.steps.put((step, count, confirmed, self.retrying))
        ticks = 0
        while not confirmed.wait(0.25):
            self.check_cancelled()
            ticks += 1
            if ticks % 360 == 0 and self._request("renew") != "leased":
                raise _Stop("conflict")
        if self._request("renew") != "leased":
            raise _Stop("conflict")
        self.verify(module)

    def accepted_evidence(self, step, evidence):
        self._active()
        # A type-only match does not establish that the user changed a layer
        # count. Only the same unambiguous live group may advance the wizard.
        groups = [entry for entry in evidence if entry.get("source") == "live_group_candidate"
                  and entry.get("layer_count") == EXPECTED_CALIBRATION_COUNTS[step - 1]]
        if len(groups) == 1:
            candidate = groups[0].get("candidate") or {}
            identity = _TemplateIdentity(groups[0].get("key"), candidate.get("group"),
                                         candidate.get("table"), candidate.get("vtable"))
            if (identity.key and identity.group and identity.table and identity.vtable
                    and step == self.completed + 1 and (step == 1 or identity == self.anchor)):
                if step == 1:
                    self.anchor = identity
                self.completed = step
                self.retrying = False
                return groups
        self.retrying = True
        return []

    def complete(self, profile, module):
        self.verify(module)
        if (self.completed != 6 or profile.get("module_size") != self.module_size
                or profile.get("game_build") not in ("", self.build.game_build)):
            raise _Stop("invalid")
        self.profile = complete_profile({**profile, "game_build": self.build.game_build}, self.build)

    def run(self):
        from tools.fh6_rtti_calibrator.kfps_fh6_six_step_locator_calibrator import six_step_template_calibration

        try:
            if six_step_template_calibration(guide=self, auto_publish=False) or not self.profile:
                return "incomplete"
            self._active()
            self.steps.put((0, 0, None, False))
            if self.results_root is not None:
                try:
                    directory = self.results_root / uuid4().hex
                    write_registry_file(directory / "RTTI.dat", registry_with_profile(empty_registry(), self.profile))
                    self.results = directory
                except OSError:
                    pass  # An unwritable local copy must not prevent a verified upload.
            state = self._request("submit")
            if state not in ("shared", "duplicate"):
                return "invalid"
            self._release_needed = False
            return state
        except _Stop as exc:
            return str(exc)
        except PermissionError:
            return "access_denied"
        except Exception:
            return "incomplete" if self._release_needed else "setup_failed"
        finally:
            self.anchor = None
            if self._release_needed:
                try:
                    self._request("release")
                except Exception:
                    pass  # The server also expires abandoned reservations.
