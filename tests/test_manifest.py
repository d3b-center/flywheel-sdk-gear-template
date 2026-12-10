"""The shipped manifest follows the specification, and the lint catches the mistakes it exists for."""

import json
import tomllib
from pathlib import Path

from lint_manifest import lint

ROOT = Path(__file__).parent.parent
MANIFEST = json.loads((ROOT / "manifest.json").read_text())


def test_shipped_manifest_passes():
    assert lint(MANIFEST) == []


def test_pyproject_and_manifest_agree_on_the_version():
    """The version lives in two files; the gear is uploaded from one and built from the other."""
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    assert pyproject["project"]["version"] == MANIFEST["version"]


def test_lint_names_each_mistake():
    broken = {
        **MANIFEST,
        "name": "has spaces",
        "url": "link to the repo",
        "version": "0.0.1",
    }
    errors = lint(broken)
    assert len(errors) == 3
    assert any("name must match" in e for e in errors)
    assert any(e.startswith("url must be") for e in errors)
    assert any("image tag != version" in e for e in errors)
