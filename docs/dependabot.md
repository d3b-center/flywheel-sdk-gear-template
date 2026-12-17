# Dependabot

Dependabot opens weekly pull requests that bump GitHub Actions versions, base images in `Dockerfile` `FROM` lines, and
Python pins in `requirements.txt`, `requirements-dev.txt` and `pyproject.toml`. Minor and patch updates of one
ecosystem arrive together as a single pull request; a major update gets its own.

## Enable it on a gear

Dependabot reads only the repo's own `.github/dependabot.yml`, so enabling it per gear means copying one file:

```bash
mkdir -p .github && cp templates/dependabot.yml .github/dependabot.yml
```

Commit it to the gear's default branch. Delete an ecosystem block the gear does not use (a gear without a `Dockerfile`
needs no `docker` block). In this repo the copy in `.github/dependabot.yml` differs from the template only in its first
comment line.

## Pin a base image by digest

Dependabot refreshes a digest only when the `FROM` line has one. Pin the tag and its digest:

```bash
docker buildx imagetools inspect flywheel/python:3.12-wolfi-build | sed -n 's/^Digest: *//p'
```

```dockerfile
FROM flywheel/python:3.12-wolfi-build@sha256:<digest> AS base
```

Each later bump rewrites both the tag and the digest. Without `@sha256:`, a moving tag is not pinned and gets no digest
bump.

## Python versions

The config ignores major and minor tag bumps for `FROM` lines, so Dependabot never moves a base image from
`python:3.12` to `3.13` on its own. Changing the Python minor version is a deliberate edit: change the `FROM` tag and
`requires-python` in `pyproject.toml`, check that every pinned wheel exists for the new version, then rebuild and test.
Dependabot then keeps patch updates and the digest current.
