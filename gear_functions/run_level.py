"""Determine the container the gear was launched on and where it sits in the hierarchy."""

import logging

from fw_gear import GearContext

log = logging.getLogger(__name__)


class RunLevelError(ValueError):
    """The gear was not launched on a session."""


def get_session_and_hierarchy(gear_context: GearContext):
    """The session the analysis was launched on, and its subject and session labels.

    The destination of a gear run is an analysis; its parent is the container the gear was launched on.
    Take the client from the context passed in: nothing here may run at import time.
    """
    session = gear_context.config.get_destination_parent()
    container_type = getattr(session, "container_type", None)
    if container_type != "session":
        raise RunLevelError(
            f"the gear must be launched on a session, not on a {container_type!r}"
        )
    hierarchy = {"subject_label": session.subject.label, "session_label": session.label}
    log.info("Gear run level and hierarchy labels: %s", hierarchy)
    return session, hierarchy
