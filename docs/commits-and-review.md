# Commits, review and done

## Commit protocol

- **Small, single-purpose commits. Parity first. Each bug fixed in its own commit.**
- The message explains the *why*, in a short imperative subject ("Refuse a mask of a single voxel with a clear message").
- Verify each step against the reference (the golden file, the tests) before committing.
- No attribution lines of any kind: no `Co-Authored-By`, no "Generated with".
- Never push unasked. An assistant that commits for you commits only when you ask.

The order that worked for the first conversions (adapt the template's glue instead of adding it, but keep the order):

1. `.gitignore`, `LICENSE` (the wrapped tool's, unchanged).
2. Data and definitions the code needs (atlas tables, fixed settings).
3. **Ports**, one module per commit: "Port X from <repo>".
4. The per-container extraction function, then the ported tests.
5. **The golden parity test**: "Hold the gear to values computed by <repo> itself".
6. **Bug fixes**, one each, each with its regression test ([bug-protocol.md](bug-protocol.md)).
7. Gear glue, one concern per commit: manifest, parser, helpers, session record, `run.py`, Dockerfile, and
   `pyproject.toml` with its lock and exports.
8. Docs (schema yaml, README), then `queue_test_job.py`.

## Review checklist: what to reject

Each of these was found in an earlier D3b gear or in this template before it was fixed. The glue you write must not have
them; in someone else's code each is a ledger item ([bug-protocol.md](bug-protocol.md)), and fixing it there is the
owner's call (class B or D).

- A client or `GearContext()` built at import time, so merely importing the module depends on the gear environment. Create
  clients inside functions, from the context passed in.
- Hand-reading `/flywheel/v0/config.json` and hardcoding `/flywheel/v0/output/`, when `GearContext` provides
  `config.get_input_path`, `config.opts` and `output_dir`.
- `exit(1)` (the `site` builtin) deep inside `run`. Raise `InputError`, and `return 1` from one place.
- An unexplained `time.sleep`.
- Copy-paste residue: a return annotation that does not match what the function returns, a package docstring that names
  another gear.
- A manifest description that disagrees with the real default output file name; a misspelled `author`.
- An `api-key` declared `"read-only": true` while the gear writes `session.info`: the flag has no effect, and a gear rule's
  role may be read-only.
- `pyproject.toml`, `uv.lock` and the exported requirements files that disagree about a version (`pyradiomics==3.0.1` in
  one, `3.1.0` in another), or that carry a dead alias such as `sklearn==0.0.post12`. Export with the `pyproject_export`
  hook; never edit the exports by hand.
- A module that imports a package `pyproject.toml` does not list (the template's `main.py` imported `pandas`).

## Definition of done

- The manifest lints and validates (`python lint_manifest.py`, `flyw gear --validate manifest.json`).
- `pytest` passes, the golden parity test included.
- The gear runs end to end through `flyw gear run` on a synthetic input.
- Refusals exit 1 with a readable message.
- A re-run leaves other `session.info` entries intact.
- No secrets and no imaging data in git.
- Versions are coherent ([build-test-upload.md](build-test-upload.md#version-coherence-checklist)).
- The README states the preprocessing the inputs **must** already have, and the role needed for write-back under a gear
  rule.

## Hand-off

Finish the pull request description, or the message that hands the gear over, with:

1. **What changed in the wrapped tool's code.** Ideally "nothing"; otherwise the files and why.
2. **The bug ledger:** fixed, preserved on purpose, needs your decision.
3. One or two lines on **what was skipped or not checked** ("not run on a live Flywheel instance", "GPU path untested")
   and any **risk the reader must know** ("write-back needs a read-write role under gear rules").
