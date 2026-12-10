"""The gear runs on a session and says so when it was launched elsewhere."""

from types import SimpleNamespace

import pytest

from gear_functions.run_level import RunLevelError, get_session_and_hierarchy


def context(parent):
    """The part of GearContext the run level reads: the container the destination analysis sits in."""
    return SimpleNamespace(
        config=SimpleNamespace(get_destination_parent=lambda: parent)
    )


def container(container_type):
    return SimpleNamespace(
        container_type=container_type,
        label="SES-01",
        subject=SimpleNamespace(label="SUBJ-01"),
    )


def test_session_and_labels():
    session = container("session")
    assert get_session_and_hierarchy(context(session)) == (
        session,
        {"subject_label": "SUBJ-01", "session_label": "SES-01"},
    )


@pytest.mark.parametrize("level", ["project", "subject", "acquisition", None])
def test_other_levels_are_refused(level):
    with pytest.raises(RunLevelError, match="launched on a session"):
        get_session_and_hierarchy(context(container(level)))
