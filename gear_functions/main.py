"""Main module."""

import logging

from .parser import GearConfig

log = logging.getLogger(__name__)


def run(config: GearConfig, session, hierarchy: dict) -> int:
    """Run the gear on a parsed config and the session it was launched on.

    Returns:
        int: the exit code of the job.
    """
    # Replace this line with the call into the wrapped tool. Write only into the context's output_dir (pass it in from
    # run.py): flat, at most 100 files (zip the rest). Scratch space is the context's work_dir.
    log.info(
        "Processing %s of %s / %s",
        config.input_path,
        hierarchy["subject_label"],
        hierarchy["session_label"],
    )

    # Write results back to Flywheel (for example with `session.update_info`) only here, after the computation
    # succeeded.
    return 0
