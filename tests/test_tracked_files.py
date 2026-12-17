"""The tracked-files guard flags each class of file, honours its opt-outs and never prints a secret."""

import importlib.util
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent / "scripts" / "check_tracked_files.py"
# built at runtime so that this file holds nothing key-shaped
FAKE_KEY = "chop.flywheel" + ".io:" + "Ab3" * 8
FAKE_TOKEN = FAKE_KEY.split(":")[1]


def run(repo: Path, files: dict[str, bytes | str], track: bool = True, extra=None):
    for name, content in files.items():
        p = repo / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(content.encode() if isinstance(content, str) else content)
    if extra:
        extra(repo)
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
        ("Config.json", "run-time config or private key"),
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
    assert FAKE_KEY not in r.stdout + r.stderr and FAKE_TOKEN not in r.stdout + r.stderr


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


def test_key_in_a_file_with_nul_bytes_is_flagged(tmp_path):
    r = run(tmp_path, {"blob.bin": b"\0" + FAKE_KEY.encode()})
    assert r.stdout.strip() == "blob.bin: Flywheel API key"


@pytest.mark.parametrize(
    "line",
    [
        f"{'chop.flywheel.io:' + 'abcdefghijklmnopqrstuvwxyz'}",  # no digit, flywheel host
        f"FW_{FAKE_KEY}",  # prefixed host
        f"my_site.{FAKE_KEY}",
        f"example.com:{FAKE_TOKEN}",  # generic host, letters and digits
        FAKE_KEY.replace(":", ":__force_insecure:"),  # host:__force_insecure:key
        FAKE_KEY.replace(
            ":", ":8443:__force_insecure:"
        ),  # host:port:__force_insecure:key
        f"example.com:__force_insecure:{FAKE_TOKEN}",
    ],
)
def test_key_variants_are_flagged(tmp_path, line):
    assert run(tmp_path, {"a.txt": line + "\n"}).returncode == 1


def test_generic_host_needs_letters_and_digits(tmp_path):
    assert (
        run(tmp_path, {"a.txt": "example.com:abcdefghijklmnopqrstuvwxyz\n"}).returncode
        == 0
    )


def test_directory_symlink_and_submodule_do_not_crash(tmp_path):
    def setup(repo):
        (repo / "real").mkdir()
        (repo / "real" / "f.txt").write_text("x")
        os.symlink("real", repo / "link")

    def gitlink(repo):
        subprocess.run(
            [
                "git",
                "update-index",
                "--add",
                "--cacheinfo",
                "160000," + "1" * 40 + ",sub",
            ],
            cwd=repo,
            check=True,
        )

    r = run(tmp_path, {}, extra=setup)
    assert r.returncode == 0, r.stderr
    gitlink(tmp_path)
    assert (
        subprocess.run(
            [sys.executable, str(SCRIPT)], cwd=tmp_path, check=False
        ).returncode
        == 0
    )


def test_file_over_5_mb_is_reported(tmp_path):
    r = run(tmp_path, {"big.txt": b"a" * 5_000_001})
    assert r.stdout.strip() == "big.txt: not scanned (over 5 MB)"
    allow = {".tracked-files-allow": "big.txt\n"}
    second = tmp_path / "second"
    second.mkdir()
    assert run(second, {"big.txt": b"a" * 5_000_001, **allow}).returncode == 0


def test_name_rules_apply_when_the_file_is_gone_or_dangling(tmp_path):
    def setup(repo):
        os.symlink("missing", repo / "link.dcm")

    r = run(tmp_path, {"scan.DCM": b"x"}, extra=setup)
    assert r.returncode == 1
    subprocess.run(["git", "add", "-f", "."], cwd=tmp_path, check=True)
    (tmp_path / "scan.DCM").unlink()
    out = subprocess.run(
        [sys.executable, str(SCRIPT)],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert sorted(out.stdout.split("\n")[:2]) == [
        "link.dcm: imaging data",
        "scan.DCM: imaging data",
    ]


def test_unusual_path_bytes_are_escaped(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("guard", SCRIPT)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    listing = subprocess.CompletedProcess(
        [], 0, stdout=b"bad\xffname.dcm\0new\nline.dcm\0"
    )
    monkeypatch.setattr(guard.subprocess, "run", lambda *a, **k: listing)
    monkeypatch.chdir(tmp_path)
    assert guard.check() == [
        "bad\\udcffname.dcm: imaging data",
        "new\\nline.dcm: imaging data",
    ]


@pytest.mark.skipif(os.geteuid() == 0, reason="root can read anything")
def test_unreadable_file_is_reported(tmp_path):
    assert run(tmp_path, {"secret.txt": "x"}).returncode == 0
    (tmp_path / "secret.txt").chmod(0)
    try:
        r = subprocess.run(
            [sys.executable, str(SCRIPT)],
            cwd=tmp_path,
            capture_output=True,
            text=True,
            check=False,
        )
    finally:
        (tmp_path / "secret.txt").chmod(0o600)
    assert r.stdout.strip() == "secret.txt: unreadable"


def test_marker_must_end_the_line(tmp_path):
    line = f'x = "{FAKE_KEY}"; y = "# keyguard: allow"\n'
    assert run(tmp_path, {"a.py": line}).returncode == 1


@pytest.mark.parametrize(
    "entry",
    [
        "*",
        "**",
        "***",
        "*?",
        "?*",
        "?*?",
        "[!x]*",
        "*[!/]",
        "*.*",
        "[!.]*",
        "[a-z0-9]*",
        "*[a-z]*",
    ],
)
def test_allowlist_entry_matching_everything_is_rejected(tmp_path, entry):
    r = run(tmp_path, {"a.dcm": b"x", ".tracked-files-allow": f"# all\n{entry}\n"})
    assert r.returncode == 2
    assert f"'{entry}'" in r.stderr


@pytest.mark.parametrize(
    "entry", ["*.dcm", "tests/data/*", "*.json", "tests/data/[ab]*.dcm"]
)
def test_allowlist_entry_that_is_not_everything_is_accepted(tmp_path, entry):
    files = {"tests/data/a1.dcm": b"x", ".tracked-files-allow": f"{entry}\n"}
    r = run(tmp_path, files)
    assert r.returncode != 2 and "matches every path" not in r.stderr


def test_untracked_files_are_ignored(tmp_path):
    assert run(tmp_path, {"in.zip": b"x"}, track=False).returncode == 0
