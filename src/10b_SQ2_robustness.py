"""
10b_SQ2_robustness.PY — SQ2 robustness & extensions for the national threshold
==============================================================================
SCAFFOLD — created 2026-07-10 during the SQ1-SQ4 restructure. Not yet
implemented; code is migrated from the old monolithic 10_threshold_reg.py step
by step (see MIGRATION MAP). Running this now prints a notice and exits.

ROLE
----
Robustness companion to 10_SQ2_threshold.py. Stress-tests the national tau_hat
and the H3 slope verdict against specification, weighting, and functional-form
choices, and runs the exploratory extensions. Kept separate so the headline SQ2
narrative (existence + estimation + CI) stays clean. Reuses the Hansen machinery
from 10_SQ2_threshold.py via importlib (its module name starts with a digit, so a
plain import is not possible). Run order: 09 → 10_SQ2 → 10b.

INPUT (planned)
---------------
  Same as 10_SQ2_threshold.py (fiar_tract, nfip_sfh_analysis, acs_analysis,
  fiar_national_percentiles), all NATIONAL scope.

OUTPUT (planned, NATIONAL rows only)
------------------------------------
  data/processed/threshold_hbs.csv                        HBS(tau*) household translation
  data/processed/threshold_income_tercile_interaction.csv above-tau x income-tercile test
  data/processed/threshold_external_comparison.csv        tau_hat vs external percentiles
  data/processed/threshold_regime_panel_*_fully_switching.parquet  Extension-9 own-tau panels
  (own-threshold rows appended to threshold_estimates.csv with sample="own_tau")

ROBUSTNESS / EXTENSIONS  (source = old src/10_threshold_reg.py)
--------------------------------------------------------------
  Spec sensitivity     run_hansen_analysis at spec="switching_intercept" and
                       "common_intercept" vs the fully_switching primary.
  Weighting            WEIGHTING="none" (unweighted OLS) vs policy-weighted WLS.
  HBS(tau*)            compute_hbs + hbs_by_income_tercile — household-burden-share
                       translation of the national threshold, overall and by the
                       policy-weighted income terciles.
  Income-tercile test  income_tercile_interaction — does the above-threshold slope
                       shift vary by tract income tercile (at the fixed tau_hat)?
  External comparison  external_threshold_comparison — tau_hat vs the fiar_national
                       percentile grid.
  Extension 9          own endogenous tau for CDI/DII/CTU (each margin gets its OWN
                       break, Holm-corrected in parallel via holm_p_one_sided_own).

⚠ BOUNDARY DECISIONS TO CONFIRM (see the question posed with these scaffolds)
----------------------------------------------------------------------------
  * Whether HBS(tau*) is a headline household-translation (10_SQ2) or robustness (here).
  * Whether the income-tercile INTERACTION test is robustness (here) while the
    descriptive outcomes-by-tercile view stays in 10_SQ2 part 1.
  * Whether Extension 9 (own-tau CDI/DII/CTU) and CTU as a first-class outcome live
    here or in 10_SQ2 part 3.
"""

import sys
import os

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> None:
    raise NotImplementedError(
        "10b_SQ2_robustness.py is a scaffold — the SQ2 robustness battery has not "
        "been migrated yet. See the MIGRATION MAP in the module docstring."
    )


if __name__ == "__main__":
    print(__doc__.strip().splitlines()[0])
    print("SCAFFOLD — not yet implemented. See the MIGRATION MAP in the docstring.")
