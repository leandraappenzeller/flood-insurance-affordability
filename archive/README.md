# `archive/` — superseded artefacts, kept as evidence and nothing more

Nothing in this directory is reproducible from the code in `src/`. Nothing here
may be read by a stage, a test or a figure. It exists so that a number that was
once reported can be traced to the file it came from, which deleting the file
would make impossible.

Everything here is **outside `data/` and `output/` deliberately**. Both of those
trees are checked by `tests/test_environment_agreement.py`, which asserts that
every manifest under them records the interpreter currently running the suite. A
manifest no script writes any more can never satisfy that check: re-running
cannot refresh it, because there is nothing left to re-run. Moving it out is the
resolution; teaching the test to ignore orphans is not, because that would blind
the one check that catches an artefact produced in the wrong environment.

---

## `2026-07-24_threshold_h4/` — the H4 burden-threshold results

**Archived 2026-07-28. Written 2026-07-24.**

Eleven files, moved out of `data/processed/` and `data/processed/smoke/` with the
`smoke/` split preserved:

| File | `data/processed/` | `data/processed/smoke/` |
|---|---|---|
| `threshold_h4_manifest.json` | yes | yes |
| `threshold_h4_summary.csv` | yes | yes |
| `threshold_h4_panel_CER.parquet` | yes | yes |
| `threshold_h4_panel_CDI.parquet` | yes | yes |
| `threshold_h4_panel_DII.parquet` | yes | yes |
| `threshold_h4_robustness.csv` | — | yes |

### What produced them, and why it cannot produce them again

A version of `src/10_SQ2_threshold.py` that no longer exists. The hypothesis was
renumbered H4 → H3 in that script, and the rename is complete: `10_SQ2_threshold.py`
now declares `THRESHOLD_H3_MANIFEST_FILENAME` and writes only H3 filenames. No
file in `src/` contains the string `threshold_h4` any more, so nothing on the
current pipeline rewrites, refreshes or reads any of these eleven files.

`threshold_h4_manifest.json` records the commit it was written at
(`82d7b02`, working tree dirty) and Python **3.12.13** from conda-forge. That is
not the interpreter the suite runs on, and since nothing writes the file, the
environment check on it could not be satisfied by any action short of moving it.
Its manifest also predates the `core_io` provenance rework: it records
`python_version` / `platform` / `packages` flat at the top level rather than
under an `environment` key.

### The successor, which is strictly richer

`data/processed/threshold_h3_*` is the current result set. It carries everything
H4 carried, and in addition `threshold_h3_bootstrap_{CER,CDI,DII}.parquet` — the
per-draw bootstrap distribution, which the H4 set does not have. H4 is therefore
a superseded predecessor, not a parallel specification, and nothing is lost by
reading H3 instead.

### What is under version control here

The five small text artefacts (the two manifests, the two summary CSVs and the
smoke robustness CSV, ~22 KB in total) are committed: they are the part that
evidences how a once-reported number arose, and they are the part a reader can
actually read. The six `*.parquet` panels are ~7.6 MB of binary and stay
untracked under the repository-wide `*.parquet` rule in `.gitignore`, exactly as
their `data/processed/` originals were. They are on disk, not in git.

The originals were never tracked — `data/*` is excluded — so this was a
filesystem move, not a `git mv`, and git shows the text files as newly added
rather than as renames.
