"""Fail when a gear repository tracks imaging data, archives, run-time config or a Flywheel API key.

Run from the root of a gear repository: `python check_tracked_files.py`. Reads `git ls-files`, prints one line per hit
(path and rule, never the matched text) and exits 1 on any hit.

Opt out: list path globs, one per line (`#` comments), in `.tracked-files-allow` at the repo root; a line containing
`# keyguard: allow` is not scanned for keys.
"""

import fnmatch
import os
import re
import subprocess
import sys
from pathlib import PurePosixPath

ALLOW_FILE = ".tracked-files-allow"
MARKER = "# keyguard: allow"
TIFF_MAX_BYTES = 1_000_000
# shortcut: larger text files are skipped by the key scan, raise the cap if a key hides in a big file
SCAN_MAX_BYTES = 5_000_000

IMAGING = (
    ".dcm",
    ".dicom",
    ".ima",
    ".nii",
    ".nii.gz",
    ".mgz",
    ".mgh",
    ".mha",
    ".mhd",
    ".nrrd",
    ".nhdr",
    ".svs",
    ".ndpi",
    ".scn",
    ".mrxs",
)
ARCHIVES = (".zip", ".tar", ".tgz", ".gz", ".bz2", ".xz", ".7z", ".rar")
TIFF = (".tif", ".tiff")

# The SDK documents a key as `<site>.<domain>:<token>`, e.g. `flywheel.Client("chop.flywheel.io:...")`; self-hosted
# sites may add a port. The token must mix letters and digits so that `module.attr:some_long_identifier` does not match.
KEY = re.compile(
    rb"(?<![\w./-])[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,10}(?::\d{1,5})?:"
    rb"(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{20,}(?![\w-])"
)


def tracked() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], check=True, capture_output=True
    ).stdout
    return [p for p in out.decode().split("\0") if p]


def allowed_globs() -> list[str]:
    try:
        with open(ALLOW_FILE) as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return []
    return [s for line in lines if (s := line.strip()) and not s.startswith("#")]


def name_rule(path: str, size: int) -> str | None:
    name = PurePosixPath(path).name.lower()
    if name.endswith(IMAGING):
        return "imaging data"
    if name.endswith(TIFF) and size > TIFF_MAX_BYTES:
        return "imaging data (tif over 1 MB)"
    if name.endswith(ARCHIVES):
        return "archive"
    if (
        path == "config.json"
        or name == ".env"
        or name.endswith(".pem")
        or name.startswith("id_rsa")
    ):
        return "run-time config or private key"
    return None


def has_key(path: str) -> bool:
    with open(path, "rb") as f:
        data = f.read()
    if b"\0" in data[:8192]:  # binary: judged by name only
        return False
    return any(MARKER.encode() not in ln and KEY.search(ln) for ln in data.splitlines())


def check() -> list[str]:
    allow = allowed_globs()
    hits = []
    for path in tracked():
        if any(fnmatch.fnmatch(path, g) for g in allow):
            continue
        try:
            size = os.path.getsize(path)
        except OSError:  # tracked but deleted: nothing to read
            continue
        if rule := name_rule(path, size):
            hits.append(f"{path}: {rule}")
        elif size <= SCAN_MAX_BYTES and has_key(path):
            hits.append(f"{path}: Flywheel API key")
    return hits


if __name__ == "__main__":
    found = check()
    if found:
        print("\n".join(found))
        print(
            f"{len(found)} tracked file(s) must go; untrack them, or list a fixture in {ALLOW_FILE}",
            file=sys.stderr,
        )
    sys.exit(1 if found else 0)
