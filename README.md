# NFIP flood-insurance affordability — MSc thesis code

ETH Zürich. Post-Risk-Rating-2.0 flood-insurance affordability in US census
tracts: the burden distribution (SQ1), the burden threshold (SQ2) and the
equity gradient (SQ3). FL/AZ/IL state contrasts are retained as appendix case
studies. The coastal/inland contrast was retired on 2026-08-14; Equity was
renumbered from SQ4 to SQ3 in the same change, with no statistical change.

**Reproducibility outranks every other criterion in this repository.** Every
stage that writes an artefact also writes a manifest recording the commit, the
interpreter, the package versions, and the SHA-256 of every input it read.

---

## Environment

The environment is pinned in two files:

| File | What it is |
|---|---|
| `environment.yml` | the conda environment, human-readable |
| `requirements.lock.txt` | the exact resolved package set |

**These two files must be produced from the environment that produces the
results, by the author, in her own shell:**

```
conda env export --no-builds > environment.yml
conda list --explicit > environment.lock.txt
```

### Why no script generates them

An environment file is a **measurement of the machine that ran the analysis**.
Generated anywhere else, it is a measurement of somewhere else wearing the
filename of a promise.

That is not hypothetical here. A previous automated pass generated both files
from its own sandbox and wrote `Python 3.14.6` and the sentence *"This project is
NOT conda-managed"* into their headers. Both statements are false: the author's
environment is **Python 3.12.13 from conda-forge, win-64**. The generator has
been deleted and the two commands above replace it. The files themselves were
left as they are — overwriting them from the wrong environment is what caused
the problem, and doing it again would not be an improvement.

**No agent and no CI job may regenerate these files.** If they are stale, the
author re-runs the two commands. Nothing else may write them.

### The check that does not depend on those files

`core_io.environment_info()` records the interpreter, the platform and the
installed package versions in **every manifest, on every run**, independently of
`environment.yml`. `tests/test_environment_agreement.py` compares that record
against the environment actually running the tests and fails, naming the
artefact and both versions, when an artefact was produced somewhere else.

So the environment files are documentation and the manifests are evidence. When
they disagree, the manifests are right.

---

## Layout

```
src/            the numbered pipeline: 00 -> 13, ordered by data dependency
  sq1_core.py   shared SQ1 library — no number, because a library has no
                position in the ordering
  core_io.py    the neutral provenance layer: hashes, git state, environment,
                manifests, logs, staleness guards. Any stage may import it.
  core_stats.py the neutral numerical layer: the weighted-quantile algorithm.
                Any stage may import it.
scripts/        tools that read the pipeline but are not part of it
tests/          the test suite
docs/           preregistration, decision records, the provenance inventory
data/           raw and processed data (not versioned)
output/         tables, figures, logs, manifests
```

**Layering rule.** Stages 00–13 may import `core_io` and `core_stats`. Only SQ1
stages (09, 09b, 09c, 09d, 09e) may import `sq1_core` — an SQ2 stage importing it
would mean SQ2 knows about SQ1's benchmarks and verdicts. The exception that used
to exist, `14_casestudies.py` (then `11_SQ3_statecomparison.py`) reaching
into `sq1_core` for
`weighted_quantiles`, was closed by moving that function to `core_stats.py`.

One named exception remains: `03b_counting_unit_diagnostic.py` imports the CBO
**published-fact constants** (the minimum-policy floor and its tract and policy
counts) and nothing else, so that comparing this project's floor against CBO's
does not require a second copy of four numbers CBO printed. It is carried as a
`TODO(author decision)` in `core_io.py`.

---

## Running a stage

Every stage except `10c` refuses to run against a dirty git working tree unless
`--allow-dirty`, and a stage that writes a manifest records the flag and the tree
state in it; where git is unavailable, the tree state is recorded as unknown and the
stage runs. Most stages also refuse an input older than something it was derived
from; `01`, `04`, `09`, `09b`, `09d`, `09e`, `10c`, `10d`, `10e` and `13b` do not
check input freshness:

```
python src/09_SQ1_national.py --income-basis B19013
python src/10_SQ2_threshold.py --mode final
python src/11_SQ3_equity.py
```

| Flag | Effect |
|---|---|
| `--allow-dirty` | run against a dirty tree; the manifest records that the outputs correspond to a commit **plus uncommitted changes** |
| `--force` | run on a superseded input; the manifest records which input was stale and what superseded it |

Neither flag is for routine use. An artefact produced with either one cannot be
cited as reproducible from the recorded commit alone, and its manifest says so.

The SQ1 chain, in dependency order. `07` writes one matched set per basis in a
single run. `09` and `09b` take `--income-basis` and are run once per basis. `09c`
and `09d` are **B19013 only**: both write fixed paths with no basis in the name and
assert that the tract file matches, so running them on another basis would either
overwrite the B19013 results or fail the assertion. `09e` compares the two bases and
therefore runs last, once both tract files exist. `03b` and `03c` are diagnostics
that feed nothing in this chain and are not part of this order.

```
python src/07_acs_nfip_match.py
python src/09_SQ1_national.py    --income-basis B19013
python src/09b_SQ1_robustness.py --income-basis B19013
python src/09_SQ1_national.py    --income-basis B25119_owner
python src/09b_SQ1_robustness.py --income-basis B25119_owner
python src/09c_FIAR_response_link.py
python src/09d_benchmark_appendix.py
python src/09e_income_basis_comparison.py
```

Each stage is started by hand and stops on its own error; there is no runner. Every
stage refuses to start on a dirty tree unless `--allow-dirty`; if git is unavailable,
it records the tree state as unknown and runs. `07`, `09c`, `03b` and `03c` also
refuse a superseded input unless `--force`. `09`, `09b`, `09d` and `09e` do not check
whether their inputs are current, so running them out of order is not caught: keeping
the order above is the reader's responsibility.

---

## Tests

```
python -m pytest
```

Three kinds of check, deliberately kept apart:

| Suite | Question it answers |
|---|---|
| `test_sq1_regression.py` | did a change move a number? Compares every artefact to a frozen baseline; a declared **change ledger** lists what each commit is allowed to move |
| `test_environment_agreement.py` | were these artefacts produced *here*? |
| `test_no_writes_to_data_or_output.py` | did the suite modify an artefact it should only read? |

The separation matters: an environment difference is not a result difference,
and a suite that fails for both reasons at once cannot tell you which happened.

---

## Auditing provenance

```
python scripts/audit_reproducibility.py
```

Reports which stages carry which reproducibility features, and which artefacts
are older than the inputs they were computed from. Part A is a **text heuristic**
and produces false negatives — treat every row as a candidate for reading, never
as a finding. `docs/provenance_inventory.md` is the read-by-hand version.
