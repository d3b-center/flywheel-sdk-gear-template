# Bug protocol

> **Parity is the baseline. A bug fix is a deliberate, separate, justified deviation from it.**

Wrapped code often has bugs, and its owner's published results may depend on them. Fix one only after you have proved it,
one commit at a time, and never silently.

## Steps

**0. The baseline exists** ([converting-a-repo.md](converting-a-repo.md#baseline-first-before-any-code-changes)) before
you fix anything.

**1. Spot, do not fix.** While reading, add each suspect to a ledger: `path:line`, what looks wrong, why you think so.

**2. Classify.**

| Class | Example | Action |
| --- | --- | --- |
| **A. Blocks running as a gear** | hardcoded `/data/...`, an import-time client or `config.json` read, `input()`, relies on the working directory | Fix minimally, in the glue if possible. It is part of the conversion |
| **B. Changes scientific or numeric output** | wrong parameter name, off-by-one, wrong axis, leakage, silent default | **Never change silently.** Preserve the behaviour, add a one-line comment, put it in the ledger and **ask the owner**: their published results may depend on it. In the pyradiomics gear, `SETTINGS["bincount"]` is not a PyRadiomics setting (`binCount` is), so it is ignored; it is kept as it is because the study's training features were extracted that way |
| **C. Crash or garbage on bad input at the boundary** | empty mask, single voxel, wrong grid, missing labels, NaN | Fix by **refusing early with a clear `InputError`** (exit 1), or return a defined value where the result is undefined (the atlas gear returns `NaN` for the box-counting dimension of a tumor too small to have one). Do not change the computation on valid input |
| **D. Style, dead code, naming** | unused imports, `==` vs `is`, typos in comments | Leave alone. Mention it in the ledger only |

**3. Prove it.** Reproduce with the smallest input and write the failing test (or assert) first. Check the library's
documentation: is that keyword argument real? what does that function return? If you cannot reproduce it, it is a
suspicion: report it, do not fix it.

**4. Grep every caller** of the function you will touch: code, tests, fixtures, notebooks, README. Fix the **root cause
once, in the shared code**, not at each call site.

**5. Smallest diff.** Keep the surrounding validation and error handling. No drive-by reformatting, renaming, or "while
I am here".

**6. Re-run the baseline.** Outputs must be identical except where the fix intends otherwise; explain every changed value.
Add the regression test. If golden values change, regenerate them in the **same commit as the fix**, with the reason in
the message.

**7. One commit per fix**, after the parity commits ([commits-and-review.md](commits-and-review.md)). If behaviour
changed for users, add it to the README's *Limitations* and *Major gear version info* and bump the minor version.

**8. Report** each ledger item as `fixed`, `preserved on purpose` or `needs your decision`, with the evidence.
