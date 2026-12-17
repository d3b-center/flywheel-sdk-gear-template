"""Check manifest.json against the rules of the Flywheel gear specification that are broken most often.

Usage: python lint_manifest.py [--required] [path/to/manifest.json]    (exit code 1 when anything is wrong)

`--required` checks only what every gear repo must ship to be uploadable: a manifest.json that parses, with a valid name,
version (not 0.0.0), label, description, author, license, source, url, config, inputs and custom.flywheel.suite. The
reusable workflow manifest-check.yml runs it.

`flyw gear --validate manifest.json` runs the platform's own validator; run both before every build.
"""

import json
import re
import sys

REQUIRED_KEYS = (
    "name",
    "label",
    "description",
    "version",
    "author",
    "license",
    "url",
    "source",
    "config",
    "inputs",
)
CONFIG_TYPES = ("string", "integer", "number", "boolean", "array")
INPUT_BASES = ("file", "api-key", "context")
CATEGORIES = ("analysis", "converter", "utility", "classifier", "qa")


# maximum lengths from the platform's manifest schema
MAX_LENGTHS = {
    "label": 100,
    "author": 100,
    "version": 100,
    "maintainer": 100,
    "description": 5000,
}


def _problem(value, label: str):
    """Return the message for a required string value that is absent, blank or not a string, else None."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return f"{label} is missing or empty"
    if not isinstance(value, str):
        return f"{label} must be a string"
    return None


def _object_problem(value, label: str):
    """Return the message for a required object that is absent or not an object, else None; {} is valid."""
    if value is None:
        return f"{label} is missing"
    if not isinstance(value, dict):
        return f"{label} must be an object"
    return None


def _name_problem(name):
    """Return the message when a string name breaks the schema pattern, else None."""
    if not re.fullmatch(r"[a-z0-9-]{1,100}", name):
        return "name must match ^[a-z0-9-]+$ (max 100)"
    return None


def _length_problems(manifest: dict) -> list:
    return [
        f"{key} longer than {limit} chars"
        for key, limit in MAX_LENGTHS.items()
        if isinstance(manifest.get(key), str) and len(manifest[key]) > limit
    ]


def lint_required(manifest: dict) -> list:
    """Return one message per upload requirement the manifest breaks (a subset of what lint() checks)."""
    errs = []
    for key in REQUIRED_KEYS:
        # the platform schema requires config and inputs, but {} is valid for both
        if key in ("config", "inputs"):
            problem = _object_problem(manifest.get(key), key)
        else:
            problem = _problem(manifest.get(key), key)
        if problem:
            errs.append(problem)
    node = manifest
    for level in ("custom", "flywheel", "suite"):
        node = node.get(level) if isinstance(node, dict) else None
    if problem := _problem(node, "custom.flywheel.suite"):
        errs.append(problem)
    name = manifest.get("name")
    if isinstance(name, str) and name.strip() and (problem := _name_problem(name)):
        errs.append(problem)
    errs += _length_problems(manifest)
    version = manifest.get("version")
    # a bare placeholder only: 0.0.0-rc1 is a real prerelease
    if isinstance(version, str) and version.strip().removeprefix("v") == "0.0.0":
        errs.append("version must not be 0.0.0")
    return errs


def check_file(path: str, required_only: bool = False) -> list:
    """Load the manifest at path and return its problems, each prefixed with the path.

    An unreadable or unparsable file is a problem too.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            manifest = json.load(handle)
    except OSError as err:
        return [f"{path}: cannot read: {err.strerror}"]
    except json.JSONDecodeError as err:
        return [f"{path}: not valid JSON: {err}"]
    except UnicodeDecodeError as err:
        return [f"{path}: not valid UTF-8 text: {err}"]
    except ValueError as err:  # e.g. an integer with more than 4300 digits
        return [f"{path}: not valid JSON: {err}"]
    except RecursionError:
        return [f"{path}: not valid JSON: nested too deeply"]
    if not isinstance(manifest, dict):
        return [f"{path}: top level must be a JSON object"]
    return [
        f"{path}: {m}" for m in (lint_required if required_only else lint)(manifest)
    ]


def _lint_fields(manifest: dict) -> list:
    errs = [f"missing key: {key}" for key in REQUIRED_KEYS if key not in manifest]
    if message := _name_problem(manifest.get("name", "")):
        errs.append(message)
    errs += _length_problems(manifest)
    # the spec allows any URI or ""
    errs += [
        f"{key} must be a URL or an empty string"
        for key in ("url", "source")
        if manifest.get(key) and not re.fullmatch(r"https?://\S+", manifest[key])
    ]
    return errs


def _lint_config(manifest: dict) -> list:
    errs = []
    for name, option in manifest.get("config", {}).items():
        if option.get("type") not in CONFIG_TYPES:
            errs.append(f"config.{name}: bad type")
        if "description" not in option:
            errs.append(f"config.{name}: no description")
        if "default" in option and option.get("optional"):
            errs.append(f"config.{name}: default and optional are exclusive")
        if option.get("type") in ("integer", "number", "boolean") and isinstance(
            option.get("default"), str
        ):
            errs.append(
                f"config.{name}: default is a string but type is {option['type']}"
            )
    return errs


def _lint_inputs(manifest: dict) -> list:
    errs = []
    for name, item in manifest.get("inputs", {}).items():
        if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
            errs.append(f"inputs.{name}: key must match ^[A-Za-z0-9_-]+$")
        if item.get("base") not in INPUT_BASES:
            errs.append(f"inputs.{name}: bad base")
    return errs


def _lint_build(manifest: dict) -> list:
    errs = []
    if not all(
        isinstance(value, str) for value in manifest.get("environment", {}).values()
    ):
        errs.append("environment values must be strings")
    builder = manifest.get("custom", {}).get("gear-builder", {})
    if not builder.get("image", "").endswith(":" + manifest.get("version", "?")):
        errs.append("gear-builder.image tag != version")
    if builder.get("category") not in CATEGORIES:
        errs.append("bad gear-builder.category")
    return errs


def lint(manifest: dict) -> list:
    """Return one message per rule the manifest breaks."""
    return (
        _lint_fields(manifest)
        + _lint_config(manifest)
        + _lint_inputs(manifest)
        + _lint_build(manifest)
    )


def main(argv: list) -> int:
    args = [arg for arg in argv if arg != "--required"]
    problems = check_file(
        args[0] if args else "manifest.json", required_only="--required" in argv
    )
    print("\n".join(problems) or "manifest OK")
    return int(bool(problems))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
