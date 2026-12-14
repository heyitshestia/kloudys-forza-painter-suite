"""Discover owned FH5 vinyl identities, without using scan caches or backup paths."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Callable, Iterable

from .fh5_offline import FH5_PACKAGE, FH5WgsTarget, inspect_fh5_wgs_target
from .forza_source_decoder import DecodeError
from .steam_offline import APP_IDS, HEADER_NAME, SteamVinylTarget, inspect_steam_target
from .xbox_wgs import WGS_SLOT_PATTERN, WgsFormatError, read_wgs_index


Destination = SteamVinylTarget | FH5WgsTarget
SAVE_ONE = "Save one small, unpublished vinyl of your own in FH5, let it finish saving, then retry."


def _accounts(roots: Iterable[Path], store: str) -> list[Path]:
    found = set()
    for root in roots:
        if store == "steam":
            if (len(root.parents) < 3 or root.name.casefold() != "remote" or root.parent.name != APP_IDS["fh5"]
                    or root.parents[2].name.casefold() != "userdata"):
                continue
        elif (len(root.parents) < 2 or root.name.casefold() != "wgs" or root.parent.name.casefold() != "systemappdata"
              or root.parents[1].name.casefold() != FH5_PACKAGE.casefold()):
            continue
        for path in root.iterdir():
            if not (re.fullmatch(r"[0-9]{1,20}", path.name) if store == "steam"
                    else WGS_SLOT_PATTERN.fullmatch(path.name)):
                continue
            if not path.is_dir():
                continue
            if any(p.is_symlink() or p.is_junction() for p in (path, *path.parents)):
                raise ValueError("FH5 save accounts in linked folders cannot be verified.")
            if store == "steam" or (path / "containers.index").is_file():
                found.add(path)
    return sorted(found)


def _candidates(account: Path, store: str) -> Iterable[Path]:
    if store == "steam":
        # Native names sort by timestamp. Never choose between accounts by recency.
        return sorted((p for p in account.iterdir() if HEADER_NAME.fullmatch(p.name)), reverse=True)
    index = read_wgs_index(account)
    return (account / entry.directory_name / f"container.{entry.sequence}"
            for entry in sorted(index.folders, key=lambda e: e.modified_filetime, reverse=True)
            if entry.flags == 1 and entry.name.casefold().startswith("layergroup_"))


def discover_destinations(
    roots: Iterable[Path], store: str, check_cancel: Callable[[], None],
) -> tuple[list[Destination], int]:
    """Return one verified identity per eligible profile and the total profile count."""
    if store not in ("steam", "wgs"):
        raise ValueError("Unsupported FH5 destination")
    accounts = _accounts(roots, store)
    label = "Steam" if store == "steam" else "Xbox"
    if not accounts:
        raise ValueError(f"No FH5 {label} save account found. Check the selected store. " + SAVE_ONE)
    targets = []
    invalid_indexes = 0
    for account in accounts:
        check_cancel()
        try:
            candidates = _candidates(account, store)
        except WgsFormatError:
            # Still count this profile so another account isn't silently selected.
            invalid_indexes += 1
            continue
        for candidate in candidates:
            check_cancel()
            try:
                target = (inspect_steam_target(candidate, "fh5") if store == "steam"
                          else inspect_fh5_wgs_target(candidate))
            except (ValueError, DecodeError, FileNotFoundError):
                # Foreign, locked, malformed or incomplete groups cannot supply identity.
                continue
            targets.append(target)
            break
    if invalid_indexes == len(accounts):
        raise ValueError("FH5 Xbox save index is unreadable. Let the game finish saving and syncing, then retry.")
    if not targets:
        raise ValueError(f"No verified personal vinyl found in FH5 {label}. " + SAVE_ONE)
    return targets, len(accounts)


def destination_label(target: Destination) -> str:
    if isinstance(target, SteamVinylTarget):
        source = f"Steam {target.account.parents[2].name} ({target.account.drive})"
    else:
        source = "Xbox " + target.group.slot_path.name[-8:]
    return f"{target.header.creator} / {source} / account ending {str(target.header.creator_id)[-6:]}"
