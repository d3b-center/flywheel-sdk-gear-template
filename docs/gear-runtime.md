# What a gear is at run time

Design for these facts before writing code. Sources: the Flywheel docs (gear-based workflow, Gear Specifications,
Gear Building Tutorial parts 3-9) and the fw-gear specification v0.3.0.

## Package

A container with `/flywheel/v0/` holding `manifest.json` and an entry point: a `run` executable, or the manifest
`command`. The manifest `command` overrides the Dockerfile `ENTRYPOINT`; this template starts `run.py` from both
(`python run.py` from the working directory `/flywheel/v0` in the manifest, the absolute path in `ENTRYPOINT`).

## Directory at run time

`input/` and `output/` are cleared at launch; do not remove `output/`.

```text
/flywheel/v0/
├── manifest.json
├── config.json            written by the engine: "config" (options), "inputs" (per input: location.path/name,
│                          object.info/type/modality/tags), "job.id" only if custom.flywheel.show-job
├── input/<input-name>/<whatever-filename-the-user-chose>
├── output/                only files here come back; flat (no folders: zip them); max 100 files; optional .metadata.json
└── work/                  scratch
```

Never hardcode an input filename. Find the file by its input name: `context.config.get_input_path("input-file")`.

## Environment

Variables set only in the Dockerfile do **not** reach the job. Re-declare them in the manifest `environment` (string
values only). Only `PATH` is set by default. `flyw gear build` rewrites `environment` with every variable of the image
(base-image noise such as `GPG_KEY`, `PWD`, `PYTHON_SHA256`) unless you pass `--no-update-env`; the scripts in this
repository do, so the minimal `environment` of the manifest stays as written.

## Exit codes

0 is success, non-zero is failure. Log a clear message *before* a non-zero exit. An uncaught exception is logged with its
traceback and fails the job.

## Run level

An analysis gear's destination is an *analysis* container whose parent is the container the user launched it on
(project, subject, session or acquisition). Decide the level up front and verify it at run time
(`run_level.py` in the gear's package).

## How a gear is launched, and what follows

A gear runs manually, in batch, or from a **gear rule** on file upload or modification, with a job priority and tags (tags
can route to a compute profile, such as GPU). Consequences:

- **api-key scope.** A declared `api-key` input is job-scoped and ephemeral. A manual job gets the *launching user's*
  permissions. A gear-rule job gets the *rule's role* and defaults to **read-only, project-scoped**. A gear that writes
  through the SDK (for example `session.update_info`) fails under a rule unless that rule's role may write. The
  manifest's `read-only` flag is accepted but has **no effect**: do not use it to describe behaviour. Tell the person who
  sets up the rule which role it needs, in the README.
- **Re-runs and batches must be safe.** Running twice on one session must not destroy data: merge, do not replace.
- **Rule loops.** A utility gear that writes files onto the acquisition can re-trigger its own rule. Document the
  exception criteria in the README.
- **Least privilege.** Declare `api-key` only if the gear needs the client (hierarchy labels, SDK write-back). This
  template declares it because the run-level check reads the destination's parent.

## Output metadata

Two ways to write to Flywheel containers:

| | `output/.metadata.json` | SDK with `api-key` (`session.update_info`) |
| --- | --- | --- |
| Needs api-key | no | yes (and a role that may write) |
| Container `info` / `tags` | **additive only**: existing keys are kept, `null` cannot clear | full control |
| Scope | destination container and its parents only; others silently ignored | per role |
| Failure mode | unknown keys or bad JSON fail the whole job; an invalid file `classification` fails the job (Flywheel 23.0.0 and later) | permission error |

Use `.metadata.json` when additive is enough and the gear should run under a read-only rule. Use the SDK when a re-run
must overwrite its own previous record.

## Where the documentation disagrees: do the safe thing

- **Output-file limit.** Part 3 of the tutorial says "no limit"; the specification says output is truncated at 100 files
  (a failure in later versions). Stay at or under 100 files and zip the rest.
- **`ENTRYPOINT` path.** Use the absolute `["python", "/flywheel/v0/run.py"]`.
- **`fw-gear` or `flywheel-gear-toolkit`.** The docs say new development should use `fw-gear`. The template follows
  Flywheel's skeleton and uses `fw-gear` (`GearContext`). Existing D3b gears built on `flywheel-gear-toolkit`
  (`GearToolkitContext`, which warns that it is deprecated when a context is created) keep working; moving one is a
  separate change. Never mix the two in one gear: `fw-gear` reads `context.config.opts`, `context.config.get_input_path`
  and `context.config.get_destination_parent`, where the toolkit has `context.config`, `context.get_input_path` and
  `context.get_destination_parent`.
- **CLI.** The tutorial documents `flyw`; the legacy CLI is `fw`; in CLI 23.0.3 `fw-beta` is a link to the `flyw` binary.
  Run `command -v flyw fw fw-beta` and `flyw gear --help`; do not guess flags.
