"""labels.py - the glossary: one label, unit and definition per concept

PURPOSE   The single source of every human-readable name, unit, abbreviation
          and confidence-interval phrase that reaches a table, figure or
          console line, so a concept is called the same thing everywhere; plus
          the small formatters that build titles, legends, ticks and wrapped
          figure text from it. Imported by every stage that writes a label
          (03b, 09-09e, 10, 10b, 11-11c, 13, 15), by sq1_core, sq2_core and
          the SQ2 diagnostics.
INPUTS    none (library).
OUTPUTS   1 units        PCT, PP, USD, USD_THOUSAND, USD_BILLION, NO_UNIT,
                         TAU_HAT, ARROW
          2 glossary     LABEL, UNIT, DEFINITION, ABBR, RACE_KEYS, RACE_COLUMN,
                         CI
          3 lookups      label, abbr, definition, period, tercile, ci, cap,
                         title, name, tick
          4 sign         sign_note
          5 figure text  wrap, text_height
          6 text sizes   STYLE_TITLE, STYLE_PANEL, STYLE_SUBTITLE,
                         STYLE_AXIS_LABEL, STYLE_TICK, STYLE_LEGEND,
                         STYLE_ANNOT
CONTENTS  1 UNITS                         (constants)
          2 THE GLOSSARY                  (constants)
          3 LOOKUPS AND FORMATTERS        label
          4 SIGN CONVENTION               sign_note
          5 FIGURE TEXT LAYOUT            wrap
          6 FIGURE TEXT SIZES             (constants)
CONTRACT  Pure data and pure functions: no I/O, no project imports; core layer
          (see core_io's LAYERING RULE). Every glossary string reaches output,
          so a wording change needs a baseline re-capture. tests/test_labels.py
          checks the key set.
REGISTER  CL-4.3; C20; D2; D-E39; D4.2
"""

from __future__ import annotations

import re
import textwrap

# ---------------------------------------------------------------------------
# 1  UNITS
# ---------------------------------------------------------------------------
PCT: str = "%"
PP: str = "pp"
USD: str = "USD"
USD_THOUSAND: str = "USD thousand"
USD_BILLION: str = "USD billion"
#: A declared "no unit": label() then shows the name alone.
NO_UNIT: str = "none"
TAU_HAT: str = "τ̂"
ARROW: str = "→"

# ---------------------------------------------------------------------------
# 2  THE GLOSSARY:  key -> (name, unit, definition)
# ---------------------------------------------------------------------------
# LABEL[key] is the canonical name without its unit; UNIT[key] the unit written
# out ("%", "pp", "USD", "USD thousand", ...) or NO_UNIT where the label carries
# none; DEFINITION[key] one short line, for the change indicators which sign is
# adverse; ABBR[key] the abbreviation used after the first mention.
#
# The rules the strings follow: an abbreviation appears in parentheses at its first
# mention in a figure or table, then alone; shares are "%", differences of shares
# "pp", money "USD" / "USD thousand" / "USD billion" written out; titles state the
# subject or the finding, never a hypothesis code or a question (codes go into the
# caption); every error bar is a 95 % confidence interval and says how it was built.
_GLOSSARY: dict[str, tuple[str, str, str]] = {
    # SQ3 regressors and tract descriptives
    "poverty": ("poverty share", PCT, "persons below the poverty line"),
    "income": ("median household income", USD,
               "ACS B19013 median household income of the tract"),
    "owner_occupancy": ("share of households owning their home", PCT,
                        "owner-occupied over occupied housing units (ACS B25003)"),
    "flood_eal": ("expected annual flood loss", "USD per year",
                  "FEMA National Risk Index, coastal plus riverine flooding "
                  "(CFLD + IFLD)"),
    "flood_eal_short": ("flood EAL", "USD per year",
                        "expected annual flood loss, FEMA NRI (CFLD + IFLD)"),
    # the four change indicators; + is adverse for every one
    "CER": ("net policy loss rate (CER)", PCT,
            "+ = policies lost, net of new policies"),
    "CDI": ("coverage change rate (CDI)", PCT,
            "+ = mean coverage per policy fell"),
    "DII": ("deductible change rate (DII)", PCT,
            "+ = mean building deductible rose (SQ2-DED: DII is the building "
            "deductible)"),
    "DII_building": ("deductible change rate (DII, building)", PCT,
                     "+ = mean building deductible rose"),
    "DII_contents": ("deductible change rate (DII, contents)", PCT,
                     "+ = mean contents deductible rose"),
    "DII_combined": ("deductible change rate (DII, combined)", PCT,
                     "+ = mean combined deductible rose"),
    "CTU": ("contents take-up change (CTU)", PP,
            "+ = share with contents cover fell"),
    # burden
    "FIAR": ("flood insurance affordability ratio (FIAR)", "% of household income",
             "annual NFIP premium divided by the median household income of the tract"),
    "FIAR_axis": ("FIAR", "% of income",
                  "flood insurance affordability ratio, short axis form"),
    "premium": ("median annual premium", USD,
                "annual NFIP single-family premium; the weighting is stated in the "
                "caption where it matters"),
    # policy contract terms
    "coverage": ("coverage per policy", USD,
                 "building plus contents coverage, mean per policy"),
    "coverage_total": ("total coverage", USD_BILLION,
                       "building plus contents coverage summed over policies in force"),
    "contents": ("share of policies with contents cover", PCT,
                 "policies carrying contents coverage over policies in force"),
    "coverage_max_share": ("coverage as a share of the program maximum", PCT,
                           "building plus contents coverage over USD 250,000 per "
                           "policy plus USD 100,000 per policy with contents cover "
                           "(Regular Program limits, 44 CFR 61.6)"),
    "max_share_change": ("decline in coverage as a share of the program maximum", PP,
                         "+ = coverage fell relative to the program maximum"),
    "deductible_building": ("building deductible", USD,
                            "building deductible per policy, mean"),
    "deductible_contents": ("contents deductible", USD,
                            "contents deductible per policy with contents cover, mean"),
    "deductible_combined": ("combined deductible", USD,
                            "building plus contents deductible per policy, mean"),
    # presence and stock
    "presence": ("tracts with at least one policy", PCT,
                 "share of tracts with at least one NFIP policy in force at year end"),
    "presence_none": ("no policy", NO_UNIT,
                      "tract with no NFIP policy in force at year end"),
    "presence_any": ("at least one policy", NO_UNIT,
                     "tract with at least one NFIP policy in force at year end"),
    "policies_in_force": ("policies in force", NO_UNIT,
                          "NFIP single-family policies in force at 31 December"),
    # H7a/H7b (D4.9; H4e until SQ3-DIR): the CRS class used to rate the policy - never "community
    # participation" (the field is the rating credit, not the published class)
    "crs_discount_share": ("share of policies rated with a CRS discount class", PCT,
                           "in-force policies whose CRS class used to rate the policy "
                           "is 1-9, over policies in force; NULL and class 10 carry "
                           "no discount (D-M1)"),
    "crs_class_depth": ("CRS class used to rate the policy, mean", "class, lower = deeper",
                        "policy-weighted mean CRS class among policies rated with "
                        "class 1-9; class units, no percentage mapping "
                        "(preregistration_sq4.md A2)"),
    # EXIT (D4.9; H5e until SQ3-DIR)
    "presence_exit": ("tract units losing every policy", PCT,
                      "tract units with at least one policy in force at the first "
                      "year end and none at the second, over those with at least one "
                      "at the first"),
    # merged tract units: the observation of every change outcome
    "tract_unit": ("merged tract unit", NO_UNIT,
                   "a retired 2010 census-tract code carrying NFIP policies together "
                   "with its 2020 successor tracts: a connected component of the "
                   "Census 2020-2010 tract relationship file (C20)"),
    "tract_unit_plural": ("tract units", NO_UNIT,
                          "the observations of every change outcome (CER, CDI, DII, "
                          "CTU): each merged tract unit, and every other tract as a "
                          "unit of its own (C20)"),
    # income terciles (national cut points, core_stats)
    "tercile_low": ("low income tercile", NO_UNIT,
                    "bottom third of tracts by median household income"),
    "tercile_middle": ("middle income tercile", NO_UNIT,
                       "middle third of tracts by median household income"),
    "tercile_high": ("high income tercile", NO_UNIT,
                     "top third of tracts by median household income"),
    # poverty terciles (one common cut, 11c_SQ3_group_means); the unit is that
    # of the cut points
    "poverty_tercile_low": ("low poverty tercile", PCT,
                            "bottom third of tracts by poverty share"),
    "poverty_tercile_middle": ("middle poverty tercile", PCT,
                               "middle third of tracts by poverty share"),
    "poverty_tercile_high": ("high poverty tercile", PCT,
                             "top third of tracts by poverty share"),
    # race and ethnicity, always as a share of the tract population
    "black_nh": ("Black, non-Hispanic", PCT, "share of population (ACS B03002)"),
    "hispanic": ("Hispanic", PCT, "share of population (ACS B03002)"),
    "asian_nh": ("Asian, non-Hispanic", PCT, "share of population (ACS B03002)"),
    "white_nh": ("White, non-Hispanic", PCT, "share of population (ACS B03002)"),
    "other": ("other", PCT,
              "share of population in all other groups (ACS B03002)"),
    # threshold
    "tau_hat": (TAU_HAT, NO_UNIT, "estimated threshold (Hansen 2000)"),
    "gamma": ("candidate threshold γ", NO_UNIT, "a grid point at which the threshold is "
              "evaluated"),
    "spec_bivariate": ("bivariate", NO_UNIT, "threshold model without controls"),
    "spec_censoring_controls": ("with censoring controls", NO_UNIT,
                                "threshold model with the censoring controls"),
    # outcome variants, the mean premium, sample terms and ACS shares the stages use
    "CDI_building": ("coverage change rate (CDI, building)", PCT,
                     "+ = mean building coverage per policy fell"),
    "premium_mean": ("mean annual premium", USD,
                     "annual NFIP single-family premium, mean over the tract's policies"),
    "premium_policy_median": ("median annual premium across policies", USD,
                              "the premium of the median in-force policy (CBO's "
                              "statistic), not a mean of tract medians"),
    "income_policy_median": ("median household income across policies", USD,
                             "the tract median household income (ACS B19013) of the "
                             "median policy: the policy-weighted median of the tract "
                             "medians"),
    "change_indicators": ("change indicators", NO_UNIT,
                          "CER, CDI, DII and CTU; + is adverse for every one"),
    "policy_floor": ("minimum policies per tract", NO_UNIT,
                     "the minimum number of in-force policies a tract needs to be retained"),
    "free_and_clear": ("share of owner-occupied units without a mortgage", PCT,
                       "owner-occupied units free and clear over owner-occupied units "
                       "(ACS B25091)"),
    "eal_per_owner_unit": ("expected annual flood loss (flood EAL) per owner-occupied unit",
                           "USD per year",
                           "FEMA NRI CFLD + IFLD expected annual loss over owner-occupied "
                           "units"),
    "occupied_units": ("occupied housing units", NO_UNIT, "ACS B25003 total"),
    # the 4.1 overview profile (11b, 2026-10-18)
    "sfh_share": ("share of owner-occupied units in single-family structures", PCT,
                  "owner-occupied 1-unit detached plus 1-unit attached units over "
                  "owner-occupied units (ACS B25032)"),
    "mortgage_share": ("share of owner-occupied units with a mortgage", PCT,
                       "owner-occupied units with a mortgage over owner-occupied units "
                       "(ACS B25091)"),
    "eal_per_occupied_unit": ("expected annual flood loss (flood EAL) per occupied "
                              "housing unit", "USD per year",
                              "FEMA NRI CFLD + IFLD expected annual loss over occupied "
                              "housing units (ACS B25003 total)"),
    "scope_national": ("national", NO_UNIT, "all states and DC in the analysis"),
    # SQ1 benchmarks and FIAR definitions
    "bench_cbo": ("CBO (2017): median annual premium / median household income, tract "
                  "median", NO_UNIT, "the H1 benchmark (CBO 2017)"),
    "bench_choi": ("national median homeowner cost burden reported and used by Choi et "
                   "al. (2024) as a study-specific high/low burden split", NO_UNIT,
                   "the appendix reference value (09d)"),
    "fiar_median_def": ("CBO analog (median annual premium)", NO_UNIT,
                        "FIAR with the tract median premium in the numerator"),
    "fiar_mean_def": ("Choi analog (mean annual premium)", NO_UNIT,
                      "FIAR with the tract mean premium in the numerator"),
    "fiar_decile_low": ("bottom FIAR decile", NO_UNIT,
                        "tracts in the lowest tenth of the FIAR distribution"),
    "fiar_decile_high": ("top FIAR decile", NO_UNIT,
                         "tracts in the highest tenth of the FIAR distribution"),
    "weight_equal_tract": ("tracts equally weighted", NO_UNIT,
                           "each retained tract counts once"),
    "weight_policy_count": ("policy-weighted", NO_UNIT,
                            "each tract counts in proportion to its in-force policies"),
    # SQ1 robustness checks: ONE wording per check, shared by 09b (r06) and 09d (a04)
    "rob_ROB1": ("ACS 1-year income denominator (instead of ACS 5-year)", NO_UNIT, "ROB1"),
    "rob_ROB1b": ("Previous ACS 5-year vintage as the income denominator", NO_UNIT,
                  "ROB1b"),
    "rob_ROB2a": ("Policies without contents coverage, on the fixed tract set T", NO_UNIT,
                  "ROB2a"),
    "rob_ROB2b": ("All policies, on the fixed tract set T", NO_UNIT, "ROB2b"),
    "rob_ROB2a-ROB2b": ("Difference within T: POLICY COMPOSITION", NO_UNIT,
                        "ROB2a minus ROB2b"),
    "rob_ROB2b-primary": ("Difference T vs full sample: TRACT SELECTION", NO_UNIT,
                          "ROB2b minus the primary estimate"),
    "rob_ROB3": ("Minimum-policy floor 10 -> 25", NO_UNIT, "ROB3"),
    "rob_ROB3b": ("Rescue rules removed (floor unchanged)", NO_UNIT, "ROB3b"),
    "rob_ROB4": ("Vintage classification audit", NO_UNIT, "ROB4"),
    "rob_ROB5": ("Upper-tail concentration {ratio}", NO_UNIT, "ROB5; {ratio} filled in"),
    "rob_band": ("Burden band, {statistic} ({weighting})", NO_UNIT,
                 "the band rows; {statistic} and {weighting} filled in"),
    # SQ1 response-link diagnostics (09c)
    "x_def_level": ("flood insurance affordability ratio (FIAR) in % of household income; "
                    "slope per +1 pp of FIAR", NO_UNIT, "level slope variant"),
    "x_def_log": ("ln(FIAR); semi-elasticity = this slope × ln 2 (change per doubling of "
                  "FIAR)", NO_UNIT, "log slope variant"),
    "reset_note": ("classical weighted F (Ramsey 1969, bivariate form)", NO_UNIT,
                   "the RESET test of 09c"),
    "normality_note": ("not tested: the reported interval is a {ci}, so normality is not "
                       "an inference assumption; the residual export is an outlier screen",
                       NO_UNIT, "{ci} filled in"),
    "vif_note": ("undefined: one regressor (bivariate design by construction)", NO_UNIT,
                 "VIF of a bivariate model"),
}

# Composite entries built from the ones above, so a name is spelled once.
_GLOSSARY["slope_pattern"] = (
    f"slope below {TAU_HAT} {{below}} {ARROW} slope above {TAU_HAT} {{above}}", NO_UNIT,
    "the signs of the two regime slopes; {below} and {above} filled in")
_GLOSSARY["multiplicity_none"] = (
    f"none - {_GLOSSARY['CER'][0]}, {_GLOSSARY['CDI'][0]} and {_GLOSSARY['DII'][0]} are "
    f"reported as three independent tests, each at alpha; no union claim across outcomes "
    f"is made (author decision 2026-08-20)", NO_UNIT, "multiplicity correction of H2/H3")

LABEL: dict[str, str] = {k: v[0] for k, v in _GLOSSARY.items()}
UNIT: dict[str, str] = {k: v[1] for k, v in _GLOSSARY.items()}
DEFINITION: dict[str, str] = {k: v[2] for k, v in _GLOSSARY.items()}

#: The abbreviation used after the first mention in a figure or table.
ABBR: dict[str, str] = {
    "CER": "CER", "CDI": "CDI", "DII": "DII",
    "DII_building": "DII, building", "DII_contents": "DII, contents",
    "DII_combined": "DII, combined", "CTU": "CTU", "CDI_building": "CDI, building",
    "FIAR": "FIAR", "FIAR_axis": "FIAR", "flood_eal": "flood EAL",
    "flood_eal_short": "flood EAL", "tau_hat": TAU_HAT,
}

#: The race/ethnicity keys in display order, and the column each reads.
RACE_KEYS: tuple[str, ...] = ("white_nh", "black_nh", "hispanic", "asian_nh", "other")
RACE_COLUMN: dict[str, str] = {"white_nh": "white_nh_share", "black_nh": "black_nh_share",
                               "hispanic": "hispanic_share", "asian_nh": "asian_nh_share",
                               "other": "other_share"}

#: How a unit is attached. Default "{name} ({unit})"; a name that already ends in
#: a parenthesis takes the unit inside it, after a comma: "(CER, %)".
_FORMAT: dict[str, str] = {
    "flood_eal": "{name} (FEMA NRI, {unit})",
    **{k: "{name} share of population ({unit})" for k in RACE_KEYS},
}

#: The 95 % intervals drawn in the project, by construction.
CI: dict[str, str] = {
    "bin_mean": "95 % CI of the bin mean (mean ± 1.96 × standard error, not clustered)",
    "mean": "95 % CI of the mean (mean ± 1.96 × standard error, not clustered)",
    "mean_county_cluster": "95 % CI: mean +/- 1.96 * SE, county-clustered",
    "county_bootstrap": "95 % county-clustered bootstrap CI (percentile, 2,000 county "
                        "resamples)",
    "county_bootstrap_grid": "95 % county-clustered bootstrap CI (percentile, 500 county "
                             "resamples)",
    # the caller passes its own draw count: ci("county_block_bootstrap", n_draws=N)
    "county_block_bootstrap": "95 % CI, county block bootstrap, {n_draws} draws",
    "hc0": "95 % CI (± 1.96 × HC0 standard error)",
    "hls_set": "95 % grid-bootstrap confidence set (Hidalgo, Lee & Seo 2019)",
    "lr_set": "95 % likelihood-ratio confidence set (Hansen 2000)",
}


# ---------------------------------------------------------------------------
# 3  LOOKUPS AND FORMATTERS
# ---------------------------------------------------------------------------
def label(key: str, unit: bool = True) -> str:
    """The canonical label of *key*, with its unit unless *unit* is False.

    *key* is a glossary key (KeyError otherwise). Returns LABEL[key] alone when
    *unit* is False or the key has no unit; otherwise the label with its unit
    attached by the key's _FORMAT template, inside a closing parenthesis the name
    already has ("net policy loss rate (CER, %)"), or in parentheses after it."""
    name, u = LABEL[key], UNIT[key]
    if not unit or u == NO_UNIT:
        return name
    if key in _FORMAT:
        return _FORMAT[key].format(name=name, unit=u)
    if name.endswith(")"):
        return f"{name[:-1]}, {u})"
    return f"{name} ({u})"


def abbr(key: str) -> str:
    """The short form after the first mention; the name when there is none.

    *key* is a glossary key; returns ABBR[key] (e.g. "CER") or, for a key without
    an abbreviation, its full LABEL."""
    return ABBR.get(key, LABEL[key])


def definition(key: str) -> str:
    """The one-line definition of *key*: DEFINITION[key], the third field of the
    glossary entry (KeyError for an unknown key), as the tables' footnotes and
    the README quote it."""
    return DEFINITION[key]


def period(y0: int, y1: int) -> str:
    """A change window, written with the glossary's arrow between the two years.

    *y0* and *y1* are the first and second year of the pair; returns e.g.
    "2023" + ARROW + "2024", the form every change axis and title uses."""
    return f"{y0}{ARROW}{y1}"


def tercile(key: str, lo: float, hi: float) -> str:
    """A tercile with its cut points, for a legend, formatted by the key's unit:
    a % key takes *lo* and *hi* as shares and prints them in %; the income
    terciles print their national cut points in USD thousand.

    *key* is a tercile glossary key ending in _low, _middle or _high; *lo* and
    *hi* are the two cut points (shares for a % key, USD for the income terciles).
    Returns the label with its range, e.g. "low income tercile (up to USD <lo>
    thousand)"."""
    pos = key.rsplit("_", 1)[1]
    if UNIT[key] == PCT:
        def k(v: float) -> str:
            return f"{100 * v:.1f}"
        cut = {"low": f"up to {k(lo)} {PCT}",
               "middle": f"{k(lo)}-{k(hi)} {PCT}",
               "high": f"above {k(hi)} {PCT}"}[pos]
    else:
        def k(v: float) -> str:
            return f"{v / 1000:,.0f}"
        cut = {"low": f"up to {USD} {k(lo)} thousand",
               "middle": f"{USD} {k(lo)}-{k(hi)} thousand",
               "high": f"above {USD} {k(hi)} thousand"}[pos]
    return f"{LABEL[key]} ({cut})"


def ci(key: str, **fill) -> str:
    """The legend or footnote text of a 95 % interval built as *key*. A key with a
    placeholder ({n_draws}) needs its value: ci("county_block_bootstrap", n_draws=2000)."""
    text = CI[key]
    if "{" in text and not fill:
        raise ValueError(f"ci({key!r}) needs its placeholder(s) filled: {text}")
    if "n_draws" in fill:
        fill = {**fill, "n_draws": f"{int(fill['n_draws']):,}"}
    return text.format(**fill) if fill else text


def cap(text: str) -> str:
    """*text* with its first character upper-case (a title built from a label).

    Returns the string unchanged after the first character, so an abbreviation
    or a unit inside it keeps its case; an empty string stays empty."""
    return text[:1].upper() + text[1:]


def title(key: str, unit: bool = False) -> str:
    """label(key, unit) as a title: the first character upper-case.

    *key* is a glossary key, *unit* whether the unit is attached (default False,
    as titles name the quantity and the axis carries the unit). Returns the
    capitalised label."""
    return cap(label(key, unit))


def name(key: str) -> str:
    """The name without its abbreviation: "net policy loss rate" for CER.

    *key* is a glossary key. Returns LABEL[key] with a trailing parenthesised
    abbreviation removed when the key has one (ABBR); every other label is
    returned unchanged."""
    base = LABEL[key]
    if key in ABBR and base.endswith(")"):
        return re.sub(r"\s*\([^()]*\)$", "", base)
    return base


def tick(key: str) -> str:
    """A category tick: the full name, the abbreviation on a second line.

    *key* is a glossary key. Returns the name, a line break and the abbreviation
    in parentheses for a key that has one, else the label alone; the caller sets
    it as a tick label."""
    return f"{name(key)}\n({ABBR[key]})" if key in ABBR else LABEL[key]


# ---------------------------------------------------------------------------
# 4  SIGN CONVENTION
# ---------------------------------------------------------------------------
#: What a positive value of each change indicator means (the adverse direction).
_ADVERSE: dict[str, str] = {
    "CER": "policies lost", "CDI": "coverage fell", "DII": "deductible rose",
    "DII_building": "deductible rose", "DII_contents": "deductible rose",
    "DII_combined": "deductible rose", "CTU": "contents take-up fell",
    "presence_exit": "every policy lost",
}


def sign_note(keys) -> str:
    """The footnote on the sign convention of the indicators drawn, and the
    unit note for CTU when CTU is drawn beside the % indicators. Empty when no
    change indicator is drawn."""
    keys = [k for k in keys if k in _ADVERSE]
    if not keys:
        return ""
    parts = list(dict.fromkeys(_ADVERSE[k] for k in keys))
    note = f"Positive = adverse: {', '.join(parts)}."
    if "CTU" in keys and any(k != "CTU" for k in keys):
        note += f" {ABBR['CTU']} in {PP}."
    return note


# ---------------------------------------------------------------------------
# 5  FIGURE TEXT LAYOUT
# ---------------------------------------------------------------------------
def wrap(text: str, width_in: float, fontsize: float = 8.0) -> str:
    """*text* wrapped to a figure *width_in* inches wide at *fontsize* points.

    A character budget, not a measurement: an average glyph is taken as half the
    font size wide, and 5 % of the width is left as margin. Existing line breaks
    are kept.

    Returns the wrapped text; *text* is not modified."""
    budget = max(20, int(0.95 * width_in * 72.0 / (0.5 * fontsize)))
    return "\n".join(textwrap.fill(line, budget) if line else line
                     for line in text.split("\n"))


def text_height(text: str, height_in: float, fontsize: float = 8.0) -> float:
    """The height of *text* (already wrapped) as a fraction of a figure
    *height_in* inches high, for a tight_layout rect.

    *text* is the wrapped footnote, *height_in* the figure height in inches,
    *fontsize* in points (default 8). Returns the fraction of the figure height
    the text needs (line count x fontsize x 1.3 / 72 / height_in)."""
    return (text.count("\n") + 1) * fontsize * 1.3 / 72.0 / height_in


# ---------------------------------------------------------------------------
# 6  FIGURE TEXT SIZES
# ---------------------------------------------------------------------------
# The point sizes of figure text, by role (D4.2: moved verbatim from
# 13_figures, which sets them as its rcParams defaults). Every figure writer
# names a size by its role here; a size a single figure tunes for its own
# layout stays a literal at that site.
STYLE_TITLE: float = 13.0        # the figure headline, every figure
STYLE_PANEL: float = 10.0        # a panel's own title inside a multi-panel figure
STYLE_SUBTITLE: float = 9.0
STYLE_AXIS_LABEL: float = 10.0
STYLE_TICK: float = 9.0
STYLE_LEGEND: float = 9.0
STYLE_ANNOT: float = 8.0
