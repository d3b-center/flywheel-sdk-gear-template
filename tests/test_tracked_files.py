"""The tracked-files guard flags each class of file, honours its opt-outs and never prints a secret."""

import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "check_tracked_files.py"
# built at runtime so that this file holds nothing key-shaped
FAKE_KEY = "chop.flywheel" + ".io:" + "Ab3" * 8


def run(repo: Path, files: dict[str, bytes | str], track: bool = True):
    for name, content in files.items():
        p = repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content.encode() if isinstance(content, str) else content)
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    if track:
        subprocess.run(["git", "add", "-f", "."], cwd=repo, check=True)
    return subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=repo,
        capture_output=True,
        text=True,
        check=False,
    )


def test_clean_repo_passes(tmp_path):
    r = run(
        tmp_path,
        {
            "run.py": "print('hi')\n",
            "manifest.json": "{}",
            "data/small.tif": b"II*\0",
            "sub/config.json": "{}",
        },
    )
    assert r.returncode == 0 and r.stdout == ""


@pytest.mark.parametrize(
    "name, rule",
    [
        ("a/b.DCM", "imaging data"),
        ("x.nii.gz", "imaging data"),
        ("x.mgz", "imaging data"),
        ("x.svs", "imaging data"),
        ("big.tiff", "imaging data (tif over 1 MB)"),
        ("in.zip", "archive"),
        ("in.tgz", "archive"),
        ("config.json", "run-time config or private key"),
        (".env", "run-time config or private key"),
        ("k/id_rsa.pub", "run-time config or private key"),
        ("cert.pem", "run-time config or private key"),
    ],
)
def test_each_rule_hits(tmp_path, name, rule):
    r = run(tmp_path, {name: b"x" * 1_000_001 if name == "big.tiff" else b"x"})
    assert r.returncode == 1
    assert r.stdout.strip() == f"{name}: {rule}"


def test_flywheel_key_is_flagged_without_echoing_it(tmp_path):
    r = run(tmp_path, {"app.py": f'client = flywheel.Client("{FAKE_KEY}")\n'})
    assert r.returncode == 1
    assert r.stdout.strip() == "app.py: Flywheel API key"
    assert (
        FAKE_KEY not in r.stdout + r.stderr
        and FAKE_KEY.split(":")[1] not in r.stdout + r.stderr
    )


def test_lookalikes_are_not_keys(tmp_path):
    text = "see https://chop.flywheel.io/docs and module.attr:some_long_identifier_name\nchop.flywheel.io:short\n"
    assert run(tmp_path, {"README.md": text}).returncode == 0


def test_marker_allows_one_line_only(tmp_path):
    ok = f'KEY = "{FAKE_KEY}"  # keyguard: allow\n'
    assert run(tmp_path, {"a.py": ok}).returncode == 0
    second = tmp_path / "second"
    second.mkdir()
    assert run(second, {"a.py": ok + f'OTHER = "{FAKE_KEY}"\n'}).returncode == 1


def test_allowlist_skips_matching_paths(tmp_path):
    files = {
        "tests/data/x.dcm": b"x",
        "tests/data/k.txt": FAKE_KEY,
        ".tracked-files-allow": "# fixtures\ntests/data/*\n",
    }
    assert run(tmp_path, files).returncode == 0


def test_binary_is_checked_by_name_only(tmp_path):
    assert run(tmp_path, {"blob.bin": b"\0" + FAKE_KEY.encode()}).returncode == 0


def test_untracked_files_are_ignored(tmp_path):
    assert run(tmp_path, {"in.zip": b"x"}, track=False).returncode == 0
