# Tracked-files guard

Gear repositories must not track imaging data, archives, run-time config or Flywheel API keys.
`scripts/check_tracked_files.py` (standard library only) reads `git ls-files` and prints one line per hit, with the path
and the rule, never the matched text.

| Rule | Matches |
| --- | --- |
| Imaging data | `.dcm`, `.dicom`, `.ima`, `.nii`, `.nii.gz`, `.mgz`, `.mgh`, `.mha`, `.mhd`, `.nrrd`, `.nhdr`, `.svs`, `.ndpi`, `.scn`, `.mrxs`; `.tif`/`.tiff` over 1 MB |
| Archive | `.zip`, `.tar`, `.tgz`, `.gz`, `.bz2`, `.xz`, `.7z`, `.rar` |
| Run-time config | `config.json` at the repo root, `.env`, `*.pem`, `id_rsa*` |
| Flywheel API key | `<site>.<domain>[:<port>]:<token>` (letters and digits, 20+ characters) in a text file; binary files are judged by name only |

A key that was ever committed is compromised: revoke it in Flywheel, then remove it.

## Run it locally

From the root of a gear repository: `python path/to/check_tracked_files.py`. Exit status 1 means at least one hit.

## Run it in CI

Add `.github/workflows/guard.yml` to the gear repository:

```yaml
on: pull_request
jobs:
  guard:
    uses: d3b-center/flywheel-sdk-gear-template/.github/workflows/tracked-files-guard.yml@main
```

The workflow takes no secrets. Its optional `ref` input picks the template ref the script is fetched from (default
`main`).

## Opt out

- A test fixture: list path globs, one per line (`#` comments), in `.tracked-files-allow` at the repo root. Listed paths
  are skipped by every rule.
- A single line that looks like a key but is not: end it with `# keyguard: allow`.

## Secret scanning on commit

`.pre-commit-config.yaml` also runs [gitleaks](https://github.com/gitleaks/gitleaks) (hook `gitleaks`), which scans
staged changes for credentials of any kind.
