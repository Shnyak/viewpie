#!/usr/bin/python3
"""Atomically move legacy Viewpie data directories to WallVision paths.

Every path is preflighted before any mutation. Existing destination directories
are treated as an ambiguity and cause a clean failure; no user data is merged,
overwritten or deleted automatically. Legacy names remain absolute symlinks.
"""
import os
from pathlib import Path

PATHS = (
    (Path("/etc/viewpie"), Path("/etc/wallvision"), 0o755),
    (Path("/var/lib/viewpie"), Path("/var/lib/wallvision"), 0o755),
    (Path("/var/cache/viewpie-update"), Path("/var/cache/wallvision-update"), 0o700),
    (Path("/var/backups/viewpie"), Path("/var/backups/wallvision"), 0o700),
)


def _lexists(path):
    return os.path.lexists(path)


def _legacy_link_is_valid(legacy, canonical):
    target = os.readlink(legacy)
    resolved = Path(os.path.abspath(os.path.join(legacy.parent, target)))
    return resolved == canonical


def migrate_paths(paths=PATHS):
    """Move legacy directories and install compatibility symlinks, idempotently."""
    for legacy, canonical, _mode in paths:
        if _lexists(legacy) and legacy.is_symlink():
            if (not _legacy_link_is_valid(legacy, canonical)
                    or canonical.is_symlink() or not canonical.is_dir()):
                raise RuntimeError(f"unexpected legacy path symlink: {legacy}")
            continue
        if _lexists(legacy) and not legacy.is_dir():
            raise RuntimeError(f"legacy path is not a directory: {legacy}")
        if _lexists(canonical) and (canonical.is_symlink() or not canonical.is_dir()):
            raise RuntimeError(f"WallVision path is not a real directory: {canonical}")
        if _lexists(legacy) and _lexists(canonical):
            raise RuntimeError(
                f"both legacy and WallVision directories exist: {legacy} and {canonical}; "
                "resolve the two directories before retrying"
            )

    for legacy, canonical, mode in paths:
        if not _lexists(canonical):
            canonical.parent.mkdir(parents=True, exist_ok=True)
            if _lexists(legacy):
                os.replace(legacy, canonical)
            else:
                canonical.mkdir(mode=mode)
        if not _lexists(legacy):
            legacy.parent.mkdir(parents=True, exist_ok=True)
            os.symlink(str(canonical), str(legacy))


if __name__ == "__main__":
    migrate_paths()
