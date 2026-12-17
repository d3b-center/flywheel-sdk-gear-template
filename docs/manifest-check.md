# Manifest check for gear repositories

`.github/workflows/manifest-check.yml` is a reusable workflow that fails when a gear repository's root `manifest.json`

- is missing or is not valid JSON (the error names the line),
- lacks `name`, `version`, `label`, `author`, `license`, `source`, `url` or `custom.flywheel.suite`, or has one empty,
- has version `0.0.0`.

Add this to `.github/workflows/manifest.yml` in the gear repository:

```yaml
on: [push, pull_request]
jobs:
  manifest:
    uses: d3b-center/flywheel-sdk-gear-template/.github/workflows/manifest-check.yml@main
```

The workflow takes `lint_manifest.py` from this repository's `main` and runs
`python lint_manifest.py --required manifest.json`; run the same command locally. Without `--required` the script runs
the full template lint (config, inputs, image tag), which `flyw gear --validate` complements.
