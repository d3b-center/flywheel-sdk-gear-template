"""Reading the gear's input and options, and refusing what it cannot use."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from fw_gear.config import Config

from gear_functions.parser import (
    DEFAULT_OUTPUT_FILE_NAME,
    GearConfig,
    InputError,
    parse_config,
)


def context(input_path, opts=None):
    """The part of GearContext the parser reads: a real Config built from a config.json dictionary."""
    inputs = {}
    if input_path:
        inputs["input-file"] = {
            "base": "file",
            "location": {"name": Path(input_path).name, "path": input_path},
        }
    return SimpleNamespace(
        config=Config(None, {"config": opts or {}, "inputs": inputs})
    )


@pytest.fixture()
def input_file(tmp_path):
    path = tmp_path / "image.nii.gz"
    path.write_bytes(b"data")
    return str(path)


def test_options_and_input(input_file):
    assert parse_config(
        context(input_file, {"output_file_name": "out.csv"})
    ) == GearConfig(input_file, "out.csv")


def test_default_matches_the_manifest(input_file):
    manifest = json.loads((Path(__file__).parent.parent / "manifest.json").read_text())
    assert (
        parse_config(context(input_file)).output_file_name == DEFAULT_OUTPUT_FILE_NAME
    )
    assert DEFAULT_OUTPUT_FILE_NAME == manifest["config"]["output_file_name"]["default"]


def test_missing_input_is_named():
    with pytest.raises(InputError, match="input-file"):
        parse_config(context(None))


def test_empty_input_is_refused(tmp_path):
    empty = tmp_path / "empty.nii.gz"
    empty.touch()
    with pytest.raises(InputError, match="empty"):
        parse_config(context(str(empty)))


@pytest.mark.parametrize(
    "name", ["../out.csv", "a/b.csv", "..\\out.csv", "/abs.csv", ".."]
)
def test_output_file_name_must_not_be_a_path(input_file, name):
    with pytest.raises(InputError, match="file name"):
        parse_config(context(input_file, {"output_file_name": name}))
