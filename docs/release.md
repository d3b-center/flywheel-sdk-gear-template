# Release

The version lives in `manifest.json`. The image tag in the manifest, the top released heading of `CHANGELOG.md` and the
git tag are derived from it by `scripts/version.py`. Gears must read their version from the manifest (or this script's
output): the package is copied into the image, not pip-installed, so package metadata always reports the default.

## Set up

Copy `CHANGELOG.md.template` to `CHANGELOG.md` and keep notes under `## [Unreleased]` as you work.

## Release

1. `python scripts/version.py bump patch` (or `minor`, `major`). It rewrites `version` and the image tag in
   `manifest.json`, `pyproject.toml` and `uv.lock` (the template tests require all three to agree) and adds `## [X.Y.Z] - date` under Unreleased, so the notes you collected belong to the release.
2. Review the diff, then commit it: `git commit -am "Release X.Y.Z"`.
3. Tag and push: `git tag vX.Y.Z && git push origin main vX.Y.Z`.
4. CI runs `python scripts/version.py check --tag "$TAG"` (`$TAG` is the pushed tag, for example `$CI_COMMIT_TAG`) and
   fails on any mismatch, so the image is only built and uploaded from a tag that equals the manifest version.

`check` also fails while the manifest still says `0.0.0`. Run it without `--tag` on every pull request.
