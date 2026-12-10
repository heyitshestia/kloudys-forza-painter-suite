"""Bounded model-source admission, not a substitute for the Studio converter."""
from contextlib import contextmanager
import hashlib
import json
import os
import struct
import xml.etree.ElementTree as ET
import zipfile

from .vehicle_assets import CAR_CLIP_RE, MAX_ARCHIVE_DIRECTORY_BYTES, MAX_ARCHIVE_ENTRIES, _check_cancel

MAX_MEMBER = 128 * 1024**2
MAX_EXPANDED = 768 * 1024**2
MAX_SCAN = 2 * 1024**3
MAX_XML = 4 * 1024**2
CHUNK = 256 * 1024


class InvalidModel(ValueError):
    pass


class ModelScanLimit(ValueError):
    pass


@contextmanager
def ordinary_zip(path, max_entries=MAX_ARCHIVE_ENTRIES):
    # ZipFile allocates the directory at open. Check it on the very same file handle.
    with path.open("rb") as stream:
        length = os.fstat(stream.fileno()).st_size
        stream.seek(max(0, length - 65557))
        tail = stream.read(65557)
        end = tail.rfind(b"PK\x05\x06")
        if end < 0 or len(tail) - end < 22:
            raise InvalidModel("ZIP directory is missing.")
        _, disk, central_disk, local, count, size, offset, comment = struct.unpack_from("<4s4H2IH", tail, end)
        if (disk or central_disk or local != count or not 1 <= count <= max_entries
                or size > MAX_ARCHIVE_DIRECTORY_BYTES or offset + size != length - len(tail) + end
                or len(tail) != end + 22 + comment):
            raise InvalidModel("ZIP directory is unsupported or exceeds its limit.")
        stream.seek(0)
        with zipfile.ZipFile(stream) as archive:
            if len(archive.infolist()) != count:
                raise InvalidModel("ZIP directory count changed.")
            yield archive


def small_member(archive, info, limit):
    if (not info or not 0 < info.file_size <= limit or info.flag_bits & 1
            or info.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)):
        raise InvalidModel("Missing or unsupported bounded member.")
    with archive.open(info) as source:
        data = source.read(info.file_size + 1)
    if len(data) != info.file_size:
        raise InvalidModel("Member length changed.")
    return data


def _xml(archive, files, key):
    data = small_member(archive, files.get(key), MAX_XML)
    declarations = data.replace(b"\x00", b"").upper()
    if b"<!DOCTYPE" in declarations or b"<!ENTITY" in declarations:
        raise InvalidModel("Unsupported XML declaration.")
    return ET.fromstring(data)


def _scene_header(block):
    if len(block) < 24:
        return False
    version = int.from_bytes(block[:2], "little")
    if not 1 <= version <= 11:
        return False
    pos = 2 + (16 if version >= 3 else 0) + (1 if version >= 5 else 0) + 4
    for _ in range(2):  # MediaName and SkeletonPath are length-prefixed strings.
        n = int.from_bytes(block[pos:pos + 4], "little")
        pos += 4 + n
        if n > 4096 or pos > len(block):
            return False
    return pos + (2 if version >= 2 else 0) + 4 <= len(block)


def _bundle_header(block, size):
    if len(block) < 20 or block[:4] != b"burG":
        return False
    if block[4:6] >= b"\x01\x01":
        header, total, count = struct.unpack_from("<III", block, 8)
        return 0 < count and 20 + count * 24 <= header <= total == size
    count = int.from_bytes(block[6:8], "little")
    return 0 < count and 16 + count * 24 <= size


def model_evidence(path, car_id, cancel, remaining):
    with ordinary_zip(path) as archive:
        files = {}
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/").casefold()
            if name in files:
                raise InvalidModel("Ambiguous member names.")
            files[name] = info
        clips = [(int(m[1]), info) for name, info in files.items() if (m := CAR_CLIP_RE.search(name))]
        if not clips or any(ident != car_id or not info.file_size for ident, info in clips):
            return None
        sizes = [info.file_size for info in files.values()]
        total = sum(sizes)
        if (max(sizes) > MAX_MEMBER or total > MAX_EXPANDED or
                any(i.flag_bits & 1 or i.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED)
                    for i in files.values())):
            raise InvalidModel("Unsupported model member or expansion size.")
        if total > remaining[0] or path.stat().st_size > remaining[1] or not remaining[2]:
            raise ModelScanLimit("Model candidates exceed the discovery read budget. Narrow the linked sources.")
        remaining[0] -= total
        remaining[1] -= path.stat().st_size
        remaining[2] -= 1
        scenes = [name for name in files if name.endswith(".carbin")]
        exact = [name for name in scenes if name.split("/")[-1] == path.stem.casefold() + ".carbin"]
        if len(exact or scenes) != 1:
            raise InvalidModel("The car scene is missing or ambiguous.")
        scene = (exact or scenes)[0]
        if files[scene].file_size < 24 or files.get("manifest.xml") is None or files["manifest.xml"].filename != "Manifest.xml":
            raise InvalidModel("No usable scene or manifest.")
        _check_cancel(cancel)
        manifest = _xml(archive, files, "manifest.xml")
        masks = _xml(archive, files, "liverymasks/masks.xml")
        prefix = f"game:/media/cars/{path.stem.casefold()}/"
        meshes = set()
        for model in manifest.iter("Model"):
            ref = model.get("path", "").replace("\\", "/").casefold()
            name = ref.removeprefix(prefix)
            if (ref.startswith(prefix) and name in files and name.endswith(".modelbin") and "__slod" not in name
                    and any(tag in "/" + name for tag in ("/exterior/", "/scene/undercarriage/", "/interior/interiorlod/"))):
                meshes.add(name)
        textures = {f"liverymasks/{node.tag.casefold()}.swatchbin" for node in masks
                    if node.get("valid", "").casefold() == "true"} & files.keys()
        if manifest.tag != "Manifest" or masks.tag != "LiveryMasks" or not meshes or not textures:
            raise InvalidModel("Missing referenced geometry or a projected mask.")

        # Consume members to EOF for CRC/truncation checks. Only one chunk and
        # one digest per member are retained; ZIP order, timestamps and codec are not identity.
        hashes = []
        for name, info in files.items():
            _check_cancel(cancel)
            digest = hashlib.sha256()
            length = 0
            with archive.open(info) as source:
                while block := source.read(min(CHUNK, info.file_size - length + 1)):
                    _check_cancel(cancel)
                    if length == 0:
                        if name == scene and not _scene_header(block):
                            raise InvalidModel("Invalid scene header.")
                        if name in meshes or name in textures:
                            if not _bundle_header(block, info.file_size):
                                raise InvalidModel("Invalid referenced bundle header.")
                    length += len(block)
                    if length > info.file_size:
                        raise InvalidModel("Member expanded beyond its declared length.")
                    digest.update(block)
            if length != info.file_size or not length and (name in meshes or name in textures):
                raise InvalidModel("Model member is truncated or empty.")
            hashes.append((info.filename.replace("\\", "/"), length, digest.hexdigest()))
        canonical = json.dumps(sorted(hashes), separators=(",", ":")).encode()
        return clips[0][1].filename, hashlib.sha256(canonical).hexdigest()
