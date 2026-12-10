"""Module to test run.py: the script parses, refuses what cannot run, runs, and exits with the exit code."""

import json
import shutil
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fw_gear import GearContext

import run
from run import main

MANIFEST = Path(__file__).parent.parent / "manifest.json"


def test_main_runs_parsed_config_and_exits_with_run_code():
    """main() runs the gear with what the parser and the run level return, and exits with run()'s code."""
    config, session, hierarchy = (
        object(),
        object(),
        {"subject_label": "S", "session_label": "E"},
    )
    ctx = MagicMock(spec=GearContext)

    # Patch the names as bound in run.py (it does `from ... import ...`), so main() is exercised on its own.
    with (
        patch.object(run, "parse_config", return_value=config) as mock_parse_config,
        patch.object(
            run, "get_session_and_hierarchy", return_value=(session, hierarchy)
        ) as mock_level,
        patch.object(run, "run", return_value=17) as mock_run,
        pytest.raises(SystemExit) as exc,
    ):
        main(ctx)

    mock_parse_config.assert_called_once_with(ctx)
    mock_level.assert_called_once_with(ctx)
    mock_run.assert_called_once_with(config, session, hierarchy)
    assert exc.value.code == 17


def gear_context(tmp_path, parent, content=b"data"):
    """The real GearContext on a gear directory laid out as the platform does; only the Flywheel server is replaced."""
    root = tmp_path / "gear"
    (root / "input" / "input-file").mkdir(parents=True)
    (root / "output").mkdir()
    shutil.copy(MANIFEST, root / "manifest.json")
    image = root / "input" / "input-file" / "image.nii.gz"
    image.write_bytes(content)
    (root / "config.json").write_text(
        json.dumps(
            {
                "config": {},
                "inputs": {
                    "input-file": {
                        "base": "file",
                        "location": {"name": image.name, "path": str(image)},
                        "object": {"type": "nifti"},
                    }
                },
                "destination": {"id": "analysis-id", "type": "analysis"},
            }
        )
    )
    ctx = GearContext(
        gear_path=str(root),
        manifest_path=str(root / "manifest.json"),
        config_path=str(root / "config.json"),
    )
    ctx.config.get_destination_parent = lambda: parent
    return ctx


def container(container_type):
    return SimpleNamespace(
        container_type=container_type,
        label="SES-01",
        subject=SimpleNamespace(label="SUBJ-01"),
    )


def test_run_on_a_session_succeeds(tmp_path):
    with pytest.raises(SystemExit) as exc:
        main(gear_context(tmp_path, container("session")))
    assert exc.value.code == 0


def test_unusable_input_fails_the_run(tmp_path, caplog):
    with pytest.raises(SystemExit) as exc:
        main(gear_context(tmp_path, container("session"), content=b""))
    assert exc.value.code == 1
    assert "input-file is empty" in caplog.text


def test_gear_launched_on_another_level_fails(tmp_path, caplog):
    with pytest.raises(SystemExit) as exc:
        main(gear_context(tmp_path, container("project")))
    assert exc.value.code == 1
    assert "launched on a session" in caplog.text
