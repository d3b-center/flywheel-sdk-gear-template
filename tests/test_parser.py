"""Reading the gear's input and options, and refusing what it cannot use."""
import json
from pathlib import Path

import pytest

from gear_functions.parser import DEFAULT_OUTPUT_FILE_NAME, GearConfig, InputError, parse_config


class Context:
    """The part of GearToolkitContext the parser reads."""

    def __init__(self, input_path, config=None):
        self.config = {} if config is None else config
        self.input_path = input_path

    def get_input_path(self, name):
        return self.input_path if name == "input-file" else None


@pytest.fixture()
def input_file(tmp_path):
    path = tmp_path / "image.nii.gz"
    path.write_bytes(b"data")
    return str(path)


def test_options_and_input(input_file):
    assert parse_config(Context(input_file, {"output_file_name": "out.csv"})) == GearConfig(input_file, "out.csv")


def test_default_matches_the_manifest(input_file):
    manifest = json.loads((Path(__file__).parent.parent / "manifest.json").read_text())
    assert parse_config(Context(input_file)).output_file_name == DEFAULT_OUTPUT_FILE_NAME
    assert DEFAULT_OUTPUT_FILE_NAME == manifest["config"]["output_file_name"]["default"]


def test_missing_input_is_named():
    with pytest.raises(InputError, match="input-file"):
        parse_config(Context(None))


def test_empty_input_is_refused(tmp_path):
    empty = tmp_path / "empty.nii.gz"
    empty.touch()
    with pytest.raises(InputError, match="empty"):
        parse_config(Context(str(empty)))


@pytest.mark.parametrize("name", ["../out.csv", "a/b.csv", "..\\out.csv", "/abs.csv", ".."])
def test_output_file_name_must_not_be_a_path(input_file, name):
    with pytest.raises(InputError, match="file name"):
        parse_config(Context(input_file, {"output_file_name": name}))
