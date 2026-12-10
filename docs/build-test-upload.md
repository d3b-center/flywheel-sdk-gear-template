# Build, run locally, debug, upload

Test locally: every upload is a permanent new version. The three scripts in the repository hold these commands;
run them step by step with your own paths.

| Script | For |
| --- | --- |
| `gear_testing.sh` | checks, build, `config.json`, local run |
| `gear_debugging.sh` | reproducing a failed job from the server |
| `gear_build_and_push.sh` | checks, build, upload |

## Check, build, run

```bash
python lint_manifest.py                  # specification rules (docs/manifest.md)
flyw gear --validate manifest.json       # the platform's own validator
pre-commit run --all-files               # the skeleton's hooks: gearcheck, ruff, hadolint, lints, pytest (see below for macOS)
pytest                                   # unit tests, and the golden parity test once the gear has one
flyw gear build . --no-update-env        # wraps docker build; add `-- --platform=linux/amd64` on Apple Silicon
flyw gear config --new                   # config.json from the manifest defaults (older CLIs: --create)
flyw gear config --config key=value      # options that have no default
flyw gear config --input input-file=/path/to/file.nii.gz    # an input; also writes .input_map.json
flyw gear run --prepare                  # prints "Prepared gear structure in <path>"
flyw gear run <path>                     # then inspect <path>/output
```

- The `pytest` pre-commit hook builds the image's `dev` stage and runs the tests in it. On macOS it stops with
  `build_args[@]: unbound variable`, because the system bash is 3.2. Run `pytest` yourself there.
- `--no-update-env` keeps the manifest `environment` as written; without it `flyw gear build` replaces it with every variable
  of the image.
- `config.json` and `.input_map.json` are gitignored. Never commit them.
- A gear that talks to Flywheel (the run-level check does) needs a real key and a destination to run against:
  `flyw gear config --input api-key=$FW_API_KEY --destination <Flywheel path or ID>`. Use the manifest's input name, here
  `api-key`. Without them a local run stops at the run-level check. Inputs that fail validation exit 1 before that, with
  the reason in the log.
- "Could not find input map" means `.input_map.json` is missing: repeat the `--input` step.

## Debug a failed job

```bash
flyw job pull <job_id>       # a directory with config.json, input/, manifest.json, output/, work/
cd <that directory>
flyw gear config --input api-key=$FW_API_KEY     # pulled jobs do not carry a key; only if the failure involves Flywheel
flyw gear run .                                  # as the job ran it
flyw gear run . -- --interactive --tty --entrypoint=/bin/bash    # a shell in the container; arguments after -- go to docker
```

Container edits are lost: copy every fix back into the repository.

## Upload

Only after the owner confirms the target instance, and never unasked:

```bash
flyw auth status         # is this the instance you mean to upload to?
flyw auth login          # if not
flyw gear upload         # builds, tags and pushes the image, and registers the gear
```

An uploaded version can be neither overwritten nor deleted, and every rebuild you upload needs a new version.

## Version coherence checklist

The same version in all of:

- manifest `version`;
- the Docker image tag;
- the tag in `custom.gear-builder.image`;
- the README's "Major gear version info".

`python lint_manifest.py` checks that the tag in `custom.gear-builder.image` equals `version`; the build tags the Docker
image from that same field, and the README line is yours to update.
