#!/usr/bin/env bash
# Check the gear, then run it locally on a test input. Run the steps one at a time, with your own paths.
# Docs: https://docs.flywheel.io/Developer_Guides/gear/building_tutorial/dev_gear_building_tutorial_part_7_running_gear_locally
#       https://docs.flywheel.io/CLI
set -euo pipefail

## 1. Checks that need no Docker
python lint_manifest.py
flyw gear --validate manifest.json
pytest

## 2. Build the image. --no-update-env keeps the manifest `environment` as written; without it flyw replaces it
## with every variable of the image.
flyw gear build . --no-update-env
## On Apple Silicon, build for the platform Flywheel runs: flyw gear build . --no-update-env -- --platform=linux/amd64

## 3. Write config.json from the manifest defaults (it is gitignored), then add what has no default
flyw gear config --new
# flyw gear config --config option_name=value
flyw gear config --input input-file=test_im/T1_to_SRI.nii.gz
## Code that talks to Flywheel, such as the run-level check, needs a real key and a destination to run against
# flyw gear config --input api-key=$FW_API_KEY --destination <Flywheel path or ID>

## 4. Run the gear in the image. --prepare prints the directory a run lays out; results land in its output/
flyw gear run --prepare
# flyw gear run <the printed directory>
