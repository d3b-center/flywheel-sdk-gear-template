# Naming and the manifest

## Names

**Gear name** (`name` in `manifest.json`): lowercase letters, digits and `-`, no spaces, at most 100 characters.

- Put the parent suite or tool first, then the functionality: `<tool>-<purpose>`.
- Put `d3b-` first for gears D3b developed, and for gears modified for D3b-specific use.

| Gear name | Why |
| --- | --- |
| `deepliif-predict` | DeepLIIF is the parent package, IHC prediction is the functionality |
| `captk-coregistration` | CaPTk is the parent package, coregistration is the command the gear implements |
| `d3b-pyradiomics-feature-extraction` | pyradiomics is the parent package, feature extraction the function; D3b added Collage features, hence `d3b-` |
| `d3b-ped-auto-deface` | D3b-developed pretrained deep learning model for pediatric MRI de-facing |

**Repository name**: `fw-` followed by the gear name without its `d3b-` prefix (the GitHub organisation already says whose
it is). Examples: [`fw-deepliif-predict`](https://github.com/d3b-center/fw-deepliif-predict),
[`fw-captk-coregistration`](https://github.com/d3b-center/fw-captk-coregistration),
`fw-pyradiomics-feature-extraction` (a private repository; gear
`d3b-pyradiomics-feature-extraction`). Older repositories that kept the prefix, such as `fw-d3b-ped-auto-deface`, stay as
they are.

**Suite** (`custom.flywheel.suite`): use an existing suite so that like gears group together under one header in the
"Run Gear" dropdown of the Flywheel UI. Gears wrapping a package use the package's suite (`CaPTk` for CaPTk gears,
`HistomicsTK` for HistomicsTK gears); D3b-developed gears use `D3b`. Flywheel's own classification list (`Conversion`,
`Curation`, `Quality Assurance`, `Utility`, `Export`, `Report`, `Image Processing`, `Other`) does not contain these, so
the template's `.gitlab-ci.yml` sets `VALIDATE_CLASSIFICATION: "false"`: with `"true"` the `gearcheck` hook rejects them.

## Fields

The template's `manifest.json` is valid as shipped. Every placeholder contains `tool-purpose` or `upstream-`, so
`grep -rn "tool-purpose\|upstream-" .` finds what you have not replaced, including `DOCKER_IMAGE` in `.gitlab-ci.yml`.

The package is `gear_functions`, not the `fw_gear_<name>` the skeleton expects, so `gearcheck` prints two warnings and
passes: it expected the `pyproject.toml` name `fw-gear-<name>` and the package directory `fw_gear_<name>`. Keep
`name = "gear-functions"` in `pyproject.toml`: `gearcheck` fails when `.dockerignore` lacks the line
`!<name with _ for ->`, and that line is `!gear_functions`.

| Field | What to put |
| --- | --- |
| `label` | `D3b-TIRU - <Human Readable Name>`: short and unique, at most 100 characters; this is how the gear appears in the UI |
| `description` | 1-4 sentences, at most 5000 characters: what it computes, and what the inputs must already satisfy (registered? normalized? skull-stripped?). Clinicians read it |
| `author` | The authors of the wrapped tool; `D3b-TIRU` if D3b wrote it. Spell their name as they do |
| `maintainer` | `D3b-TIRU <flywheel@d3b.center>` |
| `url` | The wrapped tool's repository or documentation |
| `source` | **This gear's** repository |
| `cite` | The DOI, if the tool has one; empty string otherwise |
| `license` | The SPDX id of the wrapped tool's license (an OSI SPDX id or `Other`), matching the `LICENSE` file you add |
| `version` | `x.y.z`; see below |
| `command` | `python run.py` |
| `custom.gear-builder.category` | `analysis` writes a new analysis container; `utility` writes to the acquisition; also `converter`, `classifier`, `qa` |
| `custom.gear-builder.image` | `chop.flywheel.io/<name>:<version>`; check a sibling gear's manifest for the registry in use |
| `environment` | `PYTHONPATH`, `PATH`, `VIRTUAL_ENV` and `FLYWHEEL` as the template has them, plus any variable the tool needs: string values only. `PYTHONPATH` names the Python minor version of the image (`/venv/lib/python3.12/site-packages`). See [gear-runtime.md](gear-runtime.md#environment) |

### Inputs

- `base: "file"`, a `type.enum` (`nifti`, `dicom`, `tabular data`, ...), `optional`, and a description a clinician can follow.
- Key characters: `[A-Za-z0-9_-]` only. No dots, spaces or slashes.
- An input is one file. A directory (a DICOM series, a BIDS tree) comes as a zip that the gear unpacks into `work/`.
- An input that is optional but required *conditionally* (a brain mask needed only when a pre-processing option is on) is
  enforced in `parse_config` and said so in its description.
- `api-key` (`"base": "api-key"`) only if the gear needs the Flywheel client. Do not add `read-only`: it has no effect.

### Config

- Types: `string`, `integer`, `number`, `boolean`, `array`; no objects.
- Constraints: `enum`, `minimum`, `maximum`, and either `default` or `optional`, never both.
- Every default is **identical to the wrapped tool's own default**.
- Never a secret: config appears in `config.json` and in job views. Flywheel access goes through the `api-key` input.

### Version

`version` in the manifest, the Docker image tag and the tag in `custom.gear-builder.image` are the same string, and
`pyproject.toml` carries it too (`gearcheck` warns on a mismatch, and a test checks it). Bump all of them for every build
you upload: an uploaded version can be neither overwritten nor deleted. The package's `__version__` reads the manifest,
so code and README can cite the version without another copy. Also update the README's "Major gear version info".

## Check it

```bash
python lint_manifest.py          # the specification rules that are broken most often; also run by pytest
flyw gear --validate manifest.json   # the platform's own validator
pre-commit run --all-files           # the skeleton's hooks: gearcheck, ruff, hadolint, lints
```

`lint_manifest.py` covers the required keys, name and label limits, URL form of `url` and `source`, config types, `default`
vs `optional`, input key characters, string-only `environment`, image tag equal to `version`, and the category. It does
not check the license id, so read the specification for that. `gearcheck` validates the manifest against `fw-gear`'s schema
and checks that the image name equals `DOCKER_IMAGE`; it warns when the package or `pyproject.toml` name does not follow
the gear `name` (expected here, see above) or when the `pyproject.toml` version differs from the manifest's. Run all
three before every build.
