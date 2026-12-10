"""Main module."""
import logging

from .parser import InputError, parse_config
from .run_level import RunLevelError, get_session_and_hierarchy

log = logging.getLogger(__name__)


def run(context) -> int:
    """Main entrypoint.

    Args:
        context (GearToolkitContext)

    Returns:
        int: the exit code, 1 where an input or the launch level is refused.
    """
    try:
        config = parse_config(context)
        session, hierarchy = get_session_and_hierarchy(context)

        # Replace this line with the call into the wrapped tool. Write only into context.output_dir: flat, at most
        # 100 files (zip the rest). Scratch space is context.work_dir.
        log.info("Processing %s of %s / %s", config.input_path, hierarchy["subject_label"], hierarchy["session_label"])
    except (InputError, RunLevelError) as err:
        log.error("%s", err)
        return 1  # any other exception propagates: traceback in the job log, job failed

    # Write results back to Flywheel (for example with `session.update_info`) only here, after the computation
    # succeeded.
    return 0
