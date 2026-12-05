"""The gear runs on a session and says so when it was launched elsewhere."""
from types import SimpleNamespace

import pytest

from gear_functions.run_level import RunLevelError, get_session_and_hierarchy


class Context:
    """The part of GearToolkitContext the run level reads."""

    def __init__(self, parent):
        self.parent = parent

    def get_destination_parent(self):
        return self.parent


def container(container_type):
    return SimpleNamespace(container_type=container_type, label="SES-01", subject=SimpleNamespace(label="SUBJ-01"))


def test_session_and_labels():
    session = container("session")
    assert get_session_and_hierarchy(Context(session)) == (
        session, {"subject_label": "SUBJ-01", "session_label": "SES-01"})


@pytest.mark.parametrize("level", ["project", "subject", "acquisition", None])
def test_other_levels_are_refused(level):
    with pytest.raises(RunLevelError, match="launched on a session"):
        get_session_and_hierarchy(Context(container(level)))
