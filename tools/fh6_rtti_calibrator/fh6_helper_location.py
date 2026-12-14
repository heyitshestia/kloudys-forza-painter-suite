"""Metadata-only lookup of the standard helper state. Presence is not authentication."""
from __future__ import annotations

import os
import stat
from pathlib import Path


def standard_state_path():
    local = Path(os.environ.get("LOCALAPPDATA", ""))
    if (not local.is_absolute() or local.drive.startswith("\\\\")
            or os.environ.get("KFPS_RTTI_RELAY_STATE_DIR", "").strip()):
        return None
    return local / "KFPS" / "fh6-rtti-calibrator" / "relay-state.dat"


def enrollment_marker():
    path = standard_state_path()
    if path is None:
        return "unverified"
    try:
        for component in (path.parent.parent, path.parent, path):
            info = component.lstat()
            check = stat.S_ISREG if component == path else stat.S_ISDIR
            if not check(info.st_mode) or info.st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                return "unverified"
    except FileNotFoundError:
        return "missing"
    except OSError:
        return "unverified"
    return "present"
