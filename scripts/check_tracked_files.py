"""Fail when a gear repository tracks imaging data, archives, run-time config or a Flywheel API key.

Run from the root of a gear repository: `python check_tracked_files.py`. Reads `git ls-files`, prints one line per hit
(path and rule, never the matched text) and exits 1 on any hit.

Opt out: list path globs, one per line (`#` comments), in `.tracked-files-allow` at the repo root (a glob that matches
every path is rejected, exit 2); a line ending in `# keyguard: allow` is not scanned for keys.
"""

import fnmatch
import os
import re
import stat
import subprocess
import sys
from pathlib import PurePosixPath

ALLOW_FILE = ".tracked-files-allow"
MARKER = re.compile(rb"#\s*keyguard: allow\s*$")
TIFF_MAX_BYTES = 1_000_000
SCAN_MAX_BYTES = 5_000_000  # a larger file is reported rather than skipped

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
# sites may add a port and the SDK's `__force_insecure` segment (`host:port:__force_insecure:<key>`), and deployments often prefix the host (`FW_chop.flywheel.io:...`). On a `.flywheel.io` host any
# 20+ character token is a key. On any other host the token must mix letters and digits, so that
# `module.attr:some_long_identifier` does not match. Bare-IP and `localhost` hosts are not detected.
_HOST = rb"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*"
_TOKEN = rb"[A-Za-z0-9_-]{20,}"
KEY = re.compile(
    rb"(?<![\w./-])(?:"
    + _HOST
    + rb"\.(?i:flywheel\.io)(?::\d{1,5})?(?::__force_insecure)?:"
    + _TOKEN
    + rb"|"
    + _HOST
    + rb"\.[A-Za-z]{2,10}(?::\d{1,5})?(?::__force_insecure)?:(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])"
    + _TOKEN
    + rb")(?![\w-])"
)


# An allowlist entry matching all of these would switch every rule off.
PROBES = ("abc", "012", "a.b", "a/b", "a/b/c.d", ".hidden", "config.json", "a.dcm")


def tracked() -> list[str]:
    out = subprocess.run(
        ["git", "ls-files", "-z"], check=True, capture_output=True
    ).stdout
    return [p for p in out.decode(errors="surrogateescape").split("\0") if p]


def allowed_globs() -> list[str]:
    try:
        with open(ALLOW_FILE, errors="replace") as f:
            lines = f.read().splitlines()
    except FileNotFoundError:
        return []
    globs = [s for line in lines if (s := line.strip()) and not s.startswith("#")]
    for g in globs:
        if all(fnmatch.fnmatch(p, g) for p in PROBES):
            print(
                f"{ALLOW_FILE}: entry {g!a} matches every path; list the paths to skip",
                file=sys.stderr,
            )
            sys.exit(2)
    return globs


def name_rule(path: str, size: int) -> str | None:
    name = PurePosixPath(path).name.lower()
    if name.endswith(IMAGING):
        return "imaging data"
    if name.endswith(TIFF) and size > TIFF_MAX_BYTES:
        return "imaging data (tif over 1 MB)"
    if name.endswith(ARCHIVES):
        return "archive"
    if (
        path.lower() == "config.json"
        or name == ".env"
        or name.endswith(".pem")
        or name.startswith("id_rsa")
    ):
        return "run-time config or private key"
    return None


def has_key(data: bytes) -> bool:
    return any(not MARKER.search(ln) and KEY.search(ln) for ln in data.splitlines())


def check() -> list[str]:
    allow = allowed_globs()
    hits = []
    for path in tracked():
        if any(fnmatch.fnmatch(path, g) for g in allow):
            continue
        try:
            st = os.lstat(path)
        except OSError:  # deleted from disk: the name rules still apply
            rule, scan = name_rule(path, 0), False
        else:
            rule, scan = name_rule(path, st.st_size), stat.S_ISREG(st.st_mode)
        shown = ascii(path)[
            1:-1
        ]  # one line per hit even for odd bytes or a newline in the name
        if rule:
            hits.append(f"{shown}: {rule}")
        elif scan and st.st_size > SCAN_MAX_BYTES:
            hits.append(f"{shown}: not scanned (over 5 MB)")
        elif scan:
            try:
                with open(path, "rb") as f:
                    data = f.read()
            except OSError:
                hits.append(f"{shown}: unreadable")
                continue
            if has_key(data):
                hits.append(f"{shown}: Flywheel API key")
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
