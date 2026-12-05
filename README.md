# Flywheel SDK gear template (retired)

Do not start new gears from this repository. Start them from the official Flywheel skeleton:
<https://gitlab.com/flywheel-io/scientific-solutions/gears/templates/skeleton> (MIT licensed).

## Starting a new D3b gear

1. Copy the skeleton into a new repository. Name it by the [D3b naming rules](docs/manifest.md#names), for example
   `fw-<tool>-<purpose>`.
2. Follow the skeleton's `README.md` and `CONTRIBUTING.md`: `uv` manages dependencies, and `pre-commit` runs lint, format and tests.
3. Fill in the manifest with the D3b values from [docs/manifest.md](docs/manifest.md): `label`, `maintainer` and
   `custom.flywheel.suite`.

The skeleton's `.gitlab-ci.yml` does not run on GitHub. Run its pre-commit hooks locally.

## What this template had that the skeleton does not

Nothing was ported into the skeleton, because it is Flywheel's repository. Each item below is dropped on purpose and stays
readable here.

| Item | Where | Why it is not carried over |
|---|---|---|
| Run-level check: refuses a launch that is not on a session, returns the subject and session labels | `gear_functions/run_level.py` | The skeleton leaves the run level to the gear. Copy this file if the gear runs at session level. |
| Config parser: frozen `GearConfig`, `InputError`, exit code 1 on refused input | `gear_functions/parser.py`, `gear_functions/main.py` | The skeleton has its own `parser.py` and `main.py`. Treat this one as a reference for the refusal pattern. |
| Manifest lint | `lint_manifest.py` | The skeleton's `gearcheck` pre-commit hook screens gears. The two were not compared check by check. |
| Guidance for wrapping existing code, the bug protocol, commit order and review checklist, build/debug/upload flow | `docs/` | The skeleton's `README.md` and `CONTRIBUTING.md` cover dependencies, lint and tests, not these. Read them here. |

## Dependency pins differ

The skeleton pins `flywheel-sdk>=22,<23` and uses the `fw-gear` package. This template pinned `flywheel-sdk==23.0.0` and
`flywheel-gear-toolkit==0.6.22`. Choose the pins for the new gear deliberately.
