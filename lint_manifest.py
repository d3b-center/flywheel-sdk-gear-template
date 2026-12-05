"""Check manifest.json against the rules of the Flywheel gear specification that are broken most often.

Usage: python lint_manifest.py [path/to/manifest.json]    (exit code 1 when anything is wrong)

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


def _lint_fields(manifest: dict) -> list:
    errs = [f"missing key: {key}" for key in REQUIRED_KEYS if key not in manifest]
    if not re.fullmatch(r"[a-z0-9-]{1,100}", manifest.get("name", "")):
        errs.append("name must match ^[a-z0-9-]+$ (max 100)")
    errs += [
        f"{key} longer than 100 chars"
        for key in ("label", "author", "version", "maintainer")
        if len(manifest.get(key, "")) > 100
    ]
    if len(manifest.get("description", "")) > 5000:
        errs.append("description longer than 5000 chars")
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


if __name__ == "__main__":
    with open(sys.argv[1] if len(sys.argv) > 1 else "manifest.json") as handle:
        problems = lint(json.load(handle))
    print("\n".join(problems) or "manifest OK")
    sys.exit(bool(problems))
