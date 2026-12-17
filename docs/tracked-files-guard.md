# Tracked-files guard

Gear repositories must not track imaging data, archives, run-time config or Flywheel API keys.
`scripts/check_tracked_files.py` (standard library only) reads `git ls-files` and prints one line per hit, with the path
and the rule, never the matched text.

| Rule | Matches |
| --- | --- |
| Imaging data | `.dcm`, `.dicom`, `.ima`, `.nii`, `.nii.gz`, `.mgz`, `.mgh`, `.mha`, `.mhd`, `.nrrd`, `.nhdr`, `.svs`, `.ndpi`, `.scn`, `.mrxs`; `.tif`/`.tiff` over 1 MB |
| Archive | `.zip`, `.tar`, `.tgz`, `.gz`, `.bz2`, `.xz`, `.7z`, `.rar` |
| Run-time config | `config.json` at the repo root, `.env`, `*.pem`, `id_rsa*` |
| Flywheel API key | `<site>.<domain>[:<port>][:__force_insecure]:<token>` in any tracked file, binary or text; on a `.flywheel.io` host any token of 20+ characters of `A-Z a-z 0-9 _ -`, on any other host the token must also mix letters and digits |
| Not scanned | A file over 5 MB (other than one already named above) is reported as `<path>: not scanned (over 5 MB)`; opt it out in the allowlist if it is meant to be tracked |
| Unreadable | A tracked file that cannot be read is reported as `<path>: unreadable` |

File extensions and names are compared case-insensitively. Name rules apply even to a tracked file that is missing from
disk or is a dangling symlink. A tracked directory symlink or submodule is not read for keys.

The key pattern allows a host prefix such as `FW_chop.flywheel.io:...` and `_` in host labels. It does not detect a
bare-IP or `localhost` host (`127.0.0.1:...`);
[gitleaks](https://github.com/gitleaks/gitleaks) is the backstop for those.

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

The workflow takes no secrets. It downloads the script from the template at its optional `ref` input (default `main`, so
callers get fixes). To pin the script, pass a commit sha:

```yaml
jobs:
  guard:
    uses: d3b-center/flywheel-sdk-gear-template/.github/workflows/tracked-files-guard.yml@main
    with:
      ref: <commit sha>
```

## Opt out

- A path: a gear that needs to track a fixture creates `.tracked-files-allow` at its repo root (the template does not
  ship one). One glob per line, blank lines and `#` comments ignored. Listed paths are skipped by every rule.
- A single line that looks like a key but is not: end it with `# keyguard: allow`. The marker must be the last thing
  on the line; a marker earlier in the line, or inside a string, does not count.

Globs use Python's `fnmatch` on the path as `git ls-files` prints it (relative to the repo root, `/` separators, case
sensitive). `*` and `?` also match `/`; bracket classes (`[abc]`, `[!x]`) work; there is no `**` special case.
An entry that matches every one of a typical set of paths, one per rule (`a.dcm`, `b.zip`, `config.json`, `a/b.pem`,
`a.py`), such as `*`, `*.*` or `[!.]*`, is rejected with exit status 2. The allowlist lives in the repository being
checked, so review its entries like code.

| Entry | Skips |
| --- | --- |
| `tests/data/*` | everything under `tests/data/`, including `tests/data/sub/x.dcm` |
| `tests/fixtures/x.dcm` | that one file |
| `*.dcm` | every `.dcm` file at any depth, including `a/b/c/x.dcm` |
| `**/*.dcm` | `.dcm` files in a subdirectory only; a root `x.dcm` is not skipped |
| `/tests/data/*` | nothing (a leading `/` never matches) |
| `tests/data/` | nothing (a trailing `/` never matches a file) |
| `!keep` | nothing but a file literally named `!keep` |

## Secret scanning on commit

`.pre-commit-config.yaml` also runs [gitleaks](https://github.com/gitleaks/gitleaks) (hook `gitleaks`), which scans
staged changes for credentials of any kind.
