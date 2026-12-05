"""The gear's glue between Flywheel and the wrapped tool."""

import json
from pathlib import Path

# The gear version lives in the manifest, which sits next to this package in the image and in the repository.
__version__ = json.loads(
    (Path(__file__).resolve().parent.parent / "manifest.json").read_text()
)["version"]
