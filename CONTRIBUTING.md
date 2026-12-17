# Contributing

## Getting started

1. Follow instructions to [install
   uv](https://docs.astral.sh/uv/getting-started/installation/#installing-uv).
2. Follow instructions to [install pre-commit](https://pre-commit.com/#install)

After cloning the repo:

1. Run `uv venv && source .venv/bin/activate && uv sync` to install project and all
   dependencies (see __Dependency management__ below)
2. Run `pre-commit install` to install pre-commit hooks (see __Linting and Testing__
   below)

## Dependency management

This gear uses [`uv`](https://docs.astral.sh/uv/) to manage dependencies, develop, build
and publish.

### Dependencies

Dependencies are listed in the `pyproject.toml` file.

#### Managing dependencies

* Adding: Use `uv add [--group dev] <dep>`
* Removing: Use `uv remove [--group dev] <dep>`
* Updating: Use `uv sync --upgrade <dep>` or `uv sync --upgrade` to update all deps.
  * Can also not update development dependencies with `--no-dev`
  * Update dry run: `--dry-run`

#### Using a different version of python

`uv` manages virtual environments and can create one with a specific version of Python,
however that version must be installed on the machine (or installable via `uv python
install <version>`).

Pick the Python version when creating the venv:

```bash
uv venv --python 3.12
# or point at a specific interpreter:
uv venv --python /path/to/python
```

Make sure your `Dockerfile` is configured to use the same Python version as the one
specified in your `uv` environment.

## Linting and Testing

Local linting and testing scripts are managed through
[`pre-commit`](https://pre-commit.com/).  Pre-commit allows running hooks which can be
defined locally, or in other repositories. Default hooks to run on each commit:

* pyproject_export: Export python dependencies from `pyproject.toml` to
  `requirements.txt` with `uv`.
* gearcheck: Screen/fix common problems in flywheel gears.
* eolfix: Fix text files (i.e.: any source code) to enforce LF line endings and to
  ensure a single LF at EOF (no more, no less).
* hadolint: Lint Dockerfile to enforce best practices with hadolint. Uses shellcheck
  under the hood to lint the RUN instructions as well.
* jsonlint: Lint JSON files for syntax, uniform indentation and style with jsonlint.
  Formats .json files in-place to consistently use 2 spaces for indentation.
* linkcheck: Check text files for dead links with a custom qa-ci script `linkcheck.py`.
* markdownlint: Lint markdown files for syntax, line length, style and more with
  `markdownlint`.
* yamllint: Lint YAML files for syntax, uniform indentation and style with yamllint.
* ruff_format: Format python code with ruff to ensure uniform whitespace and style.
* ruff: Format python code with `ruff` to ensures uniform whitespace and style. You can
  define the configuration in the `pyproject.toml`, in the `tool.ruff` section.
* ruff_tests: Lint python tests using less strict defaults with static analyzer `ruff`.
* pytest: Build the Gear Docker image and run python tests and report code coverage with
  `pytest`.

These hooks will all run automatically on commit, but can also be run manually or just
be disabled.

More hooks can be enabled upon need. List of available
[hooks](https://gitlab.com/flywheel-io/tools/etc/qa-ci#table-of-contents).

### pre-commit usage

* Run hooks manually:
  * Run on all files: `pre-commit run -a`
  * Run on certain files: `pre-commit run --files test/*`
  * Run a specific pre-commit hook (`pytest` in this case):
    `pre-commit run --all-files pytest`
* Update (e.g. clean and install) hooks: `pre-commit clean && pre-commit install`
* Disable all hooks: `pre-commit uninstall`
* Enable all hooks: `pre-commit install`
* Skip a hook on commit: `SKIP=<hook-name> git commit`
* Skip all hooks on commit: `git commit --no-verify`

## Adding a contribution

Every contribution should be associated with a ticket on the GEAR JIRA board, or be a
hotfix.  You should contribute by creating a branch titled with either
`hotfix-<hotfix_name>` or `GEAR-<gear_num>-<description>`.  For now, other branch names
will be accepted, but soon branch names will be rejected if they don't follow this
pattern.

When contributing, make a Merge Request against the main branch.

### Merge requests

The merge request should contain:

1. Your relevant change
2. Tests for new or changed behavior

__Write the MR title with the Jira key in front__ (e.g. `GEAR-999: fix dicom-modality
regression`). When the MR is squashed and merged, that title becomes the commit title —
and that's what the release pipeline scrapes to build the release notes.

#### Release notes are auto-generated

Gears keep a hand-written `CHANGELOG.md`, as described in [docs/release.md](docs/release.md); it is separate from
the generated notes below.

You don't need to maintain the generated release notes. When a release pipeline runs, the
`release:mr` job in [qa-ci](https://gitlab.com/flywheel-io/tools/etc/qa-ci) walks every
commit between the last tag and `HEAD`, extracts the commit title and any `GEAR-XXXX` /
`FLYW-XXXX` Jira keys, and writes the changelog into the release MR description. That
same content becomes the GitLab Release on the project's __Deploy → Releases__ page, and
(when `AUTO_RELEASE_NOTES` is enabled) is enriched by Claude.

What this means for contributors:

* __Lead each commit / MR title with the Jira key.__ The auto-changelog grabs the title
  verbatim and links the ticket.
* __Don't edit `docs/release_notes.md`.__ It's a stale leftover from the template; the
  pipeline ignores it.
* If you need narrative context the commit titles can't carry (migration notes,
  breaking changes), add it to the release MR description above the auto-generated
  changelog block.
