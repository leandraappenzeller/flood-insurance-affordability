# `archive/` — superseded artefacts and measurement records, kept as evidence

Nothing in this directory is reproducible from the code in `src/`. Nothing here
may be read by a stage, a test or a figure. It exists so that a number that was
once reported can be traced to the file it came from, which deleting the file
would make impossible.

It holds two kinds of thing. The first is an artefact that no current script
can write any more. The second is the record of a measurement taken on a tree
that has since changed: re-running the measurement today would measure
something else, so the record cannot be reproduced either. Both rules above
apply to both kinds.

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

---

## `2026-09-21_sq1f_census_reports/` — the censuses of the SQ1-F cleanup

**Archived 2026-09-24. Written 2026-09-21 to 2026-09-24.**

Thirteen text files: the measurements the SQ1-F cleanup tranche was decided on.
Each was written before the batch it belongs to, against a named commit, and
each states the tree it measured.

| File | What it measured |
|---|---|
| `artefact_round_census.txt` | which frozen artefacts the combined round's text batch would move, pin by pin, at `aeb4b00` |
| `c17_build_census.txt` | 09c's Connecticut tract-key mismatch and the form of its fix, at `aeb4b00` |
| `combined_round_recensus.txt` | the predicted cells and pins per stage run after C17, at `9efd6fb` |
| `c14_census.txt` | every file 09, 09b, 09d and 09e read, and which manifest key covers it |
| `c11_census.txt` | the two copies of the JSON comparison and the empty containers in the pinned manifests, at `af8359a` |
| `c11_inventory.txt` | C11's pin inventory: each pin against the file on disk |
| `b19001_census.txt` | the nine definitions of the sixteen income classes and the one open-top difference |
| `b19001_compare.txt` | the comparison output behind it: names, order, bounds and midpoints across the nine |
| `c16_census.txt` | that `scripts/nri_eal_equity_audit.py` cannot run, and what its finding rested on |
| `da_sweep_census.txt` | the D-A text sweep at `dbe6a25`: the zones, the classes and the per-file scope table |
| `da_inventory_final.tsv` | the sweep's per-hit inventory, with the verdict class of every hit |
| `da_appendix_A.txt` | every comment and docstring hit at `dbe6a25`, by verdict and file |
| `da_appendix_B.txt` | every run-time string hit at `dbe6a25`, by directory and file, with its sink |

### What produced them, and why it cannot produce them again

A read-only tool written for each census, none of them in `src/` and none of
them kept. That is the lesser reason. The greater one is that every census
measures a tree at a named commit, and the batches these censuses decided have
since changed that tree: the lines the D-A sweep inventoried no longer read as
they did, the two copies C11 counted are now one, and the script C16 examined
is deleted. Re-running any of these measurements today would measure something
else, correctly, and would not reproduce the file.

### The successor

There is none, and that is the point: a census is not an artefact with a newer
version. What follows a census is the batch it decided, which is in the commit
history, and the entry in `docs/decisions_sq1.md` that records the ruling. The
census is the evidence behind both, kept so that a claim made in a commit
message or a register entry can be checked against the measurement it rests on.

### What is under version control here

All thirteen files, about 1.0 MB of plain text. They carry the absolute paths of
the two working trees they were written in, and they are committed unedited: a
measurement record that is tidied afterwards is no longer the record. Two of
them are not ASCII throughout — `c14_census.txt` on one line and
`da_inventory_final.tsv` on 195 — where they quote a source line that contains
an em dash or an arrow. Git normalises line endings on every tracked file in
this repository, these included, so a checkout writes them with CRLF whatever
they were written with: the text is the record, the line terminators are not.
