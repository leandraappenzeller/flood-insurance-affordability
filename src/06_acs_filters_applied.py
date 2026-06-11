# Filters applied to ACS B19013 (median household income) before the FIAR join:
#
# Tracts excluded: 1,483 (2023) / 1,488 (2024) — NaN in median_hh_income
# (no usable estimate; E suppressed by Census, e.g. insufficient sample
# or population too small to compute a median).
#
# This single filter also covers B19001's zero-population tracts
# (hh_total == 0): 1,036/1,036 (2023) and 1,042/1,042 (2024) of these
# tracts are a strict subset of the median_hh_income == NaN tracts above
# (see 05_acs_quality_check.py CHECK 5c). No separate hh_total == 0 filter
# is needed for the B19001 join.
#
# NOT excluded at this stage:
#   - median- / median+ boundary (censored) values
#   - tracts with CV > 30%
# These remain in the dataset for the main analysis and may be excluded
# later as a robustness check (e.g. CV > 30% threshold).
#
# This filter (and any further filters motivated by 05_acs_quality_check.py)
# will be implemented here as an executable script, analogous to how
# 03_nfip_filters_applied.py applies the findings from 01_nfip_explore.py
# and 02_nfip_quality_check.py to produce the analysis-ready dataset.
