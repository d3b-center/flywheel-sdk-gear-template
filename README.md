# Flywheel SDK gear template

General gear description: what it computes, from which input, in a few sentences. Link the wrapped tool.

> **Template notice. Delete this block when you create a gear from this template.**
>
> This repository is a GitHub template for D3b Flywheel gears that wrap existing code. It follows Flywheel's official
> [gear skeleton](https://gitlab.com/flywheel-io/scientific-solutions/gears/templates/skeleton) (MIT: `uv`, `pre-commit`,
> `fw-gear`) and adds the D3b parts: naming and manifest rules, the run-level check, the refusal pattern,
> `lint_manifest.py` and `docs/`. Click **Use this template**, name the new repository `fw-<tool>-<purpose>` (see
> [naming](docs/manifest.md#names)), then:
>
> 1. **Wrapping an existing repository?** Read [docs/converting-a-repo.md](docs/converting-a-repo.md) first and make the
>    golden baseline of its outputs before you change anything.
> 2. **Manifest.** Fill in `manifest.json` and run `grep -rn "tool-purpose\|upstream-" .` until nothing is left: that
>    includes `DOCKER_IMAGE` in `.gitlab-ci.yml`, which must equal the manifest's image without its tag
>    ([docs/manifest.md](docs/manifest.md#fields)). Then `python lint_manifest.py` and
>    `flyw gear --validate manifest.json`.
> 3. **Image.** Put the wrapped tool's pins, verbatim as exact `==` pins, in `pyproject.toml` `dependencies`, then
>    `pre-commit run pyproject_export --files pyproject.toml`. The base image is Python 3.12: if the tool needs another,
>    change the `Dockerfile`, `requires-python` and `PYTHONPATH` in the manifest `environment` together.
> 4. **Code.** Replace the placeholder in `gear_functions/main.py` with the call into the tool. Add the checks your inputs
>    need to `gear_functions/parser.py`. Keep `gear_functions/run_level.py` and the README classification below in line
>    with the level the gear runs at. Change `tests/` along with any input or option you rename.
> 5. **Test.** `uv venv && source .venv/bin/activate && uv sync && pre-commit install`, then `pytest`
>    ([CONTRIBUTING.md](CONTRIBUTING.md)).
> 6. **Docs.** Replace this README with the gear's own: keep the sections below. Add a `LICENSE` that matches the manifest.
> 7. **Clean up.** Delete this block. Delete `docs/` too if you would rather link to the template's than carry a copy. Keep
>    `LICENSE-skeleton`: it is the MIT notice for what the template took from the skeleton.
>
> | Page | Read it for |
> | --- | --- |
> | [docs/gear-runtime.md](docs/gear-runtime.md) | what a gear is at run time, how it is launched, which docs disagree |
> | [docs/manifest.md](docs/manifest.md) | gear and repository names, every manifest field, the lint |
> | [docs/converting-a-repo.md](docs/converting-a-repo.md) | wrapping someone's code without changing it: ground rules, recon, mapping, golden baseline |
> | [docs/bug-protocol.md](docs/bug-protocol.md) | what to do when the wrapped code has a bug |
> | [docs/gear-code.md](docs/gear-code.md) | the layout, parser, run level, exit codes, `session.info`, image, tests |
> | [docs/build-test-upload.md](docs/build-test-upload.md) | build, run locally, debug a failed job, upload |
> | [docs/commits-and-review.md](docs/commits-and-review.md) | commit order, review checklist, definition of done, hand-off |

## Classification

_Category:_ [Analysis or Utility, as in `custom.gear-builder.category`]

_Gear Level:_ [the level(s) the gear is designed to run at]

- [ ] Project
- [ ] Subject
- [x] Session
- [ ] Acquisition
- [ ] Analysis

## Main functionality

Detailed description of gear functions. Include relevant links to sources and frameworks. Use separate sub-headings as
needed to describe different stages or functions.

## Dependencies

List the required packages and the Python version, and what the wrapped tool is pinned to.

## Required Inputs

- `input-file`: input description

## Optional Inputs

- `input_name`: input description

If none, write None

## Input requirements

The preprocessing the inputs **must** already have (registration, normalization, labels), and what the gear checks and
refuses (exit code 1, reason in the log).

## Configuration

- **output_file_name** (defaults to `output.csv`): config description

If none, write None

## Usage

See the main pipeline components and execution in `gear_functions/main.py` and `run.py`.

The gear will:

1. check the inputs against the requirements above;
2. [what it computes];
3. write the outputs below[ and set the results in the session metadata].

## Outputs

- `output_name`: output description

If none, write None

## Limitations

Describe any limitation that would be useful for the user to know.

- If the gear writes `session.info`: it needs a role that may write. Launched by a gear rule, the gear runs with the rule's
  role, which defaults to read-only: give the rule a read-write role.

## Session metadata schema

Only if the gear writes `session.info`: describe the record and link `session.info.features_schema.yaml`
(see [docs/gear-code.md](docs/gear-code.md#results-output-and-sessioninfo)). Otherwise delete this section.

## Development

```sh
uv venv && source .venv/bin/activate && uv sync
pre-commit install
pytest
```

Local runs, debugging and upload: [docs/build-test-upload.md](docs/build-test-upload.md). If the gear wraps someone's
code, say how the golden values in `tests/golden/` are regenerated.

## Major gear version info

**v<version>** - first version: [what it does, and the commit of the wrapped tool it matches].
