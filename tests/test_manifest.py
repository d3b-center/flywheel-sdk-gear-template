"""The shipped manifest follows the specification, and the lint catches the mistakes it exists for."""

import json
import tomllib
from pathlib import Path

import pytest

from lint_manifest import check_file, lint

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


def _write(tmp_path, manifest):
    path = tmp_path / "manifest.json"
    path.write_text(manifest if isinstance(manifest, str) else json.dumps(manifest))
    return str(path)


GEAR = {
    "name": "d3b-x",
    "version": "1.2.3",
    "label": "X",
    "author": "A",
    "license": "MIT",
    "source": "https://github.com/d3b-center/fw-x",
    "url": "https://example.org",
    "custom": {"flywheel": {"suite": "D3b"}},
}


def test_required_accepts_a_complete_manifest(tmp_path):
    assert check_file(_write(tmp_path, GEAR), required_only=True) == []


def test_required_rejects_unparsable_json(tmp_path):
    bad = json.dumps(GEAR, indent=1).replace('",\n "label"', '"\n "label"')
    (error,) = check_file(_write(tmp_path, bad), required_only=True)
    assert "not valid JSON" in error and "line 4" in error


def test_required_rejects_a_missing_manifest(tmp_path):
    (error,) = check_file(str(tmp_path / "manifest.json"), required_only=True)
    assert "cannot read" in error


@pytest.mark.parametrize(
    "key", ["name", "version", "label", "author", "license", "source", "url"]
)
@pytest.mark.parametrize("how", ["missing", "empty"])
def test_required_names_each_missing_field(tmp_path, key, how):
    manifest = {k: v for k, v in GEAR.items() if k != key}
    if how == "empty":
        manifest[key] = ""
    assert check_file(_write(tmp_path, manifest), required_only=True) == [
        f"missing or empty key: {key}"
    ]


@pytest.mark.parametrize("custom", [{}, {"flywheel": {}}, {"flywheel": {"suite": ""}}])
def test_required_rejects_a_missing_suite(tmp_path, custom):
    manifest = {**GEAR, "custom": custom}
    assert check_file(_write(tmp_path, manifest), required_only=True) == [
        "missing or empty key: custom.flywheel.suite"
    ]


def test_required_rejects_version_zero(tmp_path):
    manifest = {**GEAR, "version": "0.0.0"}
    assert check_file(_write(tmp_path, manifest), required_only=True) == [
        "version must not be 0.0.0"
    ]
