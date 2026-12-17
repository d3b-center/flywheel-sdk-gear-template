import importlib.util
import json
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "version_script", Path(__file__).parent.parent / "scripts" / "version.py")
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

LOG = "# Changelog\n\n## [Unreleased]\n\n- thing\n\n## [1.2.3] - 2026-01-01\n"


def make(tmp_path, version="1.2.3", log=LOG):
    manifest = {"name": "g", "version": version,
                "custom": {"gear-builder": {"image": f"reg/g:{version}"}}}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if log is not None:
        (tmp_path / "CHANGELOG.md").write_text(log)
    return tmp_path


def test_valid(tmp_path):
    assert v.check(make(tmp_path), "v1.2.3") == []


def test_mismatches(tmp_path):
    root = make(tmp_path, version="1.2.4")
    problems = v.check(root, "v1.2.3")
    assert len(problems) == 2 and "1.2.3 != manifest 1.2.4" in problems[0] and "tag" in problems[1]


def test_zero_and_bad_semver(tmp_path):
    assert any("0.0.0" in p for p in v.check(make(tmp_path, "0.0.0")))
    assert v.check(make(tmp_path, "1.2")) != []


def test_no_changelog(tmp_path):
    assert v.check(make(tmp_path, log=None)) == ["CHANGELOG.md: missing"]
    with pytest.raises(SystemExit):
        v.bump(tmp_path, "patch")
    assert json.loads((tmp_path / "manifest.json").read_text())["version"] == "1.2.3"


@pytest.mark.parametrize("part,new", [("major", "2.0.0"), ("minor", "1.3.0"), ("patch", "1.2.4")])
def test_bump(tmp_path, part, new):
    root = make(tmp_path)
    before = (root / "manifest.json").read_text()
    assert v.bump(root, part) == new
    after = (root / "manifest.json").read_text()
    assert after == before.replace("1.2.3", new)  # same formatting, version and image tag only
    assert v.check(root, f"v{new}") == []
    log = (root / "CHANGELOG.md").read_text()
    assert log.index("[Unreleased]") < log.index(f"[{new}]") < log.index("[1.2.3]")


def test_bump_keeps_pyproject_and_lock_in_step(tmp_path):
    root = make(tmp_path)
    (root / "pyproject.toml").write_text('[project]\nname = "gear-functions"\nversion = "1.2.3"\n')
    (root / "uv.lock").write_text('[[package]]\nname = "x"\nversion = "1.2.3"\n\n'
                                  '[[package]]\nname = "gear-functions"\nversion = "1.2.3"\n')
    v.bump(root, "minor")
    assert 'version = "1.3.0"' in (root / "pyproject.toml").read_text()
    assert (root / "uv.lock").read_text().count('version = "1.3.0"') == 1
    assert (root / "uv.lock").read_text().count('version = "1.2.3"') == 1
