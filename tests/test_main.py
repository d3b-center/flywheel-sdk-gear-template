"""A whole run through the gear toolkit's context, with a stand-in for the Flywheel server."""
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

from flywheel_gear_toolkit import GearToolkitContext

from gear_functions.main import run

MANIFEST = Path(__file__).parent.parent / "manifest.json"


class Context(GearToolkitContext):
    """The real context reading a real gear directory; only the Flywheel server is replaced."""

    def __init__(self, gear_dir, parent):
        super().__init__(gear_path=str(gear_dir))
        self.parent = parent

    def get_destination_parent(self):
        return self.parent


def gear_dir(tmp_path, content=b"data"):
    """Lay out /flywheel/v0 as the platform does: manifest.json, config.json, input/, output/."""
    root = tmp_path / "gear"
    (root / "input" / "input-file").mkdir(parents=True)
    (root / "output").mkdir()
    shutil.copy(MANIFEST, root / "manifest.json")
    image = root / "input" / "input-file" / "image.nii.gz"
    image.write_bytes(content)
    (root / "config.json").write_text(json.dumps({
        "config": {},
        "inputs": {"input-file": {"base": "file", "location": {"name": image.name, "path": str(image)},
                                  "object": {"type": "nifti"}}},
        "destination": {"id": "analysis-id", "type": "analysis"}}))
    return root


def container(container_type):
    return SimpleNamespace(container_type=container_type, label="SES-01", subject=SimpleNamespace(label="SUBJ-01"))


def test_run_on_a_session_succeeds(tmp_path):
    assert run(Context(gear_dir(tmp_path), container("session"))) == 0


def test_unusable_input_fails_the_run(tmp_path, caplog):
    assert run(Context(gear_dir(tmp_path, content=b""), container("session"))) == 1
    assert "input-file is empty" in caplog.text


def test_gear_launched_on_another_level_fails(tmp_path, caplog):
    assert run(Context(gear_dir(tmp_path), container("project"))) == 1
    assert "launched on a session" in caplog.text
