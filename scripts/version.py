#!/usr/bin/env python3
"""Keep manifest.json, pyproject.toml, uv.lock, CHANGELOG.md and the release tag on one version.

    python scripts/version.py check [--tag vX.Y.Z] [--root DIR]
    python scripts/version.py bump major|minor|patch [--root DIR]
Run from the gear's root, or pass --root after the subcommand.
"""

import argparse
import datetime
import json
import os
import re
import sys
import tomllib
from pathlib import Path

SEMVER = re.compile(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)")
RELEASED = re.compile(r"^## \[(\d+\.\d+\.\d+)\]", re.MULTILINE)
UNRELEASED = re.compile(
    r"^## \[Unreleased\][^\n]*(?:\n|\Z)", re.MULTILINE | re.IGNORECASE
)


class VersionError(Exception):
    pass


def _read(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return fh.read()


def _write(path, text):
    """Replace path in one step: write a temp file next to it, then rename it over the target."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        with open(tmp, "w", encoding="utf-8", newline="") as fh:
            fh.write(text)
        os.chmod(
            tmp, os.stat(path).st_mode & 0o7777
        )  # keep the target's mode (e.g. 0755)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def _manifest(root):
    try:
        text = _read(root / "manifest.json")
        data = json.loads(text)
        version = data["version"]
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise VersionError(f"manifest.json: cannot read version ({exc})")
    if not isinstance(version, str) or not SEMVER.fullmatch(version):
        raise VersionError(f"manifest.json: version {version!r} is not X.Y.Z")
    return text, data, version


MISSING_IMAGE = "manifest.json: custom.gear-builder.image is missing"


def _image(data):
    image = data.get("custom", {}).get("gear-builder", {}).get("image")
    return image if isinstance(image, str) else None


def _norm(name):
    """PEP 503 normalised name, as uv.lock stores it."""
    return re.sub(r"[-_.]+", "-", name).lower()


def _pyproject_name(root):
    return tomllib.loads(_read(root / "pyproject.toml")).get("project", {}).get("name")


def check(root, tag=None):
    try:
        _, data, version = _manifest(root)
    except VersionError as exc:
        return [str(exc)]
    problems = []
    if version == "0.0.0":
        problems.append("manifest.json: version is still 0.0.0")
    image = _image(data)
    if image is None:
        problems.append(MISSING_IMAGE)
    elif image.rpartition(":")[2] != version:
        problems.append(f"manifest.json: image {image!r} does not end in :{version}")
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        project = tomllib.loads(_read(pyproject)).get("project", {})
        if project.get("version") != version:
            problems.append(
                f"pyproject.toml: version {project.get('version')!r} != manifest {version}"
            )
        lock = root / "uv.lock"
        if lock.is_file():
            entries = [
                p
                for p in tomllib.loads(_read(lock)).get("package", [])
                if _norm(p.get("name", "")) == _norm(project.get("name", ""))
            ]
            if not entries or entries[0].get("version") != version:
                found = entries[0].get("version") if entries else None
                problems.append(
                    f"uv.lock: version of {project.get('name')} is {found!r}, manifest {version}"
                )
    log = root / "CHANGELOG.md"
    if not log.is_file():
        problems.append("CHANGELOG.md: missing")
    else:
        top = RELEASED.search(_read(log))
        if not top:
            problems.append("CHANGELOG.md: no released '## [X.Y.Z] - date' heading")
        elif top.group(1) != version:
            problems.append(
                f"CHANGELOG.md: top release {top.group(1)} != manifest {version}"
            )
    if tag is not None and tag != f"v{version}":
        problems.append(f"tag {tag} != v{version}")
    return problems


def _sub(pattern, repl, text, what):
    new, count = re.subn(pattern, repl, text, count=1, flags=re.MULTILINE)
    if count != 1:
        raise VersionError(
            f"{what}: no version to rewrite found (is it already out of step?)"
        )
    return new


def _manifest_text(text, data, old, new):
    indent = re.match(r"\s*\{\s*\n([ \t]*)\"", text)
    top = indent.group(1) if indent else ""
    out = _sub(
        rf'^({top}"version"\s*:\s*")' + re.escape(old) + '"',
        rf'\g<1>{new}"',
        text,
        "manifest.json",
    )
    image = _image(data)
    if image is None:
        raise VersionError(MISSING_IMAGE)
    if image.rpartition(":")[2] != old:
        raise VersionError(f"manifest.json: image {image!r} does not end in :{old}")
    start = re.search(r'"gear-builder"\s*:\s*\{', out).end()
    tail = _sub(
        r'^(\s*"image"\s*:\s*"[^"]*:)' + re.escape(old) + '"',
        rf'\g<1>{new}"',
        out[start:],
        "manifest.json image",
    )
    out = out[:start] + tail
    return out


def _pyproject_text(text, old, new):
    project = re.search(r"^\[project\]", text, re.MULTILINE)
    if not project:
        raise VersionError("pyproject.toml: no [project] table")
    end = re.search(r"^\[", text[project.end() :], re.MULTILINE)
    stop = project.end() + end.start() if end else len(text)
    body = _sub(
        rf'^(version\s*=\s*)(["\']){re.escape(old)}\2',
        rf"\g<1>\g<2>{new}\g<2>",
        text[project.end() : stop],
        "pyproject.toml",
    )
    return text[: project.end()] + body + text[stop:]


def _lock_text(text, name, old, new):
    pattern = re.compile(
        r'^name = "([^"]+)"\r?\nversion = "' + re.escape(old) + '"', re.MULTILINE
    )
    for match in pattern.finditer(text):
        if _norm(match.group(1)) == _norm(name):
            start = match.end() - len(old) - 1
            return text[:start] + new + text[match.end() - 1 :]
    raise VersionError(
        "uv.lock: no version to rewrite found (is it already out of step?)"
    )


def _changelog_text(text, new):
    if re.search(rf"^## \[{re.escape(new)}\]", text, re.MULTILINE):
        raise VersionError(f"CHANGELOG.md: heading for {new} already exists")
    match = UNRELEASED.search(text)
    if not match:
        raise VersionError("CHANGELOG.md: no '## [Unreleased]' heading")
    eol = "\r\n" if "\r\n" in text else "\n"
    head = text[: match.end()]
    if not head.endswith("\n"):
        head += eol
    date = datetime.datetime.now(datetime.UTC).date().isoformat()
    # Entries under Unreleased stay with the new release: the heading goes right after Unreleased.
    return head + eol + f"## [{new}] - {date}{eol}" + text[match.end() :]


def bump(root, part):
    manifest_text, data, old = _manifest(root)
    major, minor, patch = map(int, old.split("."))
    new = {
        "major": f"{major + 1}.0.0",
        "minor": f"{major}.{minor + 1}.0",
        "patch": f"{major}.{minor}.{patch + 1}",
    }[part]
    log = root / "CHANGELOG.md"
    if not log.is_file():
        raise VersionError("CHANGELOG.md: missing, copy CHANGELOG.md.template first")
    log_text = _read(log)
    top = RELEASED.search(log_text)
    if top and top.group(1) != old:
        raise VersionError(
            f"CHANGELOG.md: top release {top.group(1)} != manifest {old}; fix them first"
        )
    # Compute every new text first; write only when all of them succeeded.
    changes = {
        root / "manifest.json": (
            manifest_text,
            _manifest_text(manifest_text, data, old, new),
        )
    }
    changes[log] = (log_text, _changelog_text(log_text, new))
    pyproject = root / "pyproject.toml"
    if pyproject.is_file():
        text = _read(pyproject)
        changes[pyproject] = (text, _pyproject_text(text, old, new))
        lock = root / "uv.lock"
        if lock.is_file():
            text = _read(lock)
            changes[lock] = (text, _lock_text(text, _pyproject_name(root), old, new))
    written = []
    try:
        for path, (_, text) in changes.items():
            _write(path, text)
            written.append(path)
    except OSError as exc:
        report = []
        for path in written:
            try:
                _write(path, changes[path][0])
                report.append(f"{path.name}: restored")
            except OSError as restore_exc:
                report.append(f"{path.name}: NOT restored ({restore_exc})")
        message = f"{exc}; files already written: " + "; ".join(report)
        if any("NOT restored" in line for line in report):
            message += ". `git checkout -- <files>` brings back the ones not restored if they were committed"
        raise VersionError(message)
    return new


def main(argv=None):
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--root", type=Path, default=Path.cwd())
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check", parents=[common]).add_argument("--tag")
    sub.add_parser("bump", parents=[common]).add_argument(
        "part", choices=["major", "minor", "patch"]
    )
    args = ap.parse_args(argv)
    try:
        if args.cmd == "bump":
            print(bump(args.root, args.part))
            return 0
        problems = check(args.root, args.tag)
    except VersionError as exc:
        print(exc, file=sys.stderr)
        return 1
    if problems:
        print("\n".join(problems))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
