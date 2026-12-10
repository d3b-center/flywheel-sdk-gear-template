#!/usr/bin/env python
"""The run script."""

import logging
import sys

from fw_gear import GearContext

# The gear is split in two: this script, which the container runs, and the gear_functions package, which
# holds everything else. Keep this script as small as it is.
from gear_functions.main import run
from gear_functions.parser import InputError, parse_config
from gear_functions.run_level import RunLevelError, get_session_and_hierarchy

log = logging.getLogger(__name__)


def main(context: GearContext) -> None:
    """Parse the gear config, refuse what cannot run, then run and exit with the exit code."""
    try:
        config = parse_config(context)
        session, hierarchy = get_session_and_hierarchy(context)
    except (InputError, RunLevelError) as err:
        log.error("%s", err)
        sys.exit(
            1
        )  # any other exception propagates: traceback in the job log, job failed

    sys.exit(run(config, session, hierarchy))


# Only execute if file is run as main, not when imported by another module
if __name__ == "__main__":  # pragma: no cover
    with GearContext() as gear_context:
        # Logging level follows the `debug` option of the gear config.
        gear_context.init_logging()
        main(gear_context)
