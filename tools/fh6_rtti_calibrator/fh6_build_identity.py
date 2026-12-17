"""Metadata of one supplied executable. Never discovers, opens or reads a process."""
from __future__ import annotations

import ctypes
import hashlib
import os
import re
import struct
import xml.etree.ElementTree as ET
from ctypes import wintypes
from dataclasses import asdict, dataclass
from pathlib import Path
from time import time_ns

from fh6_rtti_registry import MIN_MODULE_SIZE, MAX_MODULE_SIZE, is_xbox_package

SCHEMA = "six_step_template_calibration_v1"
VERSION_RE = r"(?:0|[1-9][0-9]{0,4})(?:\.(?:0|[1-9][0-9]{0,4})){3}"


@dataclass(frozen=True)
class Build:
    game: str
    game_build: str
    module_size: int
    storefront: str
    arch: str
    calibration_schema: str
    exe_sha256: str

    def __post_init__(self):
        if (self.game != "fh6" or not re.fullmatch(VERSION_RE, self.game_build)
                or max(map(int, self.game_build.split("."))) > 65535
                or type(self.module_size) is not int or not MIN_MODULE_SIZE <= self.module_size <= MAX_MODULE_SIZE
                or self.storefront not in ("steam", "xbox") or self.arch != "x64"
                or self.calibration_schema != SCHEMA or not re.fullmatch("[0-9a-f]{64}", self.exe_sha256)):
            raise ValueError("Incomplete or unsupported FH6 build identity")


@dataclass(frozen=True)
class XboxPackage:
    game: str
    game_build: str
    storefront: str
    arch: str
    calibration_schema: str
    package_full_name: str

    def __post_init__(self):
        if not is_xbox_package(asdict(self)):
            raise ValueError("Invalid FH6 Xbox package identity")


@dataclass(frozen=True)
class TrialTarget:
    """Local transfer identity only. Never serialize this as a build or a cache key."""
    storefront: str
    stamp: tuple
    game_build = "unknown"


def _image_metadata(stream):
    dos = stream.read(64)
    if len(dos) != 64 or dos[:2] != b"MZ":
        raise ValueError("Missing executable metadata")
    offset, = struct.unpack_from("<I", dos, 60)
    if not 64 <= offset <= 1024 * 1024:
        raise ValueError("Invalid executable header offset")
    stream.seek(offset)
    header = stream.read(84)
    if (len(header) != 84 or header[:4] != b"PE\0\0" or struct.unpack_from("<H", header, 4)[0] != 0x8664
            or struct.unpack_from("<H", header, 20)[0] < 60 or struct.unpack_from("<H", header, 24)[0] != 0x20B):
        raise ValueError("Missing x64 executable metadata")
    return "x64", struct.unpack_from("<I", header, 80)[0]


def _file_version(path):
    # The fixed Windows version resource; never loads the executable as code.
    api = ctypes.WinDLL("version", use_last_error=True)
    size = api.GetFileVersionInfoSizeW(str(path), None)
    if not 0 < size <= 4 * 1024 * 1024:
        raise ValueError("File version unavailable")
    data = ctypes.create_string_buffer(size)
    pointer, length = ctypes.c_void_p(), wintypes.UINT()
    if (not api.GetFileVersionInfoW(str(path), 0, size, data)
            or not api.VerQueryValueW(data, "\\", ctypes.byref(pointer), ctypes.byref(length))
            or length.value < 16 or not pointer.value):
        raise ValueError("Invalid file version resource")
    signature, _, hi, lo = struct.unpack("<4I", ctypes.string_at(pointer, 16))
    if signature != 0xFEEF04BD or not (hi or lo):
        raise ValueError("Invalid fixed file version")
    return f"{hi >> 16}.{hi & 65535}.{lo >> 16}.{lo & 65535}"


def _registered_package(full_name):
    get_path = ctypes.WinDLL("kernel32").GetPackagePathByFullName
    length = wintypes.UINT()
    if get_path(full_name, ctypes.byref(length), None) != 122 or not 1 <= length.value <= 32768:
        return None
    path = ctypes.create_unicode_buffer(length.value)
    return Path(path.value) if not get_path(full_name, ctypes.byref(length), path) else None


def _package_version(path, *, fh6_only=False, allow_trial=False):
    # Verify the exact Microsoft package registration, not a folder-name guess.
    for folder in path.parents[:4]:
        if folder == folder.parent or folder.name.lower() in ("steamapps", "xboxgames", "windowsapps", "common"):
            break
        match = re.fullmatch(r"[A-Za-z0-9.-]+_(" + VERSION_RE + r")_x64__8wekyb3d8bbwe", folder.name, re.I)
        name, version = (folder.name, match[1]) if match else ("", "")
        if not name:
            for filename in ("AppxManifest.xml", "MicrosoftGame.config"):
                manifest = folder / filename
                if not manifest.is_file():
                    continue
                with manifest.open("rb") as source:
                    data = source.read(1024 * 1024 + 1)
                if len(data) > 1024 * 1024 or b"<!DOCTYPE" in data.upper():
                    raise ValueError("Invalid package metadata")
                identity = ET.fromstring(data).find("{*}Identity")
                if identity is not None:
                    version = identity.get("Version", "")
                    package = identity.get("Name", "")
                    if fh6_only and identity.get("ProcessorArchitecture", "x64").casefold() != "x64":
                        return ""
                    if fh6_only and allow_trial and folder == path.parent:
                        if package.casefold() != "microsoft.fortebasegame":
                            return ""
                        if not re.fullmatch(VERSION_RE, version) or max(map(int, version.split("."))) > 65535:
                            return TrialTarget("xbox", (path, manifest, hashlib.sha256(data).digest()))
                    if re.fullmatch(VERSION_RE, version) and re.fullmatch("[A-Za-z0-9.-]{1,128}", package):
                        name = f"{package}_{version}_x64__8wekyb3d8bbwe"
                        break
        if name:
            if fh6_only and (folder != path.parent or
                             name.lower() != f"microsoft.fortebasegame_{version}_x64__8wekyb3d8bbwe"):
                return ""
            registered = _registered_package(name)
            if registered and registered.resolve(strict=True) == folder.resolve(strict=True):
                return version
            if not registered and fh6_only and allow_trial:
                # The FH6 package family is known, but Windows couldn't confirm
                # its full version. Do not infer the version from the directory.
                return TrialTarget("xbox", (path, name))
    return ""


def xbox_package_for(path, *, allow_trial=False):
    """Match the selected game's executable to the registered FH6 package root."""
    path = Path(path)
    if not path.is_absolute() or path.name.casefold() != "forzahorizon6.exe":
        return None
    if any(p.name.casefold() == "steamapps" for p in path.parents):
        return None
    version = _package_version(path, fh6_only=True, allow_trial=allow_trial)
    if isinstance(version, TrialTarget):
        return version
    if not version:
        return None
    return XboxPackage("fh6", version, "xbox", "x64", SCHEMA,
                       f"Microsoft.ForteBaseGame_{version}_x64__8wekyb3d8bbwe")


def _registered_steam_folder(folder):
    # The selected path is already known. Require its exact Steam installer
    # registration; a copied steamapps folder or a neighboring game is not proof.
    import winreg

    key = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall"
    for view in (winreg.KEY_WOW64_32KEY, winreg.KEY_WOW64_64KEY):
        try:
            entries = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, 0, winreg.KEY_READ | view)
        except FileNotFoundError:
            continue
        with entries:
            for index in range(winreg.QueryInfoKey(entries)[0]):
                name = winreg.EnumKey(entries, index)
                if not re.fullmatch(r"Steam App [1-9][0-9]*", name, re.I):
                    continue
                try:
                    with winreg.OpenKey(entries, name) as record:
                        if winreg.QueryValueEx(record, "DisplayName")[0].casefold() != "forza horizon 6":
                            continue
                        location = Path(winreg.QueryValueEx(record, "InstallLocation")[0])
                        if location.is_absolute() and location.resolve(strict=True) == folder:
                            return True
                except FileNotFoundError:
                    continue
    return False


def _steam_manifest_matches(folder):
    # Steam's library-local manifest is independent of the Windows uninstall
    # entry. Only use the top-level AppState fields, never a nested depot ID.
    manifest = folder.parent.parent / "appmanifest_2483190.acf"
    try:
        with manifest.open("rb") as stream:
            data = stream.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            return False
        text = data.decode("utf-8-sig")
    except (OSError, UnicodeError):
        return False
    if not re.match(r'^\s*"AppState"\s*\{', text):
        return False
    fields = text.split("{", 1)[1].split("{", 1)[0].split("}", 1)[0]
    ids = re.findall(r'(?im)^[ \t]*"appid"[ \t]+"([^"\r\n]*)"[ \t]*\r?$', fields)
    names = re.findall(r'(?im)^[ \t]*"installdir"[ \t]+"([^"\r\n]*)"[ \t]*\r?$', fields)
    return ids == ["2483190"] and len(names) == 1 and names[0].casefold() == folder.name.casefold()


def _store_version(path, *, allow_trial=False):
    xbox = _package_version(path)
    folder = next((p for p in path.parents if p.parent.name.casefold() == "common"
                   and p.parent.parent.name.casefold() == "steamapps"), None)
    if xbox:
        if folder is not None:
            raise ValueError("Conflicting storefront registration")
        return "xbox", xbox
    if folder is None:
        raise ValueError("Missing storefront registration")
    try:
        registered = _registered_steam_folder(folder)
    except OSError:
        if not allow_trial:
            raise
        registered = False
    if not registered:
        if allow_trial and _steam_manifest_matches(folder):
            return "steam", None
        raise ValueError("Missing storefront registration")
    try:
        return "steam", _file_version(path)
    except (OSError, ValueError):
        if not allow_trial:
            raise
        return "steam", None


def file_handle_stamp(stream):
    # Windows st_ctime is not the NTFS change time. FileBasicInfo uses
    # 100 ns ticks since 1601; return Unix nanoseconds for the age check.
    import msvcrt

    stat = os.fstat(stream.fileno())
    basic = ctypes.create_string_buffer(40)
    handle = wintypes.HANDLE(msvcrt.get_osfhandle(stream.fileno()))
    if not ctypes.WinDLL("kernel32").GetFileInformationByHandleEx(handle, 0, basic, len(basic)):
        raise ValueError("Cannot verify executable change time")
    changed, = struct.unpack_from("<q", basic.raw, 24)
    if not stat.st_ino or not changed:
        raise ValueError("Missing executable file identity")
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, (changed - 116444736000000000) * 100


def _stream_sha256(stream, cancelled):
    digest = hashlib.sha256()
    stream.seek(0)
    while True:
        if cancelled and cancelled.is_set():
            raise ValueError("Build check cancelled")
        chunk = stream.read(1024 * 1024)
        if not chunk:
            return digest.hexdigest()
        digest.update(chunk)


class FileIdentityReader:
    def __init__(self):
        self.last = None

    def read(self, path, schema, cancelled=None, *, allow_trial=False, recheck_trial=False):
        path = Path(path).resolve(strict=True)
        with path.open("rb") as stream:
            stamp = (path, file_handle_stamp(stream))
            arch, size = _image_metadata(stream)
            store, version = _store_version(path, allow_trial=allow_trial)
            if not MIN_MODULE_SIZE <= size <= MAX_MODULE_SIZE:
                raise ValueError("Invalid executable size")
            # Same-size writes can share a filesystem clock tick even on NTFS.
            # Never cache a digest made in that window, even for later use.
            settled = time_ns() - stamp[1][-1] >= 2_000_000_000
            cached = self.last
            # Recheck the same file and store even if version resources have
            # become readable since the lookup. Don't retry a full failed hash.
            if version is None or (allow_trial and recheck_trial and store == "steam"):
                digest = None
            elif settled and cached and cached[0] == stamp:
                digest = cached[1]
            else:
                try:
                    digest = _stream_sha256(stream, cancelled)
                except PermissionError:
                    raise
                except OSError:
                    if not allow_trial or store != "steam":
                        raise
                    digest = None
            with path.open("rb") as current:
                if file_handle_stamp(stream) != stamp[1] or file_handle_stamp(current) != stamp[1]:
                    raise ValueError("Executable changed during build verification")
            if digest is None:
                return TrialTarget("steam", (*stamp, size))
            build = Build("fh6", version, size, store, arch, schema, digest)
            self.last = (stamp, digest) if settled else None
            return build
