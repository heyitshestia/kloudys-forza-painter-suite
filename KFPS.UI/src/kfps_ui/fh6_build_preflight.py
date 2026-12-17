"""Public, read-only build approval for a user-requested FH6 live transfer."""
from __future__ import annotations

import base64
import errno
import hashlib
import json
import os
import re
import socket
import ssl
import tempfile
import time
from contextlib import suppress
from dataclasses import asdict, dataclass
from http.client import IncompleteRead
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import HTTPRedirectHandler, Request, build_opener

import psutil

from fh6_rtti_registry import (
    DEFAULT_RELAY_REMOTE_URL, MAX_REGISTRY_BYTES, MIN_MODULE_SIZE, MAX_MODULE_SIZE,
    normalize_profile, parse_registry_bytes,
)
from tools.fh6_rtti_calibrator.fh6_build_identity import (
    Build, FileIdentityReader, SCHEMA, TrialTarget, XboxPackage, xbox_package_for,
)

from .fh6_calibration import complete_profile


_reader = FileIdentityReader()
OFFLINE_MAX_AGE = 900


class TemporaryOutage(Exception):
    """Only raised before a usable response from the public endpoint."""

    def __init__(self, code=0):
        super().__init__()
        self.code = code


class BuildSourceUnavailable(ValueError):
    """Display-safe failure about the selected installation, not relay availability."""

    def __init__(self, message, *, reason="source", store="unknown"):
        super().__init__(message)
        self.reason = reason
        self.store = store


class ApprovalIssue(ValueError):
    def __init__(self, state, code=0):
        super().__init__(state)
        self.state = state
        self.code = code


@dataclass(frozen=True)
class ApprovalDiagnostic:
    endpoint: str
    reason: str
    http: int = 0

    def message(self):
        if self.reason == "http":
            if self.http == 429:
                return "Too many approval requests. Wait a minute before retrying."
            return f"The FH6 approval service returned HTTP {self.http}. Try again later."
        return {
            "timeout": "The FH6 approval service timed out. Check your connection and retry.",
            "dns": "Windows could not find the FH6 approval server. Check your connection and retry.",
            "tls": "KFPS could not verify the secure connection. Check your system clock and network.",
            "connection": "KFPS could not reach the FH6 approval service. Check your connection and retry.",
            "storage": "KFPS could not access its local approval files. Check folder permissions and free space.",
            "disabled": "Online approval checks are disabled. Enable them or use Game saves.",
            "no_trial": "KFPS couldn't identify the exact build and there's no published calibration for this store. Retry later or use Game saves.",
            "access_denied": "Windows denied access to FH6. Start the game and KFPS with the same permissions, or use Game saves. Nothing was marked out of date.",
            "inconclusive": "KFPS couldn't check the previous calibration. Wait for FH6 to finish loading and retry. Nothing was marked out of date.",
        }.get(self.reason, "Could not verify the FH6 approval. Retry or send a problem report with technical details.")


def approval_diagnostic(exc, endpoint):
    """Classify without retaining exception text, URLs, paths or certificate details."""
    cause = exc.__cause__ or exc
    code = getattr(cause, "code", 0)
    if type(code) is int and 400 <= code <= 599:
        return ApprovalDiagnostic(endpoint, "http", code)
    reason = cause.reason if isinstance(cause, URLError) else cause
    if isinstance(reason, ssl.SSLError):
        kind = "tls"
    elif isinstance(reason, socket.gaierror):
        kind = "dns"
    elif isinstance(reason, TimeoutError):
        kind = "timeout"
    elif isinstance(exc, (TemporaryOutage, URLError, ConnectionError)):
        kind = "connection"
    elif isinstance(exc, OSError):
        return ApprovalDiagnostic("cache", "storage")
    elif isinstance(exc, ApprovalIssue):
        kind = exc.state
    else:
        kind = "unexpected"
    return ApprovalDiagnostic(endpoint, kind)


def _connection_outage(exc):
    if isinstance(exc, ssl.SSLError):
        return False
    return isinstance(exc, (socket.gaierror, TimeoutError, ConnectionError)) or (
        isinstance(exc, OSError) and exc.errno in {errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTUNREACH,
                                                   10050, 10051, 10065})


def running_build(target, cancelled=None, *, transfer=False, previous=None):
    """Only ask for the executable path of the PID already selected by the UI."""
    if target.adapter.key != "fh6":
        raise ValueError("Not an FH6 target")
    try:
        path = Path(psutil.Process(target.pid).exe())
    except psutil.AccessDenied:
        raise BuildSourceUnavailable("Windows did not provide the selected game's executable path. "
                                    "Use a supported offline transfer instead; no build was verified.",
                                     reason="access_denied") from None
    if (not path.is_absolute() or path.name.casefold() != target.process_name.casefold()
            or path.name.casefold() not in {name.casefold() for name in target.adapter.process_names}):
        raise ValueError("Selected executable changed")
    parts = {p.casefold() for p in path.parts}
    store = "xbox" if parts & {"windowsapps", "xboxgames"} else "steam" if "steamapps" in parts else "unknown"
    location = "XboxGames installation" if "xboxgames" in parts else (
        "Steam library installation" if "steamapps" in parts else "selected installation")
    # Never downgrade a previously identified build, including admin handoff.
    recheck_trial = isinstance(previous, TrialTarget)
    allow_trial = transfer and (previous is None or recheck_trial)
    try:
        if "steamapps" in parts and store == "xbox":
            raise ValueError("Conflicting storefronts")
        package = xbox_package_for(path, allow_trial=allow_trial)
        if package is not None:
            if allow_trial and recheck_trial and isinstance(package, XboxPackage):
                return TrialTarget("xbox", (path, package.package_full_name))
            return package
        if store == "xbox":
            raise BuildSourceUnavailable(f"The {location} does not match the registered Xbox package. "
                                         "Check the installation in the Xbox app or use a supported offline transfer.",
                                         reason="invalid", store=store)
        build = _reader.read(path, SCHEMA, cancelled, allow_trial=allow_trial and store == "steam",
                             recheck_trial=recheck_trial)
        if build.storefront != "steam":
            raise ValueError("Not the registered FH6 package")
        return build
    except BuildSourceUnavailable:
        raise
    except PermissionError:
        raise BuildSourceUnavailable(f"Windows denied read access to the {location}. "
                                    "KFPS cannot verify its executable fingerprint for live transfer or calibration. "
                                    "Use a supported offline transfer instead; do not change game permissions.",
                                     reason="access_denied", store=store) from None
    except (OSError, ValueError):
        if cancelled is not None and cancelled.is_set():
            raise
        raise BuildSourceUnavailable(f"The {location} could not be verified using its registered storefront "
                                    "and executable metadata. Check the installation in its store client before "
                                    "starting a new live transfer, or use a supported offline transfer.",
                                     reason="invalid", store=store) from None


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _get(url, etag, limit):
    # Match the existing KFPS registry reader on both status and registry requests.
    request = Request(url, method="GET", headers={
        "Accept": "application/json",
        "Cache-Control": "no-cache",
        "User-Agent": "KFPS-RTTI-Updater/1",
    })
    if etag:
        request.add_header("If-None-Match", etag)
    if "/builds/status?" in url:
        request.add_header("X-KFPS-Local-Trial", "1")
    try:
        response = build_opener(_NoRedirect()).open(request, timeout=5)
    except HTTPError as exc:
        with exc:
            if exc.code == 304 and etag:
                return 304, exc.headers.get("ETag", ""), b""
            if exc.code in (502, 503, 504):
                raise TemporaryOutage from exc
            if exc.code in (401, 403):
                raise ApprovalIssue("denied") from exc
            raise
    except URLError as exc:
        if _connection_outage(exc.reason):
            raise TemporaryOutage from exc
        raise
    except OSError as exc:
        if _connection_outage(exc):
            raise TemporaryOutage from exc
        raise
    with response:
        try:
            data = response.read(limit + 1)
        except (OSError, IncompleteRead) as exc:
            raise ApprovalIssue("invalid") from exc
        if len(data) > limit:
            raise ApprovalIssue("invalid")
        return response.status, response.headers.get("ETag", ""), data


def _digest(obj, *, sorted_keys=True):
    data = json.dumps(obj, sort_keys=sorted_keys, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def _write(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    try:
        with temp:
            temp.write(content)
        os.replace(temp.name, path)
    finally:
        Path(temp.name).unlink(missing_ok=True)


def _validate_status(build, status):
    if not isinstance(status, dict) or type(status.get("protocol")) is not int or status["protocol"] != 1:
        raise ApprovalIssue("invalid")
    if (status.get("build") != asdict(build)
            or (not isinstance(build, XboxPackage) and type(status["build"]["module_size"]) is not int)):
        raise ApprovalIssue("mismatch")
    state = status.get("state")
    if state == "approved" and isinstance(build, XboxPackage):
        raise ApprovalIssue("invalid")
    if state == "in_progress" and type(status.get("expires_at")) is int and status["expires_at"] > 0:
        return state
    if state in ("unknown", "ambiguous"):
        return state
    if (state not in ("approved", "community") or not re.fullmatch("fh6-[0-9a-f]{20}", status.get("profile_id") or "")
            or not re.fullmatch("[0-9a-f]{64}", status.get("profile_sha256") or "")):
        raise ApprovalIssue("invalid")
    return state


def _exact_profile(build, status, raw):
    p = normalize_profile(raw)
    if (p["profile_id"] == status["profile_id"] and p["game"] == build.game
            and p["game_build"] == build.game_build
            and (isinstance(build, XboxPackage) or p["module_size"] == build.module_size)
            and _digest(raw) == _digest(p) == status["profile_sha256"]):
        return p
    return None


def _validate_trial(build, trial):
    """A six-step result can be tested locally, never treated as an exact grant."""
    if not isinstance(trial, dict) or set(trial) != {"build", "profile", "profile_id", "profile_sha256"}:
        raise ApprovalIssue("invalid")
    source = (XboxPackage if "package_full_name" in trial["build"] else Build)(**trial["build"])
    if source.storefront != build.storefront:
        raise ApprovalIssue("mismatch")
    if not isinstance(build, TrialTarget) and (
            type(source) is not type(build) or source.arch != build.arch or source.game != build.game
            or source.calibration_schema != build.calibration_schema
            or tuple(map(int, source.game_build.split("."))) >= tuple(map(int, build.game_build.split(".")))):
        raise ApprovalIssue("mismatch")
    profile = complete_profile(trial["profile"], source)
    if (profile["descriptor_offset"] + 16 + len(profile["update_code"]) > profile["module_size"]
            or min(profile["vtable_offsets"]) < 8):
        raise ApprovalIssue("invalid")
    if not _exact_profile(source, trial, profile):
        raise ApprovalIssue("mismatch")
    return profile


def _check_trial_once(pid, build, previous):
    """Use only the existing read-only profile validator. No editor or layer search."""
    import fh6_probe as probe
    from game_profiles import get_profile
    from native import process_memory_session

    with process_memory_session(pid, writable=False):
        size = probe.read_pe_image_size(pid, probe.get_base_address(pid))
        if (type(size) is not int or not MIN_MODULE_SIZE <= size <= MAX_MODULE_SIZE
                or isinstance(build, Build) and build.module_size != size):
            raise ValueError("Unverified running module")
        if previous["descriptor_offset"] + 16 + len(previous["update_code"]) > size:
            return None
        tables = [offset for offset in previous["vtable_offsets"] if 8 <= offset < size]
        if not tables:
            return None
        # A changed image size alone is not a failed calibration. Only the
        # in-memory transfer copy gets current bounds, never the source record.
        local = normalize_profile({**previous, "module_size": size, "game_build": build.game_build,
                                   "vtable_offsets": tables})
        result = probe.locate_calibrated_clivery_group_rtti(pid, get_profile("fh6"), [local], trial=True)
        return local if result else None


class ApprovalClient:
    def __init__(self, runtime_root, get=_get, *, protect=None, unprotect=None, now=time.time):
        self.path = runtime_root / "fh6-rtti" / "RTTI.dat"
        self.get = get
        self.now = now
        self.protect = protect or self._protect
        self.unprotect = unprotect or self._unprotect
        self.endpoint = "status"
        self.pin = ""
        self.trial = None
        self.rejected = None
        self._candidate = None

    @staticmethod
    def _protect(data):
        import win32crypt
        return win32crypt.CryptProtectData(data, "KFPS build approval", b"KFPS:offline-build:1", None, None, 1)

    @staticmethod
    def _unprotect(data):
        import win32crypt
        return win32crypt.CryptUnprotectData(data, b"KFPS:offline-build:1", None, None, 1)[1]

    def _recent_seal(self, record):
        if not record or type(record.get("accepted_at")) is not int:
            return False
        if not 0 <= self.now() - record["accepted_at"] <= OFFLINE_MAX_AGE:
            return False
        try:
            sealed = base64.b64decode(record["seal"], validate=True)
            payload = {k: v for k, v in record.items() if k != "seal"}
            return self.unprotect(sealed) == bytes.fromhex(_digest(payload))
        except Exception:
            return False

    def _record_path(self, build):
        return self.path.parent / "accepted" / (_digest(asdict(build)) + ".json")

    def _record(self, build):
        try:
            with self._record_path(build).open("rb") as stream:
                data = stream.read(16385)
            if len(data) <= 16384:
                record = json.loads(data)
                status = record["status"]
                state = _validate_status(build, status)
                if state in ("approved", "community") and _exact_profile(build, status, record["profile"]):
                    if state == "community":
                        complete_profile(record["profile"], build)
                    return record
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def has_exact_cache(self, build):
        return not isinstance(build, TrialTarget) and self._record(build) is not None

    def _latest_trial(self, target):
        self.endpoint = "trial"
        url = DEFAULT_RELAY_REMOTE_URL.rsplit("/", 1)[0] + "/builds/latest?" + urlencode({"storefront": target.storefront})
        code, _, data = self.get(url, "", 4096)
        if code in (502, 503, 504):
            raise TemporaryOutage(code)
        if code != 200:
            raise ApprovalIssue("denied" if code in (401, 403) else "unavailable", code)
        try:
            status = json.loads(data.decode("utf-8"))
            if not isinstance(status, dict) or type(status.get("protocol")) is not int or status["protocol"] != 1:
                raise ApprovalIssue("invalid")
            if set(status) == {"protocol", "state"} and status["state"] in ("unknown", "ambiguous"):
                raise ApprovalIssue("no_trial" if status["state"] == "unknown" else "ambiguous")
            if set(status) != {"protocol", "state", "trial"} or status["state"] != "trial":
                raise ApprovalIssue("invalid")
            trial = status["trial"]
            profile = _validate_trial(target, trial)
            # This identifies the source, not the running build. As with a
            # community result the normal transfer validator tests it locally.
            # A miss must reach ordinary recovery, not mark any build stale.
            self.pin = json.dumps({**trial, "profile": profile, "source_only": True}, separators=(",", ":"))
            return "candidate"
        except ApprovalIssue:
            raise
        except (ValueError, KeyError, TypeError) as exc:
            raise ApprovalIssue("invalid") from exc

    def check(self, build):
        self.pin = ""
        self._candidate = None
        self.trial = self.rejected = None
        self.endpoint = "status"
        if os.environ.get("KFPS_DISABLE_RTTI_UPDATE", "").strip().lower() in {"1", "on", "yes", "true"}:
            raise ApprovalIssue("disabled")
        if isinstance(build, TrialTarget):
            return self._latest_trial(build)
        prior = self._record(build)
        # Retire offline eligibility before consulting the relay. A crash or
        # write-protected receipt must not preserve a subsequently rejected grant.
        if prior:
            try:
                self._record_path(build).unlink()
            except FileNotFoundError:
                prior = None
        # The relay hashes the complete status representation for its strong
        # ETag. Never send a persisted validator detached from that representation.
        conditional = ""
        if prior and prior.get("etag") == '"' + _digest(prior["status"], sorted_keys=False) + '"':
            conditional = prior["etag"]
        status_url = DEFAULT_RELAY_REMOTE_URL.rsplit("/", 1)[0] + "/builds/status?"
        try:
            code, etag, data = self.get(status_url + urlencode(asdict(build)), conditional, 4096)
            if code in (502, 503, 504):
                raise TemporaryOutage(code)
        except TemporaryOutage:
            if prior:
                _write(self._record_path(build), json.dumps(prior, ensure_ascii=False).encode("utf-8"))
            if not self._recent_seal(prior):
                raise
            self._pin(prior["status"], prior["profile"])
            return "last_known"
        except HTTPError as exc:
            self._record_path(build).unlink(missing_ok=True)
            raise ApprovalIssue("denied" if exc.code in (401, 403) else "unavailable") from exc
        except Exception:
            self._record_path(build).unlink(missing_ok=True)
            raise
        try:
            return self._online(build, prior, conditional, code, etag, data)
        except Exception as exc:
            # A fresh but unusable response is not an outage. Do not retain
            # an older offline permission after contradictory evidence.
            self._record_path(build).unlink(missing_ok=True)
            if isinstance(exc, (ValueError, KeyError, TypeError)) and not isinstance(exc, ApprovalIssue):
                raise ApprovalIssue("invalid") from exc
            raise

    def _pin(self, status, profile):
        self.pin = json.dumps({"build": status["build"], "profile_id": status["profile_id"],
                               "profile_sha256": status["profile_sha256"], "profile": profile},
                              ensure_ascii=False, separators=(",", ":"))

    def _online(self, build, prior, conditional, code, etag, data):
        if code == 304 and conditional and (not etag or etag == conditional):
            status, etag = prior["status"], conditional
        elif code == 200:
            status = json.loads(data.decode("utf-8"))
            state = _validate_status(build, status)
            if "trial" in status:
                if state != "unknown":
                    raise ApprovalIssue("invalid")
                self.trial = _validate_trial(build, status["trial"])
                return "trial"
            if state == "community":
                profile = complete_profile(status.get("profile"), build)
                if not _exact_profile(build, status, profile):
                    raise ApprovalIssue("mismatch")
                self._pin(status, profile)
                # A public suggestion is not trusted registry approval. Only a
                # completed, locally validated transfer earns outage-cache use.
                self._candidate = (build, status, profile)
                if (prior and prior["status"] == status and self._recent_seal(prior)):
                    _write(self._record_path(build), json.dumps(prior, ensure_ascii=False).encode("utf-8"))
                return state
            if state != "approved":
                self._record_path(build).unlink(missing_ok=True)
                return state
        else:
            if code == 304:
                raise ApprovalIssue("mismatch")
            raise ApprovalIssue("denied" if code in (401, 403) else "unavailable", code)

        profile = self._ensure_profile(build, status, prior)
        self._remember(build, status, profile, etag)
        self._pin(status, profile)
        return "approved"

    def try_previous(self, build, pid, cancelled, recheck):
        # Recheck the process, input and binary after each observation. A
        # read error, changed process or cancellation is never negative evidence.
        source = self.trial
        revision = _digest(source)
        marker = self.path.parent / "trials" / (_digest(asdict(build)) + ".json")
        for attempt in range(2):
            recheck()
            try:
                local = _check_trial_once(pid, build, source)
            except (PermissionError, psutil.AccessDenied):
                recheck()
                raise ApprovalIssue("access_denied") from None
            except Exception:
                recheck()
                raise ApprovalIssue("inconclusive") from None
            recheck()
            if local:
                # This is not an approval or a newly completed six-step result.
                # Never call _remember, set _candidate, or grant offline access.
                self.pin = json.dumps({"build": asdict(build), "profile_id": local["profile_id"],
                                       "profile_sha256": _digest(local), "profile": local,
                                       "trial_source_version": source["game_build"],
                                       "trial_source_sha256": revision}, separators=(",", ":"))
                # This note is diagnostic only. A locked old note cannot
                # overrule a successful check of the running game.
                with suppress(OSError):
                    marker.unlink(missing_ok=True)
                return "compatible"
            if not attempt and cancelled.wait(0.25):
                raise ApprovalIssue("inconclusive")
        try:
            _write(marker, json.dumps({"stale_profile_sha256": revision, "checked_at": int(self.now())}).encode())
        except OSError as exc:
            raise ApprovalIssue("storage") from exc
        self.rejected = revision
        return "stale"

    def finish_candidate(self, success):
        candidate, self._candidate = self._candidate, None
        if not candidate:
            return
        if success:
            self._remember(*candidate, "")
        else:
            self._record_path(candidate[0]).unlink(missing_ok=True)

    def _remember(self, build, status, profile, etag):
        record = {"status": status, "etag": etag, "profile": profile, "accepted_at": int(self.now())}
        try:
            record["seal"] = base64.b64encode(self.protect(bytes.fromhex(_digest(record)))).decode("ascii")
        except Exception:
            # Online evidence remains valid. No local protection means no offline authority.
            pass
        _write(self._record_path(build), json.dumps(record, ensure_ascii=False).encode("utf-8"))

    def _ensure_profile(self, build, status, prior):
        def read(data):
            registry = parse_registry_bytes(data)
            raw = json.loads(data)["profiles"]
            matching = [p for p in raw if p.get("profile_id") == status["profile_id"]]
            if len(raw) != len(registry["profiles"]) or len(matching) != 1:
                return None
            return _exact_profile(build, status, matching[0])

        try:
            with self.path.open("rb") as stream:
                profile = read(stream.read(MAX_REGISTRY_BYTES + 1))
        except (FileNotFoundError, ValueError):
            profile = None
        if not profile and prior:
            profile = _exact_profile(build, status, prior["profile"])
        if not profile:
            self.endpoint = "registry"
            code, _, data = self.get(DEFAULT_RELAY_REMOTE_URL, "", MAX_REGISTRY_BYTES)
            if code in (502, 503, 504):
                raise TemporaryOutage(code)
            if code != 200:
                raise ApprovalIssue("denied" if code in (401, 403) else "unavailable", code)
            profile = read(data)
            if not profile:
                raise ApprovalIssue("mismatch")
        return profile
