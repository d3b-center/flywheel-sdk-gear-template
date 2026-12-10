# Turning an existing repository into a gear

You are converting working code that someone else wrote and trusts. **Their code is the product; the gear is a thin,
tested wrapper around it.** The D3b gear `fw-plgg-atlas-pheno-feature-extraction`, converted from
[plgg-atlas-phenotyping](https://github.com/d3b-center/plgg-atlas-phenotyping), is the pattern to follow: `run()` returns
an exit code, a typed `InputError`, a frozen-dataclass config, a merge-safe `session.info` write, a golden parity test
against upstream, small commits. The code in this template is the same skeleton.

## Ground rules

1. **Wrap, don't rewrite.** All new code goes in new files: `run.py`, `gear_functions/{main,parser,run_level}.py` (and
   `session_info.py`, `util.py` when needed), the manifest, Dockerfile, tests and README. The wrapped modules are imported,
   or copied verbatim, never "tidied".
2. **Smallest complete change.** Take the first option that fully works:
   1. Leave their code untouched and call it from the glue.
   2. Call the function underneath their `argparse` / `click` / `__main__` with values from `config.json`.
   3. A tiny edit to their code, only if it cannot run non-interactively otherwise (hardcoded path, import-time side
      effect, prompt).
   4. Never refactor, rename, reformat, reorder imports, upgrade a dependency "while you are there", or change their layers
      and conventions.
3. **Scope before you edit.** List every place a change reaches: callers (grep them), tests, fixtures, config, entry points,
   README. Be lazy about the solution, never about the change: finish every part the change needs.
4. **No abstraction nobody asked for.** No plugin systems, base classes or options "for later". Deletion beats addition.
5. **Never cut:**
   - validation at trust boundaries: a gear receives user-supplied files, so check type, emptiness, shape/grid and labels,
     then refuse with a clear message;
   - error handling that prevents data loss: never clobber other `session.info` entries;
   - security: no API keys, tokens, PHI or cohort IDs in the repository, image, config or logs;
   - anything the owner asked for.

   Code you move or merge **keeps its validation and error handling**.
6. **Lazy code without its check is unfinished.** Ported logic gets a parity test (below). New non-trivial glue (a
   parser, a merge, a branch) gets one small test. Trivial glue needs none.
7. **Comments:** only the *why* the code cannot show, one line. A shortcut with a known limit is commented
   `shortcut: <the limit>, <when to upgrade>`.
8. **Ask only what you cannot resolve** from the repository or sibling gears: run level, which pipeline stage is the gear,
   who may write to Flywheel, the image registry. For everything else pick the conventional default and say so.

## Recon (read-only, no edits yet)

Read the whole path the gear will run, then write down:

1. **Unit of work.** A repository is usually several jobs (`registration/`, `eor/`, `risk_stratification/`,
   `run_all.py`). A gear is
   **one job on one container**. Pick the per-subject or per-session stage: cohort-level statistics do not belong in a
   session-level gear. (`plgg-atlas-phenotyping` became a gear that takes only its 272-feature extraction.) Confirm with
   the code's owner when ambiguous.
2. **Entry point and call graph** from entry to output; every `sys.argv`, `argparse`, environment variable and YAML/JSON
   config read.
3. **Inputs:** each file the code reads, its format (Flywheel file type: `nifti`, `dicom`, `tabular data`, ...),
   required or optional.
4. **Outputs:** each file written; count and size (at most 100 files, no folders); what should also be written to `session.info`.
5. **Runtime:** Python version (`.python-version`, `pyproject.toml`), pinned dependencies (`uv.lock`, `requirements*`),
   system libraries, GPU, network at run time, model weights and atlases with their licenses.
6. **Side effects at import time** (clients, config reads, `os.chdir`, global state), `input()` prompts, absolute or hardcoded
   paths, `print`s, `exit()` / `sys.exit()` calls.
7. **Tests that exist**, and whether they pass **before you touch anything**. Run them and record the result.
8. **Upstream identity:** repository URL, commit hash (`git rev-parse --short HEAD`), version, license. These go in the
   manifest and the golden file.
9. **Suspected bugs** go in a ledger ([bug-protocol.md](bug-protocol.md)). Do not fix on sight.

## Mapping the repository onto the gear

| The repository has | The gear gets |
| --- | --- |
| CLI flags, YAML options | manifest `config` (types and rules in [manifest.md](manifest.md)). Parse them in `parser.py` and call their function; do not edit their argparse |
| An input file path | manifest `inputs.<Name>` with `base: "file"`, `type.enum`, `optional` and a description a clinician can follow |
| An input *directory* (DICOM series, BIDS) | A zip input, unpacked into `work/`. Do not invent folder inputs |
| Hardcoded or relative output paths | `context.output_dir` (flat). Scratch goes to `context.work_dir`. Outputs are CSV, NIfTI, JSON or PNG; zip anything else |
| Bundled data (atlas, templates) | `COPY` into the image if small and licensed for it (the atlas gear ships its atlas tables inside `gear_functions/atlas/`). Fetch large weights **at build time**, pinned by hash. Run-time network needs `"capabilities": ["networking"]` and is not guaranteed |
| Secrets, tokens | Never in config. Flywheel access only through the `api-key` input |
| Randomness | Keep upstream's seed; expose a `seed` config only if upstream had one |
| `print` | `logging`, plus a boolean `debug` config (default `false`). Keep logs at most 1 MB (ideally 10 KB): log per N iterations, not per voxel |
| `sys.exit` / `exit` mid-function | Raise a typed error (`InputError`), catch it once in `run()`, `return 1` |
| A notebook only | Ask the owner. Extracting cells into a function is a code change they should approve |
| A multi-stage `run_all.py` | One gear per stage, unless the owner says otherwise |

## Bringing their code in

Record the upstream commit either way.

- **A. Port verbatim** into `gear_functions/`. Right for scripts and notebooks, or when you must trim. One module per commit,
  message "Port X from <repo>". Add a one-line header, `# Ported from <repo>@<short-hash>/<path>`. No edits in the port
  commit; the only changes allowed later are the package paths of imports.
- **B. Install the repository, pinned**: a `git+<url>@<commit>` dependency in `pyproject.toml` (hatchling then needs
  `allow-direct-references = true` under `[tool.hatch.metadata]`). Their repository stays 100% untouched. Right when it
  is already an installable package; the gear imports it.

Prefer B when possible: it is the smallest change. Use A when the code is not importable or the owner wants a
self-contained gear. Their dependency pins go in `pyproject.toml` as exact `==` pins, verbatim from their lock or
requirements file; never edit them to suit the gear.

## Baseline first, before any code changes

Run the owner's original code on a small, representative input and save its outputs as the golden reference:
`tests/golden/upstream_<thing>.json`, with `make_golden.py` to regenerate it and `cases.py` for the inputs. The atlas gear's
`tests/golden/` is the example. The golden file records its source:

```json
{"_source": {"repository": "<repo>", "commit": "<short-hash>", "version": "<x.y.z>"}}
```

The gear's test then runs the *ported or wrapped* function on the same input and asserts the same columns in the same
order, with `pytest.approx(expected, rel=1e-6, abs=1e-9)`. Without this baseline you cannot tell a fix from a regression.
Use synthetic inputs: no real patient data in the repository.

Then port or wrap with **no behaviour changes**, running the golden test after each step. A bug fix is a separate, justified
deviation from this baseline: see [bug-protocol.md](bug-protocol.md).
