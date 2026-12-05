"""Parser module: read config.json through the gear context and refuse what the manifest cannot rule out."""

import os
from dataclasses import dataclass

from fw_gear import GearContext

DEFAULT_OUTPUT_FILE_NAME = "output.csv"  # keep identical to the manifest default


class InputError(ValueError):
    """An input or option the gear refuses; the message tells the user what to fix."""


@dataclass(frozen=True)
class GearConfig:
    """What one run reads: its input file and its options."""

    input_path: str
    output_file_name: str


def parse_config(gear_context: GearContext) -> GearConfig:
    """Get the input path and options from the gear context, raising InputError on anything unusable."""
    input_path = gear_context.config.get_input_path("input-file")
    if not input_path:
        raise InputError("missing required input: input-file")
    if os.path.getsize(input_path) == 0:
        raise InputError(f"input-file is empty: {os.path.basename(input_path)}")
    # Add the checks the manifest cannot make here: shape/grid, labels, cross-input consistency, string enums.

    output_file_name = (
        gear_context.config.opts.get("output_file_name") or DEFAULT_OUTPUT_FILE_NAME
    )
    # A path here would write outside output/.
    if output_file_name != output_file_name.replace("\\", "/").rsplit("/", 1)[
        -1
    ] or output_file_name in {".", ".."}:
        raise InputError(
            f"output_file_name must be a file name, not a path: {output_file_name!r}"
        )

    return GearConfig(input_path=input_path, output_file_name=output_file_name)
