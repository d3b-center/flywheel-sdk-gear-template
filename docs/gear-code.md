# Gear code: layout and patterns

## Layout

What the template ships, and what a gear adds when it needs it:

```text
fw-<tool>-<purpose>/
├── manifest.json
├── Dockerfile                   # the skeleton's multi-stage uv build on flywheel/python:3.12-wolfi-build; runs as uid 31337
├── run.py                       # parse, refuse, run, exit
├── pyproject.toml               # flywheel-sdk, fw-gear, the wrapped tool's pins, the dev group; same version as the manifest
├── uv.lock                      # the resolved dependencies; commit it
├── requirements.txt             # exported from pyproject.toml and uv.lock; the image installs it
├── requirements-dev.txt         # the exported dev group (pytest); the image's dev stage installs it
├── .pre-commit-config.yaml      # the skeleton's hooks: export, gearcheck, ruff, hadolint, lints, pytest
├── .gitlab-ci.yml               # settings the hooks read (not a GitHub pipeline)
├── lint_manifest.py             # D3b manifest rules; also run by pytest
├── pytest.ini                   # pythonpath = . / testpaths = tests
├── CONTRIBUTING.md              # uv and pre-commit setup, from the skeleton
├── LICENSE-skeleton             # MIT notice for what was taken from the skeleton; keep it
├── gear_functions/              # gearcheck warns that it expects fw_gear_<name>; expected, see manifest.md
│   ├── __init__.py              # __version__ read from manifest.json (single source of truth)
│   ├── main.py                  # run(config, session, hierarchy) -> int
│   ├── parser.py                # parse_config(context) -> frozen dataclass; InputError
│   ├── run_level.py             # verify the launch level, return the container and labels; RunLevelError
│   └── <the wrapped tool's modules, verbatim, if you port rather than install>
├── tests/                       # test_manifest, test_parser, test_run_level, test_run
├── gear_testing.sh  gear_debugging.sh  gear_build_and_push.sh
├── docs/                        # these pages
└── README.md
```

Add when the gear needs them:

- `LICENSE`: the wrapped tool's, unchanged, matching the manifest `license`.
- `gear_functions/session_info.py` and the helpers it uses, if the gear writes `session.info` (below).
- `session.info.features_schema.yaml`: the schema of that record.
- `tests/golden/` (`cases.py`, `make_golden.py`, `upstream_<thing>.json`) and `tests/test_golden.py`: the parity test.
- `queue_test_job.py`: queues the gear on one session through the SDK. Read the key from the `FW_API_KEY` environment
  variable and take project, subject and session as arguments, so no key and no cohort IDs are committed.
- `README_<tool>.md` for method detail that does not belong in the gear README.

## Parse and validate: `parser.py`

A gear receives files users chose, so `parse_config(context)` is where it refuses them. It returns a frozen dataclass
(`GearConfig`) and raises `InputError`, a one-line message that tells the user what to fix.

- Find each input by its manifest name with `context.config.get_input_path`; never by file name. Options are in
  `context.config.opts`.
- Check what the manifest cannot: file contents (empty image, wrong grid, missing labels, single-voxel mask, anisotropic
  voxels, NaN-only), consistency across inputs, `enum` membership for strings.
- An `output_file_name` option must be a file name, not a path: a path would write outside `output/`.
- Every default equals the manifest default; `tests/test_parser.py` pins that.

## Run, run level, exit codes: `main.py`, `run_level.py`, `run.py`

`run.py` parses, refuses and exits; `run()` in `main.py` returns the exit code. Typed errors are caught once in `run.py`
and become exit code 1 after logging; any other exception propagates, which logs the traceback and fails the job.

```python
def main(context: GearContext) -> None:
    try:
        config = parse_config(context)                            # InputError
        session, hierarchy = get_session_and_hierarchy(context)   # RunLevelError: launched at the wrong level
    except (InputError, RunLevelError) as err:
        log.error("%s", err)
        sys.exit(1)
    # run() calls the wrapped tool unchanged; it writes back to Flywheel only after the compute succeeded
    sys.exit(run(config, session, hierarchy))
```

- Create clients inside functions, from the context passed in, never at import time: importing a module must not depend
  on the gear environment, which is also what makes it unit-testable.
- The destination of a run is an analysis; `context.config.get_destination_parent()` is the container the user launched
  on. It needs the `api-key` input: without it `fw-gear` raises `Requires authenticated API key` and the job fails.
  `run_level.py` accepts a session. For another level, change that one check and the README classification together.
- `run.py` stays this small: parse, refuse, run, exit. The work is in the package.
- Glue never calls `sys.exit()` / `exit()` except `run.py`: it raises. A mid-function exit inside the wrapped code goes
  in the bug ledger ([bug-protocol.md](bug-protocol.md)); do not edit it on sight.

## Results: `output/` and `session.info`

**Files** go only into `context.output_dir`: flat, at most 100, zip folders. Scratch goes to `context.work_dir`. Pass
the directory into `run()` from `run.py`.

**`session.info`**, for results that belong to the session, follows one record shape so gears do not collide:
`features.<family>.<method>.{values, metadata.{version, params, provenance}}`. Document it in
`session.info.features_schema.yaml`. Record the gear version, the library versions, the parameters, the input file base
names, and a sha256 of any shared reference file. Make the values JSON-safe: NaN and inf become `None`, numpy types become
builtins, so `json.dumps(..., allow_nan=False)` works.

Never call `update_info` with a dict you built from scratch: it would drop what other gears wrote. Replace only this
method's record, and reload the session first, since its info may have changed since the container was fetched:

```python
def merge_features(session_info: dict, asset: dict) -> dict:
    features = dict(session_info.get("features") or {})
    family = dict(features.get(FAMILY) or {})
    family[METHOD] = asset                      # replaces only this method's record; every other entry is kept
    features[FAMILY] = family
    return features

# in run(), after the compute succeeded:
session = session.reload()
session.update_info({"features": merge_features(session.info or {}, asset)})
```

```python
def json_safe(value):
    """Copy of value in builtin types that json.dumps(allow_nan=False) accepts: NaN and inf become None."""
    if hasattr(value, "tolist"):                # numpy scalar or array
        value = value.tolist()
    if isinstance(value, dict):
        return {str(key): json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    if isinstance(value, float) and not math.isfinite(value):
        return None
    return value
```

For the library versions use `importlib.metadata.version(name)`; for the file hash, `hashlib.sha256` over the file in chunks.
Put these in `gear_functions/util.py` and the record builder in `gear_functions/session_info.py`.

The write needs an `api-key` input and a role that may write
([gear-runtime.md](gear-runtime.md#how-a-gear-is-launched-and-what-follows)). If
additive is enough, `output/.metadata.json` needs neither.

## Image and requirements

See the `Dockerfile`, the skeleton's multi-stage build: `requirements.txt` is installed into `/venv` with `uv`, then the
package is installed editable without its dependencies. The `dev` stage adds `requirements-dev.txt`. The image runs as
uid 31337 (`custom.flywheel.uid` and `gid` in the manifest): it reads the code, and writes only to the `output/` and
`work/` directories the platform mounts.

- Dependencies live in `pyproject.toml`. Put the wrapped tool's pins there as exact `==` pins, verbatim from its lock or
  requirements file. `uv lock` fails when pins conflict: resolve it by choosing the gear-side version (`flywheel-sdk`,
  `fw-gear`), not by editing the tool's.
- After any change to `pyproject.toml`, run `pre-commit run pyproject_export --files pyproject.toml`: it runs `uv lock`
  when the lock is stale and exports `requirements.txt` and `requirements-dev.txt`. Commit `pyproject.toml`, `uv.lock`
  and both exports together: files that disagree about a version are a bug waiting for the wrong one to be installed.
- Python version: the base image is 3.12. `requires-python`, the `PYTHONPATH` in the manifest `environment` and the base
  image tag must name the same version. Pin the base image by digest for reproducible builds.
- System packages: the base image is Wolfi, not Debian, so there is no `apt-get`. In the `base` stage add
  `USER root`, `RUN apk add --no-cache <package>`, then `USER 31337:31337`.
- Model weights and atlases: `COPY` them or download at build time, pinned. Nothing is fetched at job time.

## Tests

`uv venv && source .venv/bin/activate && uv sync` installs the project, the wrapped tool's pins and pytest (see
[CONTRIBUTING.md](../CONTRIBUTING.md)); then `pytest`.

- `parse_config`: each refusal.
- `main()` in `run.py` with the real `GearContext` on a gear directory laid out as the platform does (`tests/test_run.py`;
  only the lookup of the launch container on the server is replaced): exits 1 on a refusal and 0 on success; once the
  gear writes back, a refusal must write nothing.
- `merge_features` keeps other families and methods; `json_safe` handles NaN, inf and numpy types.
- The golden parity test, when the gear wraps someone's code.
- `tests/test_manifest.py` lints the manifest and checks that `pyproject.toml` and the manifest carry the same version.

Use synthetic data. No real patient data in the repository.
