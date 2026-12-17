import importlib.util
import json
import os
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location(
    "version_script", Path(__file__).parent.parent / "scripts" / "version.py"
)
v = importlib.util.module_from_spec(spec)
spec.loader.exec_module(v)

LOG = "# Changelog\n\n## [Unreleased]\n\n- thing\n\n## [1.2.3] - 2026-01-01\n"
PYPROJECT = '[project]\nname = "gear-functions"\nversion = "1.2.3"\n'
LOCK = '[[package]]\nname = "x"\nversion = "1.2.3"\n\n[[package]]\nname = "gear-functions"\nversion = "1.2.3"\n'


def make(tmp_path, version="1.2.3", log=LOG, extra=False):
    manifest = {
        "name": "g",
        "version": version,
        "custom": {"gear-builder": {"image": f"reg/g:{version}"}},
    }
    (tmp_path / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")
    if log is not None:
        (tmp_path / "CHANGELOG.md").write_text(log)
    if extra:
        (tmp_path / "pyproject.toml").write_text(PYPROJECT.replace("1.2.3", version))
        (tmp_path / "uv.lock").write_text(LOCK.replace("1.2.3", version))
    return tmp_path


def snapshot(root):
    return {p.name: p.read_bytes() for p in root.iterdir()}


def test_valid(tmp_path):
    assert v.check(make(tmp_path, extra=True), "v1.2.3") == []


def test_mismatches(tmp_path):
    problems = v.check(make(tmp_path, version="1.2.4"), "v1.2.3")
    assert (
        len(problems) == 2
        and "1.2.3 != manifest 1.2.4" in problems[0]
        and "tag" in problems[1]
    )


def test_zero_and_bad_semver(tmp_path):
    assert any("0.0.0" in p for p in v.check(make(tmp_path, "0.0.0")))
    assert v.check(make(tmp_path, "1.2")) != []


def test_no_changelog(tmp_path):
    assert v.check(make(tmp_path, log=None)) == ["CHANGELOG.md: missing"]
    before = snapshot(tmp_path)
    with pytest.raises(v.VersionError):
        v.bump(tmp_path, "patch")
    assert snapshot(tmp_path) == before


@pytest.mark.parametrize(
    "part,new", [("major", "2.0.0"), ("minor", "1.3.0"), ("patch", "1.2.4")]
)
def test_bump(tmp_path, part, new):
    root = make(tmp_path, extra=True)
    before = (root / "manifest.json").read_text()
    assert v.bump(root, part) == new
    assert (root / "manifest.json").read_text() == before.replace(
        "1.2.3", new
    )  # formatting kept, image tag moved
    assert v.check(root, f"v{new}") == []
    log = (root / "CHANGELOG.md").read_text()
    assert log.index("[Unreleased]") < log.index(f"[{new}]") < log.index("[1.2.3]")


def test_check_catches_stale_image_pyproject_and_lock(tmp_path):
    root = make(tmp_path, extra=True)
    (root / "manifest.json").write_text(
        (root / "manifest.json").read_text().replace("g:1.2.3", "g:1.0.0")
    )
    (root / "pyproject.toml").write_text(PYPROJECT.replace("1.2.3", "1.2.0"))
    (root / "uv.lock").write_text(
        LOCK.replace(
            '"gear-functions"\nversion = "1.2.3"', '"gear-functions"\nversion = "1.1.0"'
        )
    )
    problems = v.check(root)
    assert [p.split(":")[0] for p in problems] == [
        "manifest.json",
        "pyproject.toml",
        "uv.lock",
    ]


def test_check_reports_v_prefixed_image_tag(tmp_path):
    root = make(tmp_path)
    (root / "manifest.json").write_text(
        (root / "manifest.json").read_text().replace("g:1.2.3", "g:v1.2.3")
    )
    assert [p.split(":")[0] for p in v.check(root)] == ["manifest.json"]
    with pytest.raises(v.VersionError, match="image"):
        v.bump(root, "patch")


def test_bump_only_touches_the_image_field(tmp_path):
    root = make(tmp_path)
    data = json.loads((root / "manifest.json").read_text())
    data["inputs"] = {"x": {"description": "see tool:1.2.3"}}
    data["custom"]["other"] = "tool:1.2.3"
    (root / "manifest.json").write_text(json.dumps(data, indent=2) + "\n")
    v.bump(root, "patch")
    out = json.loads((root / "manifest.json").read_text())
    assert (
        out["inputs"]["x"]["description"] == "see tool:1.2.3"
        and out["custom"]["other"] == "tool:1.2.3"
    )
    assert out["custom"]["gear-builder"]["image"] == "reg/g:1.2.4"


@pytest.mark.parametrize(
    "pyproject",
    ['[project]\nname = "gear-functions"\nversion = "0.0.5"\n', "[tool.x]\n"],
)
def test_bump_refuses_drift_and_writes_nothing(tmp_path, pyproject):
    root = make(tmp_path, extra=True)
    (root / "pyproject.toml").write_text(pyproject)
    before = snapshot(root)
    with pytest.raises(v.VersionError, match="pyproject.toml"):
        v.bump(root, "patch")
    assert snapshot(root) == before


def test_bump_accepts_single_quotes_and_syncs_lock(tmp_path):
    root = make(tmp_path, extra=True)
    (root / "pyproject.toml").write_text(PYPROJECT.replace('"1.2.3"', "'1.2.3'"))
    v.bump(root, "minor")
    assert "version = '1.3.0'" in (root / "pyproject.toml").read_text()
    lock = (root / "uv.lock").read_text()
    assert lock.count('version = "1.3.0"') == 1 and lock.count('version = "1.2.3"') == 1
    assert v.check(root) == []


def test_bump_refuses_existing_heading(tmp_path):
    root = make(tmp_path, log=LOG + "\n## [1.2.4] - 2026-02-02\n")
    before = snapshot(root)
    with pytest.raises(v.VersionError, match="already exists"):
        v.bump(root, "patch")
    assert snapshot(root) == before


def test_failed_write_restores_files(tmp_path, monkeypatch):
    root = make(tmp_path, extra=True)
    before = snapshot(root)
    real = v.os.replace

    def failing(src, dst):
        if (
            Path(dst).name == "uv.lock"
        ):  # the last file: the others are already replaced
            Path(src).write_bytes(b"half")
            raise PermissionError("read-only")
        real(src, dst)

    monkeypatch.setattr(v.os, "replace", failing)
    with pytest.raises(v.VersionError, match="restored"):
        v.bump(root, "patch")
    assert snapshot(root) == before  # original bytes, no temp file left


def test_bump_with_gear_builder_on_one_line(tmp_path):
    root = make(tmp_path, version="0.0.1")
    text = (
        '{\n  "name": "g",\n  "version": "0.0.1",\n'
        '  "custom": {"gear-builder": {"image": "reg/g:0.0.1", "category": "analysis"}}\n}\n'
    )
    (root / "manifest.json").write_text(text)
    (root / "CHANGELOG.md").write_text(LOG.replace("1.2.3", "0.0.1"))
    v.bump(root, "patch")
    assert (root / "manifest.json").read_text() == text.replace("0.0.1", "0.0.2")


def test_non_normalised_project_name_matches_lock(tmp_path):
    root = make(tmp_path, extra=True)
    (root / "pyproject.toml").write_text(
        PYPROJECT.replace("gear-functions", "Gear_Functions")
    )
    assert v.check(root) == []
    v.bump(root, "patch")
    assert v.check(root) == []
    assert (root / "uv.lock").read_text().count('version = "1.2.4"') == 1


def test_failed_restore_names_the_file(tmp_path, monkeypatch):
    root = make(tmp_path, extra=True)
    real = v._write
    calls = []

    def flaky(path, text):
        calls.append(path.name)
        if path.name == "uv.lock":
            raise PermissionError("read-only")
        if (
            path.name == "CHANGELOG.md" and calls.count("CHANGELOG.md") == 2
        ):  # the restore
            raise OSError("disk full")
        real(path, text)

    monkeypatch.setattr(v, "_write", flaky)
    with pytest.raises(v.VersionError) as err:
        v.bump(root, "patch")
    msg = str(err.value)
    assert "CHANGELOG.md: NOT restored (disk full)" in msg and "git checkout --" in msg
    assert "manifest.json: restored" in msg and "pyproject.toml: restored" in msg
    assert '"version": "1.2.3"' in (root / "manifest.json").read_text()


def test_bump_refuses_when_changelog_top_differs_from_manifest(tmp_path):
    root = make(tmp_path, version="0.0.1", log=LOG.replace("1.2.3", "0.0.0"))
    before = snapshot(root)
    with pytest.raises(v.VersionError, match=r"0\.0\.0.*0\.0\.1"):
        v.bump(root, "patch")
    assert snapshot(root) == before


def test_first_release_without_released_heading(tmp_path):
    root = make(
        tmp_path, version="0.0.0", log="# Changelog\n\n## [Unreleased]\n\n- first\n"
    )
    assert v.bump(root, "minor") == "0.1.0"
    assert v.check(root) == []


@pytest.mark.skipif(os.name != "posix", reason="needs POSIX file modes")
def test_bump_keeps_file_mode(tmp_path):
    root = make(tmp_path, extra=True)
    (root / "manifest.json").chmod(0o755)
    v.bump(root, "patch")
    assert (root / "manifest.json").stat().st_mode & 0o7777 == 0o755
    assert (root / "CHANGELOG.md").stat().st_mode & 0o7777 == 0o644


def test_missing_image_is_reported_and_refused(tmp_path):
    root = make(tmp_path)
    (root / "manifest.json").write_text(
        json.dumps({"name": "g", "version": "1.2.3", "custom": {}}, indent=2) + "\n"
    )
    assert v.check(root) == [v.MISSING_IMAGE]
    before = snapshot(root)
    with pytest.raises(v.VersionError, match="image is missing"):
        v.bump(root, "patch")
    assert snapshot(root) == before


def test_unreleased_heading_at_end_of_file(tmp_path):
    root = make(tmp_path, log="# Changelog\n\n## [Unreleased]")
    v.bump(root, "patch")
    log = (root / "CHANGELOG.md").read_text()
    assert log.startswith("# Changelog\n\n## [Unreleased]\n\n## [1.2.4] - ")


def test_crlf_and_non_ascii_survive(tmp_path):
    root = make(
        tmp_path, log=LOG.replace("\n", "\r\n") + "\r\n- caf\u00e9\r\n", extra=True
    )
    manifest = (
        (root / "manifest.json")
        .read_text()
        .replace("\n", "\r\n")
        .replace('"g"', '"g\u00e9"')
    )
    (root / "manifest.json").write_bytes(manifest.encode("utf-8"))
    v.bump(root, "patch")
    log = (root / "CHANGELOG.md").read_bytes().decode("utf-8")
    assert log.count("\r\n") == log.count("\n") and "caf\u00e9" in log
    out = (root / "manifest.json").read_bytes().decode("utf-8")
    assert (
        out.count("\r\n") == out.count("\n")
        and "g\u00e9" in out
        and '"version": "1.2.4"' in out
    )


def test_cli_root_after_subcommand_and_quiet_success(tmp_path, capsys):
    root = make(tmp_path)
    assert v.main(["check", "--root", str(root)]) == 0
    assert capsys.readouterr().out == ""
    assert v.main(["bump", "patch", "--root", str(root)]) == 0
    assert capsys.readouterr().out == "1.2.4\n"
    assert v.main(["check", "--root", str(root), "--tag", "v9.9.9"]) == 1
    assert capsys.readouterr().out == "tag v9.9.9 != v1.2.4\n"
