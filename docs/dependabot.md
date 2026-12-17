# Dependabot

Dependabot opens weekly pull requests that bump GitHub Actions versions, the base image digest on `Dockerfile` `FROM`
lines, and Python pins. For `github-actions` and `uv` or `pip`, minor and patch updates arrive together in one weekly
pull request, and a major update gets its own. For `docker`, only patch updates are grouped and minor and major tag
bumps are ignored; per Dependabot's options reference, an update that matches no group is opened on its own.

## Enable it on a gear

Dependabot reads only the repo's own `.github/dependabot.yml`, so enabling it per gear means copying one file:

```bash
mkdir -p .github && cp templates/dependabot.yml .github/dependabot.yml
```

Commit it to the gear's default branch. Delete an ecosystem block the gear does not use (a gear without a `Dockerfile`
needs no `docker` block).

## Python pins: `pip` or `uv`, never both

| The gear has | Use | Dependabot bumps |
| --- | --- | --- |
| `requirements.txt` only | `pip` (the template's default) | the pins in `requirements*.txt` |
| `pyproject.toml` and `uv.lock` | `uv` (commented out in the template: uncomment it, delete the `pip` block) | the pins in `pyproject.toml` and `uv.lock` |

Dependabot's `pip` ecosystem does not update `uv.lock`, so a gear that keeps `uv.lock` as its source needs `uv`. This
repo does, and its own `.github/dependabot.yml` has the `uv` block. In such a gear the requirements files that the image
installs are exports of `pyproject.toml` and `uv.lock`, and Dependabot does not regenerate them. On a Dependabot `uv`
pull request, run `pre-commit run pyproject_export --files pyproject.toml` on its branch (see
[gear-code.md](gear-code.md)) and commit the regenerated `requirements.txt` and `requirements-dev.txt` before merging.
Nothing on GitHub runs the hook, so merging a Dependabot `uv` pull request without this step leaves the image on the old
pins, with no error.

## Pin a base image by digest

Dependabot refreshes a digest only when the `FROM` line has one, so pin it first. Look up the digest of the tag (run
`docker login` first if you get a 429):

```bash
docker buildx imagetools inspect flywheel/python:3.12-wolfi-build | sed -n 's/^Digest: *sha256://p'
```

and put it on the `FROM` line:

```dockerfile
FROM flywheel/python:3.12-wolfi-build@sha256:<hex> AS base
```

Without `@sha256:`, the `docker` block opens no pull requests for this base image: Docker Hub has no `3.12.x` tags for
`flywheel/python:3.12-wolfi-build`, and Dependabot only compares tags with the same suffix. This repo's own `Dockerfile`
is not pinned by digest, so the `docker` block here has nothing to update until someone pins it.

## Python versions

The config ignores major and minor tag bumps for `FROM` lines, so Dependabot never moves a base image from
`python:3.12` to `3.13` on its own. Changing the Python minor version is a deliberate edit, made in one change:

1. Change the places that control the build and CI, so that they all name the same version:
   - the `FROM` tag in `Dockerfile`, together with its `@sha256:` digest (look up the digest of the new tag with the
     command above: Docker ignores the tag when a digest is present, so the old digest keeps building the old image);
   - `requires-python` in `pyproject.toml`;
   - `environment.PYTHONPATH` in `manifest.json` (`/venv/lib/python3.12/site-packages`);
   - the CI variable `PYVER` in `.gitlab-ci.yml`;
   - `uv venv --python 3.12` in `CONTRIBUTING.md`.

   Prose mentions of the version (`README.md`, `docs/gear-code.md`, `docs/manifest.md`) are not read by the build;
   update them in the same pull request.
2. Run `pre-commit run pyproject_export --files pyproject.toml`. It runs `uv lock`, which fails if a pinned package has
   no release for the new version, and re-exports the requirements files.
3. Rebuild the image and run the tests.

Dependabot then refreshes the digest and opens a 3.13 patch update only once Docker Hub has a `3.13.N-wolfi-build` tag.
