"""The shipped manifest follows the specification, and the lint catches the mistakes it exists for."""

import json
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

from lint_manifest import check_file, lint, main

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
    "description": "Does X.",
    "config": {},
    "inputs": {},
    "author": "A",
    "license": "MIT",
    "source": "https://github.com/d3b-center/fw-x",
    "url": "https://example.org",
    "custom": {"flywheel": {"suite": "D3b"}},
}


def _required(tmp_path, manifest):
    """Problems for a manifest with the file path stripped, so cases read as the rule they check."""
    path = _write(tmp_path, manifest)
    return [e.removeprefix(path + ": ") for e in check_file(path, required_only=True)]


def test_required_accepts_a_complete_manifest(tmp_path):
    assert _required(tmp_path, GEAR) == []


def test_required_rejects_unparsable_json(tmp_path):
    bad = json.dumps(GEAR, indent=1).replace('",\n "label"', '"\n "label"')
    (error,) = _required(tmp_path, bad)
    assert "not valid JSON" in error and "line 4" in error


def test_required_rejects_an_integer_json_cannot_parse(tmp_path):
    huge = '{"name": "d3b-x", "version": ' + "1" * 5000 + "}"
    (error,) = _required(tmp_path, huge)
    assert error.startswith("not valid JSON")


def test_required_rejects_json_nested_too_deeply(tmp_path):
    path = _write(tmp_path, "[" * 100_000)
    assert check_file(path, required_only=True) == [
        f"{path}: not valid JSON: nested too deeply"
    ]


def test_required_rejects_a_missing_manifest(tmp_path):
    (error,) = check_file(str(tmp_path / "manifest.json"), required_only=True)
    assert "cannot read" in error


def test_required_rejects_a_file_that_is_not_utf8(tmp_path):
    path = tmp_path / "manifest.json"
    path.write_bytes(
        json.dumps({**GEAR, "label": "Caf\xe9"}, ensure_ascii=False).encode("latin-1")
    )
    (error,) = check_file(str(path), required_only=True)
    assert error.startswith(f"{path}: not valid UTF-8")


@pytest.mark.parametrize("top", ["[]", '"text"', "null"])
def test_required_rejects_a_top_level_that_is_not_an_object(tmp_path, top):
    (error,) = _required(tmp_path, top)
    assert error == "top level must be a JSON object"


@pytest.mark.parametrize(
    "key",
    ["name", "version", "label", "description", "author", "license", "source", "url"],
)
@pytest.mark.parametrize("how", ["missing", "empty", "blank"])
def test_required_names_each_missing_field(tmp_path, key, how):
    manifest = {k: v for k, v in GEAR.items() if k != key}
    if how != "missing":
        manifest[key] = "" if how == "empty" else "  "
    assert _required(tmp_path, manifest) == [f"{key} is missing or empty"]


@pytest.mark.parametrize(
    ("key", "limit"),
    [
        ("label", 100),
        ("author", 100),
        ("version", 100),
        ("maintainer", 100),
        ("description", 5000),
    ],
)
def test_required_enforces_the_length_limits(tmp_path, key, limit):
    assert _required(tmp_path, {**GEAR, key: "1" * limit}) == []
    assert _required(tmp_path, {**GEAR, key: "1" * (limit + 1)}) == [
        f"{key} longer than {limit} chars"
    ]


@pytest.mark.parametrize("key", ["config", "inputs"])
def test_required_wants_config_and_inputs_but_accepts_them_empty(tmp_path, key):
    missing = {k: v for k, v in GEAR.items() if k != key}
    assert _required(tmp_path, missing) == [f"{key} is missing"]
    assert _required(tmp_path, {**GEAR, key: None}) == [f"{key} is missing"]
    assert _required(tmp_path, {**GEAR, key: []}) == [f"{key} must be an object"]
    assert _required(tmp_path, {**GEAR, key: {}}) == []


@pytest.mark.parametrize("name", ["My_Gear", "has spaces", "UPPER", "a" * 101])
def test_required_rejects_a_name_the_schema_pattern_forbids(tmp_path, name):
    assert _required(tmp_path, {**GEAR, "name": name}) == [
        "name must match ^[a-z0-9-]+$ (max 100)"
    ]


@pytest.mark.parametrize("value", [1.2, 3, True, ["1.0.0"], {"a": 1}])
def test_required_rejects_a_value_that_is_not_a_string(tmp_path, value):
    assert _required(tmp_path, {**GEAR, "version": value}) == [
        "version must be a string"
    ]


SUITE_MISSING = "custom.flywheel.suite is missing or empty"


@pytest.mark.parametrize(
    "custom",
    [
        {},
        None,
        "D3b",
        ["flywheel"],
        {"flywheel": {}},
        {"flywheel": None},
        {"flywheel": "D3b"},
        {"flywheel": ["suite"]},
        {"flywheel": {"suite": ""}},
        {"flywheel": {"suite": "   "}},
        {"flywheel": {"suite": None}},
    ],
)
def test_required_rejects_a_missing_suite(tmp_path, custom):
    assert _required(tmp_path, {**GEAR, "custom": custom}) == [SUITE_MISSING]


def test_required_rejects_a_suite_that_is_not_a_string(tmp_path):
    manifest = {**GEAR, "custom": {"flywheel": {"suite": ["D3b"]}}}
    assert _required(tmp_path, manifest) == ["custom.flywheel.suite must be a string"]


@pytest.mark.parametrize("version", ["0.0.0", "v0.0.0", "0.0.0 ", " v0.0.0\n"])
def test_required_rejects_version_zero(tmp_path, version):
    assert _required(tmp_path, {**GEAR, "version": version}) == [
        "version must not be 0.0.0"
    ]


@pytest.mark.parametrize("version", ["0.0.0-rc1", "0.0.1", "10.0.0", "v1.0.0"])
def test_required_accepts_real_versions(tmp_path, version):
    assert _required(tmp_path, {**GEAR, "version": version}) == []


def test_main_exit_codes_and_messages(tmp_path, capsys):
    good = _write(tmp_path, GEAR)
    assert main(["--required", good]) == 0
    assert capsys.readouterr().out == "manifest OK\n"
    bad = _write(tmp_path, {**GEAR, "version": "0.0.0", "label": ""})
    assert main(["--required", bad]) == 1
    assert capsys.readouterr().out.splitlines() == [
        f"{bad}: label is missing or empty",
        f"{bad}: version must not be 0.0.0",
    ]
    assert main(["--required", str(tmp_path / "none.json")]) == 1
    assert "cannot read" in capsys.readouterr().out


def test_script_exit_code_through_the_command_line(tmp_path):
    def run(path):
        return subprocess.run(
            [sys.executable, str(ROOT / "lint_manifest.py"), "--required", path],
            check=False,
            capture_output=True,
            text=True,
        )

    ok = run(_write(tmp_path, GEAR))
    assert (ok.returncode, ok.stdout) == (0, "manifest OK\n")
    failed = run(_write(tmp_path, '{"name": "x" "label": "y"}'))
    assert failed.returncode == 1 and "not valid JSON" in failed.stdout
