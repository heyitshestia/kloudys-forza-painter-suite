"""Resolve a launch model from the linked FH6 installation, never a save or a running game."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import xml.etree.ElementTree as ET
import zipfile
import zlib

from . import model_archive
from .vehicle_assets import MAX_INDEX_ARCHIVES, VehicleAsset, _check_cancel

MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,199}")


class ModelChoiceRequired(ValueError):
    def __init__(self, models, revision, details):
        super().__init__("Choose the local model archive for this car.")
        self.models = tuple(models)
        self.revision = revision
        self.details = details


class ModelMissing(ValueError):
    pass


def installed_game_sources(*, drive_roots=None, steam_libraries=None):
    """Named install layouts only. No recursive search or running-process discovery."""
    from .vehicle_assets import _steam_install_roots, _windows_drive_roots
    try:
        drives = _windows_drive_roots() if drive_roots is None else drive_roots
        libraries = _steam_install_roots(drives) if steam_libraries is None else steam_libraries
    except InterruptedError:
        raise
    except OSError:
        return ()
    candidates = []
    for name in ("ForzaHorizon6", "Forza Horizon 6"):
        candidates.extend(("Steam", Path(library) / "steamapps/common" / name) for library in libraries)
        candidates.extend(("Xbox", Path(drive) / "XboxGames" / name / "Content") for drive in drives)
    roots = {}
    for source, root in candidates:
        try:
            if root not in roots and (root / "media/Cars").is_dir():
                roots[root] = f"{source}: {root}"
        except InterruptedError:
            raise
        except OSError:
            continue
    return tuple((label, root) for root, label in roots.items())


def _stamp(path):
    info = path.stat()
    return info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_dev, info.st_ino


def archive_digest(asset, cancel=None):
    path = Path(asset.archive_path)
    stamp = _stamp(path)
    if stamp[:2] != (asset.archive_size, asset.archive_mtime_ns):
        raise ValueError("The local model changed. Reopen the car.")
    content = hashlib.sha256()
    length = 0
    with path.open("rb") as stream:
        while block := stream.read(min(1024 * 1024, asset.archive_size - length + 1)):
            _check_cancel(cancel)
            length += len(block)
            if length > asset.archive_size:
                raise ValueError("The local model changed. Reopen the car.")
            content.update(block)
    if length != asset.archive_size or _stamp(path) != stamp:
        raise ValueError("The local model changed. Reopen the car.")
    return content.hexdigest()


def source_proof(asset, cancel=None):
    return {"state": "ready", "car_id": asset.car_id, "model_code": asset.model_code,
            "game_root": str(Path(asset.archive_path).parents[2]), "archive_sha256": archive_digest(asset, cancel)}


def _archives(game, cancel, model_code, *, fold=False):
    game = Path(game).absolute()
    paths = []
    for root in (game / "media/Cars", game / "Content/media/Cars", game):
        if root == game and root.name.casefold() != "cars":
            continue
        found = []
        try:
            if root.resolve() != root or not root.is_dir():
                continue
            for n, path in enumerate(root.iterdir()):
                _check_cancel(cancel)
                if n >= MAX_INDEX_ARCHIVES * 4:
                    raise ValueError("Too many entries in the linked car folder.")
                if path.suffix.casefold() == ".zip" and MODEL.fullmatch(path.stem):
                    if model_code is not None and (path.stem.casefold() != model_code.casefold()
                                                   if fold else path.stem != model_code):
                        continue
                    try:
                        ok = path.is_file() and path.resolve() == path and not path.is_symlink()
                    except InterruptedError:
                        raise
                    except OSError:
                        continue
                    if ok:
                        found.append(path)
                        if len(found) > MAX_INDEX_ARCHIVES:
                            raise ValueError("Too many archives in the linked car folder.")
        except InterruptedError:
            raise
        except OSError:
            continue
        if found:
            paths.extend(sorted(found, key=lambda p: (p.name.casefold(), p.name)))
    return paths


def _scope(game):
    return os.path.normcase(os.path.abspath(game)) if game else "<unlinked>"


def preference_path(index_path, game, car_id, model_code=""):
    scope = _scope(game)
    key = hashlib.sha256(f"{scope}\0{car_id}\0{model_code.casefold()}".encode()).hexdigest()
    return Path(index_path).parent / "model-choices" / (key + ".json")


def _remembered(path):
    try:
        with path.open("rb") as stream:
            raw = stream.read(1025)
        value = json.loads(raw) if len(raw) <= 1024 else None
        if isinstance(value, dict) and set(value) == {"revision", "model"}:
            return value
    except InterruptedError:
        raise
    except (OSError, ValueError, RecursionError):
        pass
    return None


def resolve_model(game, car_id, *, model_code=None, cancel=None, preference=None,
                  review=False, selection=None, other_games=(), expected_hash="", fold=False, year=None):
    """Return a proven asset, or a revision-bound choice. Never guess from a title."""
    _check_cancel(cancel)
    if type(car_id) is not int or not 0 < car_id < 2**31:
        raise ValueError("Invalid car ID.")
    if model_code is not None and (not isinstance(model_code, str) or not MODEL.fullmatch(model_code)):
        raise ValueError("Invalid model code.")
    sources, visited = {}, set()
    for label, root in (("Linked game", game), *other_games):
        if root and Path(root).absolute() not in visited:
            visited.add(Path(root).absolute())
            for path in _archives(root, cancel, model_code, fold=fold):
                sources.setdefault(path, label)
    candidates, evidence, contents, details = {}, [], set(), {}
    remaining = [model_archive.MAX_SCAN, 4 * 1024**3, 64]  # Expanded bytes, raw bytes, matching archives.
    multiple_roots = len({path.parent for path in sources}) > 1
    for path, label in sources.items():
        _check_cancel(cancel)
        try:
            stamp = _stamp(path)
            if not 0 < stamp[0] <= 2 * 1024**3:
                continue
            inspected = model_archive.model_evidence(path, car_id, cancel, remaining)
            if not inspected:
                continue
            clip, content = inspected
            asset = VehicleAsset(car_id, path.stem, str(path), path.name, *stamp[:2], clip)
            raw = archive_digest(asset, cancel)
            if _stamp(path) != stamp:
                continue
            name = f"{path.stem} [{label}]" if multiple_roots else path.stem
            if name in candidates:
                name = f"{path.stem} [{label}: {path.parent}]"
            candidates[name] = asset
            evidence.append((name, raw, stamp, os.path.normcase(str(path))))
            contents.add(content)
            suffix = re.search(r"_(\d{2})$", path.stem)
            model_year = str(year) if type(year) is int and 1880 <= year <= 2100 else (
                "model year code " + suffix[1] if suffix else "year unknown")
            details[name] = {"game": "FH6", "year": model_year, "source": label, "path": str(path)}
        except (InterruptedError, model_archive.ModelScanLimit):
            raise
        except (OSError, EOFError, ValueError, ET.ParseError, zipfile.BadZipFile, zlib.error, NotImplementedError):
            continue
    _check_cancel(cancel)
    remembered = _remembered(preference) if preference is not None else None
    if not candidates or (len(candidates) == 1 and not review and selection is None):
        if remembered:
            preference.unlink(missing_ok=True)
        if not candidates:
            raise ModelMissing("The linked source does not exactly match this FH6 model. Link the installation containing it."
                               if model_code is not None else "No exact archive for this car. Link the installation containing it.")
        return next(iter(candidates.values()))
    _check_cancel(cancel)
    revision = hashlib.sha256(json.dumps([_scope(game), car_id, evidence]).encode()).hexdigest()
    if remembered and remembered["revision"] != revision:
        preference.unlink(missing_ok=True)
        remembered = None
    if selection is not None:
        if selection[0] != revision or selection[1] not in candidates:
            raise ValueError("The model sources changed. Review the current choices again.")
        return candidates[selection[1]]
    if not review:
        if expected_hash:
            for code, checksum, *_ in evidence:
                if checksum == expected_hash:
                    return candidates[code]
        if remembered and isinstance(remembered["model"], str) and remembered["model"] in candidates:
            return candidates[remembered["model"]]
        if len(contents) == 1:
            return next(iter(candidates.values()))
    raise ModelChoiceRequired(candidates, revision, details)
