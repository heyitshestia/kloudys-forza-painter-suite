"""Small synthetic archive inputs for model discovery, not renderable vehicle assets."""
from pathlib import Path
import struct
import zipfile


def members(code, ident, payload=b"body"):
    mesh = "Scene/Exterior/Platform/body_a.modelbin"
    bundle = b"burG\x01\x01\0\0" + struct.pack("<III", 44, 44 + len(payload), 1) + bytes(24) + payload
    return {
        f"Scene/animations/Mojo/clip/carclips_{ident}.clipd": b"synthetic clip",
        code + ".carbin": (b"\x07\0" + bytes(17) + struct.pack("<II", ident, len(code)) + code.encode()
                           + struct.pack("<IHII", 0, 0, 1, 0)),
        "Manifest.xml": (f'<Manifest><NonUpgradeablePart><Model path="game:/media/cars/{code}/{mesh}"/>'
                         '</NonUpgradeablePart></Manifest>').encode(),
        mesh: bundle,
        "LiveryMasks/Masks.xml": b'<LiveryMasks><Top valid="true"/></LiveryMasks>',
        "LiveryMasks/top.swatchbin": bundle,
    }


def write_model(folder, code, ident, payload=b"body", *, entries=None, repacked=False):
    path = Path(folder) / (code + ".zip")
    path.parent.mkdir(parents=True, exist_ok=True)
    entries = members(code, ident, payload) if entries is None else entries
    with zipfile.ZipFile(path, "w") as archive:
        for name, data in sorted(entries.items(), reverse=repacked):
            info = zipfile.ZipInfo(name, (2026 if repacked else 2025, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED if repacked else zipfile.ZIP_STORED
            archive.writestr(info, data)
    return path
