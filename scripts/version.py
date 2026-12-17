#!/usr/bin/env python3
"""Keep manifest.json, CHANGELOG.md and the release tag on one version.

    python scripts/version.py check [--tag vX.Y.Z]
    python scripts/version.py bump major|minor|patch
Run from the gear's root, or pass --root.
"""
import argparse
import datetime
import json
import re
import sys
from pathlib import Path

SEMVER = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
RELEASED = re.compile(r"^## \[(\d+\.\d+\.\d+)\]", re.M)
UNRELEASED = re.compile(r"^## \[Unreleased\][^\n]*\n", re.M | re.I)


def _manifest(root):
    path = root / "manifest.json"
    try:
        data = json.loads(path.read_text())
        version = data["version"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise SystemExit(f"manifest.json: cannot read version ({exc})")
    if not isinstance(version, str) or not SEMVER.fullmatch(version):
        raise SystemExit(f"manifest.json: version {version!r} is not X.Y.Z")
    return path, data, version


def check(root, tag=None):
    problems = []
    try:
        _, _, version = _manifest(root)
    except SystemExit as exc:
        return [str(exc.code)]
    if version == "0.0.0":
        problems.append("manifest.json: version is still 0.0.0")
    log = root / "CHANGELOG.md"
    if not log.is_file():
        problems.append("CHANGELOG.md: missing")
    else:
        top = RELEASED.search(log.read_text())
        if not top:
            problems.append("CHANGELOG.md: no released '## [X.Y.Z] - date' heading")
        elif top.group(1) != version:
            problems.append(f"CHANGELOG.md: top release {top.group(1)} != manifest {version}")
    if tag is not None and tag != f"v{version}":
        problems.append(f"tag {tag} != v{version}")
    return problems


def _retag(node, old, new):
    """Replace a trailing ':old' on every string (the image tag), in place."""
    items = node.items() if isinstance(node, dict) else enumerate(node) if isinstance(node, list) else ()
    for key, val in list(items):
        if isinstance(val, str) and val.endswith(f":{old}"):
            node[key] = val[: -len(old)] + new
        else:
            _retag(val, old, new)


def _sync_python_files(root, old, new):
    """pyproject.toml and uv.lock carry the same version; a test requires them to match the manifest."""
    pyproject = root / "pyproject.toml"
    if not pyproject.is_file():
        return
    text = pyproject.read_text()
    pyproject.write_text(re.sub(rf'^version = "{re.escape(old)}"', f'version = "{new}"', text, count=1, flags=re.M))
    name = re.search(r'^name = "([^"]+)"', text, re.M)
    lock = root / "uv.lock"
    if name and lock.is_file():
        pattern = rf'(name = "{re.escape(name.group(1))}"\nversion = ")' + re.escape(old) + '"'
        lock.write_text(re.sub(pattern, rf'\g<1>{new}"', lock.read_text(), count=1))


def bump(root, part):
    path, data, old = _manifest(root)
    log = root / "CHANGELOG.md"
    if not log.is_file():
        raise SystemExit("CHANGELOG.md: missing, copy CHANGELOG.md.template first")
    text = log.read_text()
    major, minor, patch = map(int, old.split("."))
    new = {"major": f"{major + 1}.0.0", "minor": f"{major}.{minor + 1}.0",
           "patch": f"{major}.{minor}.{patch + 1}"}[part]
    heading = f"## [{new}] - {datetime.date.today().isoformat()}\n"
    match = UNRELEASED.search(text)
    if not match:
        raise SystemExit("CHANGELOG.md: no '## [Unreleased]' heading")
    # Entries under Unreleased stay with the new release: heading goes right after it.
    log.write_text(text[: match.end()] + "\n" + heading + text[match.end():])
    _sync_python_files(root, old, new)
    data["version"] = new
    _retag(data, old, new)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    return new


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=Path.cwd())
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check").add_argument("--tag")
    sub.add_parser("bump").add_argument("part", choices=["major", "minor", "patch"])
    args = ap.parse_args(argv)
    if args.cmd == "bump":
        print(bump(args.root, args.part))
        return 0
    problems = check(args.root, args.tag)
    print("\n".join(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
