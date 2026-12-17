# Manifest check for gear repositories

`.github/workflows/manifest-check.yml` is a reusable workflow that fails when a gear repository's root `manifest.json`

- is missing or is not valid JSON (for a syntax error the message names the line and column),
- lacks `name`, `version`, `label`, `description`, `author`, `license`, `source`, `url`, `config`, `inputs` or
  `custom.flywheel.suite`, has a string one empty or not a string, or has `config` or `inputs` that is not an object
  (`{}` is valid for both),
- has a `name` other than lowercase letters, digits and `-` (at most 100 characters),
- has version `0.0.0` (also written `v0.0.0`; a prerelease such as `0.0.0-rc1` is accepted).

Add this to `.github/workflows/manifest.yml` in the gear repository:

```yaml
on: [push, pull_request]
jobs:
  manifest:
    permissions:
      contents: read
    uses: d3b-center/flywheel-sdk-gear-template/.github/workflows/manifest-check.yml@main
```

The workflow takes `lint_manifest.py` from this repository's `main` and runs
`python lint_manifest.py --required manifest.json`; run the same command locally. Without `--required` the script runs
the full template lint (config, inputs, image tag), which `flyw gear --validate` complements.
