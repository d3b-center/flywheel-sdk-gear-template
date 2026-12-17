# Release

The version lives in `manifest.json`. The image tag in the manifest, the top released heading of `CHANGELOG.md` and the
git tag are derived from it by `scripts/version.py`. Gears must read their version from the manifest (or this script's
output). Gears built from older templates copy the package into the image without installing it, so a package
metadata lookup returns the default version. In this template the package is installed editable, so its metadata comes
from `pyproject.toml`, which `bump` keeps in step with the manifest.

## Set up

Copy `CHANGELOG.md.template` to `CHANGELOG.md` and keep notes under `## [Unreleased]` as you work.

## Release

1. Fill `## [Unreleased]` in `CHANGELOG.md` with the notes for this release, then run
   `python scripts/version.py bump patch` (or `minor`, `major`). It rewrites `version` in `manifest.json`,
   `pyproject.toml` and the gear's own entry in `uv.lock`, and the tag of the image in `manifest.json`
   (`custom.gear-builder.image`). It inserts `## [X.Y.Z] - date` (UTC) right under `## [Unreleased]`, so the notes
   you collected belong to the release and Unreleased is left empty. Bumping with no notes is allowed; the empty
   release shows in the diff. The README's "Major gear version info" line is still edited by hand
   ([build-test-upload.md](build-test-upload.md), [manifest.md](manifest.md)). Nothing is written if any file, or
   the top released changelog heading, is out of step or `## [X.Y.Z]` already exists.
   `bump` moves everything under `## [Unreleased]` into the new release, including empty subsection headings (the script
   does not strip them): delete the empty ones from the release entry and add the headings you need back under
   `## [Unreleased]` for the next release.
2. Review the diff, then commit it:
   `git add manifest.json pyproject.toml uv.lock CHANGELOG.md README.md && git commit -m "Release X.Y.Z"`.
3. Tag and push: `git tag vX.Y.Z && git push origin main vX.Y.Z`.
4. Add this command to the gear's tag pipeline, before the image is built and uploaded, so a tag that differs from
   the manifest version fails the pipeline (`$CI_COMMIT_TAG` is the pushed tag in GitLab CI):
   `python scripts/version.py check --tag "$CI_COMMIT_TAG"`. The template's own `.gitlab-ci.yml` does not run it.

`check` compares the manifest version with `pyproject.toml`, the gear's entry in `uv.lock`, the image tag, the top
released `CHANGELOG.md` heading and the tag if given. It fails while the manifest still says `0.0.0`, prints one line
per problem and nothing on success. Run it without `--tag` on every pull request. Both commands accept
`--root DIR` after the subcommand.

Link reference lines at the bottom of the changelog (`[1.2.3]: https://...`) are not maintained by the script; the
template has none.
