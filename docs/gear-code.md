# Gear code: layout and patterns

## Layout

What the template ships, and what a gear adds when it needs it:

```
fw-<tool>-<purpose>/
├── manifest.json
├── Dockerfile
├── run.py                       # entry only
├── lint_manifest.py             # specification rules; also run by pytest
├── requirements_main.txt        # gear glue: flywheel-gear-toolkit, flywheel-sdk (pinned)
├── requirements_tool.txt        # the wrapped tool's pins, installed first, verbatim from its lock or requirements file
├── requirements.txt             # local tests only: the two files above plus pytest
├── pytest.ini                   # pythonpath = . / testpaths = tests
├── gear_functions/
│   ├── __init__.py              # __version__ read from manifest.json (single source of truth)
│   ├── main.py                  # run(context) -> int
│   ├── parser.py                # parse_config(context) -> frozen dataclass; InputError
│   ├── run_level.py             # verify the launch level, return the container and labels; RunLevelError
│   └── <the wrapped tool's modules, verbatim, if you port rather than pip-install>
├── tests/                       # test_manifest, test_parser, test_run_level, test_main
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

- Find each input by its manifest name with `context.get_input_path`; never by file name.
- Check what the manifest cannot: file contents (empty image, wrong grid, missing labels, single-voxel mask, anisotropic
  voxels, NaN-only), consistency across inputs, `enum` membership for strings.
- An `output_file_name` option must be a file name, not a path: a path would write outside `output/`.
- Every default equals the manifest default; `tests/test_parser.py` pins that.

## Run, run level, exit codes: `main.py`, `run_level.py`, `run.py`

`run(context)` returns the exit code. Typed errors are caught once and become `return 1` after logging; any other
exception propagates, which logs the traceback and fails the job.

```python
def run(context) -> int:
    try:
        config = parse_config(context)                        # InputError
        session, hierarchy = get_session_and_hierarchy(context)   # RunLevelError: launched at the wrong level
        ...                                                   # the wrapped tool, called unchanged
    except (InputError, RunLevelError) as err:
        log.error("%s", err)
        return 1
    ...                                                       # write back to Flywheel only after the compute succeeded
    return 0
```

- Create clients inside functions, from the context passed in, never at import time: importing a module must not depend on
  the gear environment, which is also what makes it unit-testable.
- The destination of a run is an analysis; `context.get_destination_parent()` is the container the user launched on.
  `run_level.py` accepts a session. For another level, change that one check and the README classification together.
- `run.py` stays this small: create the context, `init_logging()`, `sys.exit(run(context))`.
- Glue never calls `sys.exit()` / `exit()` except `run.py`: it raises. A mid-function exit inside the wrapped code goes in
  the bug ledger ([bug-protocol.md](bug-protocol.md)); do not edit it on sight.

## Results: `output/` and `session.info`

**Files** go only into `context.output_dir`: flat, at most 100, zip folders. Scratch goes to `context.work_dir`.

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

The write needs an `api-key` input and a role that may write ([gear-runtime.md](gear-runtime.md#how-a-gear-is-launched-and-what-follows)). If
additive is enough, `output/.metadata.json` needs neither.

## Image and requirements

See the `Dockerfile`: the wrapped tool's pins first, then the gear's, then `pip check`.

- Match the Python version the wrapped tool pins. Pin the base image by digest for reproducible builds.
- Apt-install only what the code needs, with `--no-install-recommends`.
- Do not touch the tool's pins. If the gear's pins (`flywheel-gear-toolkit`, `flywheel-sdk`) conflict, `pip check` says so:
  resolve it by choosing the gear-side version, not by editing the tool's.
- Model weights and atlases: `COPY` them or download at build time, pinned. Nothing is fetched at job time.
- Keep exactly the requirements files the Dockerfile installs, plus the test file. Files that disagree about a version are
  a bug waiting for the wrong one to be installed.

## Tests

`pip install -r requirements.txt` gives the tool's pins, the gear's and pytest; then `pytest`.

- `parse_config`: each refusal.
- `run()` with the toolkit's own context on a gear directory laid out as the platform does (`tests/test_main.py`): returns 1
  on a refusal and 0 on success; once the gear writes back, a refusal must write nothing.
- `merge_features` keeps other families and methods; `json_safe` handles NaN, inf and numpy types.
- The golden parity test, when the gear wraps someone's code.
- `tests/test_manifest.py` lints the manifest.

Use synthetic data. No real patient data in the repository.
