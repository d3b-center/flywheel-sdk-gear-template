#!/usr/bin/env bash
# Check, build and upload a new gear version to the Flywheel instance you are logged in to.
# An uploaded version can be neither overwritten nor deleted: bump `version` in manifest.json and the tag of
# custom.gear-builder.image first, and make sure the instance below is the one you mean.
# Docs: https://docs.flywheel.io/CLI
set -euo pipefail

python lint_manifest.py
flyw gear --validate manifest.json
pytest

flyw auth status
flyw gear build . --no-update-env
flyw gear upload
