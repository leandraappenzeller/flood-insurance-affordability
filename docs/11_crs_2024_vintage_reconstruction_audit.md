# FEMA CRS 2024 vintage reconstruction diagnostic

**Diagnostic only.** No canonical code, output or figure was modified; the frozen
figure pipeline was untouched; nothing was committed; H9c was not implemented.
Downloads live in the gitignored `data/diagnostic/crs_2024/`; diagnostic tables in
`output/tables/diagnostics/crs_2024_vintage/`.

**Headline: the vintage problem is solved.** The archived October 2024 list is a
complete, internally consistent, snapshot-dated CRS census, and it recovers 116
of the 132 problem communities — **115 of which have a different class today**.
Backdating the current Status Book would have mis-assigned all 115.

---

## 1. Provenance

Branch `sq-analysis`, HEAD `29a22d3`, Python 3.12.13. Retrieved 2026-08-18.

## 2. Research-design problem

The Status Book stores the **current** class plus its effective date, not a class
history. 132 communities carry a class effective **after** 2024-12-31, so their
2024 class cannot be read from it. H9c needs a CRS variable that is (a) temporally
aligned to the 2024-12-31 snapshot and (b) independent of NFIP policy
participation.

## 3. Current Status Book source

`NfipCommunityStatusBook` v1 (OpenFEMA), `lastRefresh` 2026-08-11,
**25,125 records**, retrieved as parquet from
`https://www.fema.gov/api/open/v1/NfipCommunityStatusBook.parquet`.
Data dictionary: `https://www.fema.gov/openfema-data-page/nfip-community-status-book-v1`.

## 4. October 2024 archived FEMA source

| | |
|---|---|
| document | **CRS Eligible Communities — October 1, 2024 Effective Date** |
| filename | `October 2024 CRS Eligible Communites - Excel .xlsx` (FEMA's typo "Communites", **and a space before `.xlsx`**) |
| canonical URL | `https://www.fema.gov/sites/default/files/documents/October%202024%20CRS%20Eligible%20Communites%20-%20Excel%20.xlsx` |
| retrieval route | **Wayback Machine snapshot `20241114111117`** — live FEMA returns HTTP 403 to automated clients (curl and WebFetch alike), so the FEMA-hosted original could not be fetched directly |
| retrieved | 2026-08-18 |
| size / sha256 (first 40) | 107,644 bytes / `5e44591a43d75e1a6bfc6706f42e9f59fdefc5fc` |
| sheets | `Sheet1` (1,765 rows: 2 title rows + header + **1,762 data rows**) |

This is the **FEMA original workbook**, not a recreation: the snapshot is a byte
copy of the FEMA-hosted file, captured 2024-11-14 — i.e. inside the October 2024
– April 2025 validity window. A sibling PDF exists at
`October 2024 CRS Eligible Communites - PDF.pdf`; the Excel was preferred.

*Note*: the environment lacks `openpyxl`, so the workbook was parsed with a
purpose-written zip+XML reader rather than by installing a package into the
canonical environment.

## 5. Evidence that October 2024 is valid at 2024-12-31

1. The workbook's own title rows read **"CRS Eligible Communities"** /
   **"October 1, 2024 Effective Date"**.
2. FEMA publishes this list on a **twice-yearly April 1 / October 1** cycle —
   corroborated by the sibling documents `…_apr-2024.pdf`, `…_oct-2023.pdf`,
   `…_apr-2025.pdf`, all live on fema.gov.
3. **No row in the archive has a `CURRENT EFFECTIVE DATE` after 2024-10-01**
   (range 1991-10-01 … 2024-10-01, zero rows > 2024-12-31).

The next revision took effect 2025-04-01, so the October 2024 list is the CRS
classification in force for the whole of **2024-10-01 → 2025-03-31**, which
contains the 2024-12-31 snapshot. **Confirmed.**

## 6. Archived workbook schema

Header (row 3): `ST`, `NFIP #`, `COMMUNITY`, `ORIGINAL EFFECTIVE DATE`,
`CURRENT EFFECTIVE DATE`, `CRS CLASS`, `% DISCOUNT`, `State`.

Dates are Excel serials (base 1899-12-30). `NFIP #` is stored **as text with
leading zeros preserved** (e.g. `010146`).

## 7. CID quality

| check | archive | Status Book |
|---|---|---|
| rows | 1,762 | 25,125 |
| raw CID lengths | all 6 | all 6 |
| malformed after normalisation | **0** | **0** |
| duplicate CIDs | **0** | **0** |
| unique CIDs | **1,762** | 25,125 |
| state-prefix consistent | **1,762 / 1,762** | — |

Normalisation preserves leading zeros and never converts to integer; nothing was
silently repaired.

## 8. October 2024 class distribution

| class | communities | | class | communities |
|---|---|---|---|---|
| 1 | 2 | | 6 | 263 |
| 2 | 9 | | 7 | **413** |
| 3 | 12 | | 8 | 384 |
| 4 | 4 | | 9 | 216 |
| 5 | 199 | | **10** | **260** |

**Credited (1–9): 1,502. Class 10: 260. Missing or invalid: 0.**

**Discount schedule is perfectly deterministic** (§17 validation): class
1→45%, 2→40%, 3→35%, 4→30%, 5→25%, 6→20%, 7→15%, 8→10%, 9→5%, 10→0% — exactly
one discount value per class, no exceptions. The archive is internally coherent.

Orientation preserved throughout: **lower class = stronger CRS**.

## 9. Current class distribution (recomputed, not reused)

| | communities |
|---|---|
| rows | 25,125 |
| with `classRating` | **1,779** |
| credited 1–9 | 1,510 |
| class 10 | 269 |
| effective **≤ 2024-12-31** | **1,643** |
| effective **> 2024-12-31** | **132** |
| participating, no CRS class | 21,007 |
| not participating in NFIP | 2,340 |

All figures reproduce the prior diagnostic exactly — **no source refresh drift**.

## 10. Current classes effective after 2024-12-31 — the core test

| | communities |
|---|---|
| current class effective > 2024-12-31 | **132** |
| **recovered from the October 2024 archive** | **116 (87.9%)** |
| not in the archive | 16 |
| of the 116: October class **==** current class | **1** |
| of the 116: October class **≠** current class | **115** |

**115 communities would have received the wrong 2024 class** had the current
value been backdated. Direction of change since the snapshot: **83 improved**
(stronger class), 32 weakened, 1 unchanged.

## 11. Class transition matrix

Across all 1,760 communities present in both sources: **1,633 unchanged (93.0%)**,
123 changed. Written to `crs_class_transition_matrix.csv`. The largest movements
within the post-2024 subset are 8→7 (26), 6→5 (20), 7→6 (16) — communities
improving, exactly as CRS point accumulation would predict.

## 12. Categories A–F

| category | n | % |
|---|---|---|
| **A** same class, current effective ≤ snapshot | **1,632** | 91.43 |
| **C** class changed | 123 | 6.89 |
| **E** current CRS, absent from October 2024 | 23 | 1.29 |
| **D** October 2024 CRS, no current class | 6 | 0.34 |
| **B** same class, current effective > snapshot | 1 | 0.06 |
| **F** archived CID with no current record | **2** | — |

The two F cases are `120282` Hastings, Town of (FL) and `500122` Waterbury,
Village of (VT), both October class 10.

## 13. Communities entering CRS after 2024

Of the 23 current-CRS communities absent from the archive:

* **16 have `originalEntryDate` after 2024-12-31** → they entered CRS *after* the
  snapshot, and correctly receive **no 2024 CRS class**. This is entry, not
  archive incompleteness.
* 3 claim an entry date on/before the snapshot; 4 have none → **7 ambiguous**.

The 7 ambiguous cases are mostly class 10 today (e.g. `090090` Wallingford CT,
`260220` Dearborn MI, `210330` Grayson County KY), with one credited case
(`370256` Wilkes County NC, current class 8). Two of them have internally
inconsistent FEMA dates (`160208` Canyon County ID: entry 2006 but class
effective 2002). **Left UNRESOLVED rather than guessed.**

## 14. Communities exiting / class 10 / status change

6 archived communities have no current class — **all six were October class 10**,
and 4 are still NFIP-participating. No *credited* (1–9) community disappeared, so
this does not affect the credited reconstruction. It is consistent with class-10
records lapsing rather than communities losing a discount.

## 15. Temporal-consistency flags

**8 communities have a class that differs from the archive while their current
effective date is `2024-10-01` — the archive's own effective date.**

| CID | ST | community | Oct-2024 | current |
|---|---|---|---|---|
| 050055 | AR | West Memphis | 8 | 9 |
| 060195 | CA | Monterey County | 5 | 7 |
| 060227 | CA | Newport Beach | 7 | 6 |
| 065028 | CA | Fremont | 7 | 8 |
| 080007 | CO | Thornton | 6 | 5 |
| 290869 | MO | Lincoln County | 6 | 8 |
| 455414 | SC | Edisto Beach | 6 | 7 |
| 480624 | TX | Austin | 6 | 5 |

Two FEMA sources disagree about the class in force on the *same stated date*.
Not overwritten. The dated snapshot is preferred, and these are flagged for
disclosure.

## 16. Full snapshot vs patchwork — **Architecture A recommended**

**A — October 2024 archive as the sole source of positive CRS classification.**
The archive is a complete CRS census for its date: 1,762 communities, zero missing
classes, zero rows dated after the snapshot, a deterministic class↔discount
schedule, and **both** credited (1,502) and class-10 (260) statuses. One vintage,
one provenance statement.

**B — current Status Book, patched for the 132.** Rejected. It assumes that a
current class with a pre-2024 effective date was also the class in force in 2024
— an assumption §15 shows is violated in at least 8 cases where the two sources
disagree *on the archive's own effective date*. B also mixes two vintages in one
column for no gain, since A already covers everything B would cover.

**Recommendation: A.** Use the Status Book only for NFIP participation status,
non-CRS categories, community metadata and validation.

## 17. Proposed 2024-12-31 classification rule

```
CASE 1  CID in the October 2024 archive
        -> crs_class_2024_12_31 = archive CRS CLASS   (1-9 credited, 10 = no discount)
CASE 2  CID absent from the archive AND originalEntryDate > 2024-12-31
        -> not in CRS at the snapshot (no class)
CASE 3  CID absent from the archive, currently NFIP-participating, no CRS class
        -> NFIP participating, no CRS
CASE 4  CID absent, not currently participating
        -> not participating in NFIP
CASE 5  otherwise -> UNRESOLVED
```

`crs_strength_2024 = 10 − crs_class_2024_12_31` for classes **1–9 only**. A
class-unit recoding — never a percentage discount, dollar saving or realised
benefit. Not computed for class 10 or non-CRS geography.

## 18. Participating-but-non-CRS reconstruction

Applying the rule to all 25,127 communities:

| 2024-12-31 status | communities | % |
|---|---|---|
| NFIP participating, no CRS | 21,003 | 83.59 |
| not participating in NFIP | 2,339 | 9.31 |
| **credited CRS (1–9)** | **1,502** | 5.98 |
| **CRS class 10 (no discount)** | **260** | 1.03 |
| not in CRS at snapshot (entered later) | 16 | 0.06 |
| **UNRESOLVED** | **7** | 0.03 |

**Resolution coverage: 99.972%.**

**Important limitation**: the *positive* CRS classification is snapshot-dated,
but `participatingInNFIP` is a **current** attribute carried back. NFIP
participation is far more stable than CRS class, but this is a genuine
mixed-vintage element and must be disclosed. Reconstructing 2024 NFIP
participation exactly would need an archived Community Status Book.

## 19. State coverage

51 jurisdictions in the archive. Largest: FL 265 (244 credited), NJ 109, CA 106,
NC 103, IL 77, TX 76.

| | communities | credited | class 10 |
|---|---|---|---|
| **CT** | 19 | 14 | 5 |
| **AK** | 7 | 4 | 3 |
| **HI** | 4 | 4 | 0 |
| **DC** | **not present** | — | — |
| PR | present (outside the SQ3 core universe) | | |

DC's absence is substantive, not a gap: DC has no CRS classification, consistent
with the community-layer diagnostic which found DC to be a single
participating-without-CRS community. Connecticut is present and unaffected — CID
is the join key, so the planning-region question does not arise here.

## 20. Policy-code validation — a material discrepancy

Comparing the reconstructed 2024 class to the policy extract's `crsClassCode`
(external check only; policy data defined nothing):

| comparison | agreement |
|---|---|
| reconstructed 2024 class vs policy code (community level, n = 1,747) | **23.24%** |
| *current* class vs policy code | 18.50% |

The reconstruction agrees better than the current class — the temporal fix is
visible — but **23% is far too low to call this a validation**, and the cause is
**not** temporal:

* by policy write cohort: 15.7% (pre-Apr), 14.3% (Apr–Sep), 16.0% (Oct onward) —
  **no vintage gradient**;
* by flood zone: SFHA 16.0% vs non-SFHA 13.8% — **not a zone-cap effect**;
* **restricted to communities whose class did not change at all since October
  2024, policy-level agreement is 6.18%.**

The modal offset is **policy = archive + 1** (748 communities at +1, 406 at 0,
343 at −1), and archive class-10 communities frequently show policy codes of 7–9,
which the community class cannot explain.

**Conclusion: `crsClassCode` in the NFIP policy extract and `CRS CLASS` in the
CRS Eligible Communities list are not the same quantity.** The discrepancy is
systematic and unexplained by any temporal or zone mechanism I could test.

**This matters beyond H9c.** H9b currently defines "CRS strength" as the mean
policy `crsClassCode`, i.e. from the field that disagrees with FEMA's published
community class. That does not invalidate H9b — the field is still the credit
used to rate the policy, which is a legitimate object — but the two must never be
described interchangeably, and H9b's wording should say *the class used to rate
the observed policies*, not *the community's CRS class*. **Flagged for author
attention.**

## 21. Remaining unresolved communities

Seven CIDs: `050566` (AR, Van Buren County), `090090` (CT, Wallingford),
`160208` (ID, Canyon County), `210330` (KY, Grayson County), `260220` (MI,
Dearborn), `261122` (MI, Park Township), `370256` (NC, Wilkes County). Each is
currently CRS-classed but absent from the October 2024 archive with no entry date
placing it after the snapshot. Six are currently class 10; one (Wilkes County NC)
is class 8.

Options: treat as non-CRS at the snapshot (defensible — they are absent from a
complete dated census), or carry as missing. **Author decision**; the impact is
negligible (0.03%).

## 22. Implications for H9c

The CRS exposure variable can now be built at the correct vintage and entirely
independently of NFIP participation: **1,502 credited communities with a
snapshot-dated class**, 260 class-10, and an explicit non-CRS category for the
rest. Combined with the community→tract bridge from the previous diagnostic, the
H9c blocker is fully cleared — subject to the author approving the architecture
and the national build.

## 23. Recommended implementation architecture

1. Store the archived workbook with its Wayback URL, snapshot timestamp, size and
   sha256 in the provenance record (the live FEMA URL 403s for automated clients
   and must not be relied on).
2. Build `crs_2024_12_31` by the §17 rule; keep `source_used` and
   `temporal_status` columns on every row.
3. Keep credited / class-10 / participating-no-CRS / non-participating as four
   distinct categories.
4. Carry the 8 temporal-consistency flags and the 7 unresolved CIDs as explicit
   disclosure columns, not silent drops.
5. Never use the policy `crsClassCode` to fill or adjust the historical class.

## 24. Author decisions required

1. Approve **Architecture A**.
2. Ruling on the 7 unresolved CIDs (non-CRS vs missing).
3. Ruling on the 8 temporal-consistency conflicts (archive preferred, or flag-and-exclude).
4. Whether class 10 counts as "CRS exposure" or joins non-CRS for H9c.
5. Accept the mixed-vintage caveat on `participatingInNFIP`, or seek an archived
   2024 Status Book.
6. **Accept the H9b wording correction** implied by §20.
7. Whether to also archive the October 2024 PDF as a provenance backup.

---

## Decision table

```
October 2024 FEMA archive located:            yes
original FEMA source recovered:               yes — FEMA's own workbook, via Wayback snapshot
                                              20241114111117 (live fema.gov returns 403 to
                                              automated clients); sha256 5e44591a43d75e1a6bfc…
archive verified as valid at 2024-12-31:      yes — titled "October 1, 2024 Effective Date";
                                              April/October cycle; no row effective after 2024-10-01;
                                              next revision 2025-04-01
archived unique CRS communities:              1,762  (credited 1-9: 1,502; class 10: 260)
current CRS-classed communities:              1,779  (credited 1,510; class 10: 269)
current classes effective after 2024-12-31:   132
of these recovered from Oct-2024:             116 / 132 (87.9%)
of these with different historical class:     115 of the 116 matched
historical class reconstruction coverage:     99.972% of all 25,127 communities resolved
communities entering CRS after snapshot:      16 (originalEntryDate > 2024-12-31)
communities leaving/changing CRS after:       123 class changes; 6 archived (all class 10) with
                                              no current class; 2 archived CIDs absent from the
                                              current Status Book
non-CRS status at 2024-12-31 reconstructable: partially — non-CRS/participation comes from the
                                              CURRENT Status Book (stable but mixed vintage)
preferred architecture:                       A — full October-2024 snapshot as the sole source
                                              of positive CRS classification
final credited CRS status coverage:           1,502 credited + 260 class 10 at the snapshot;
                                              99.972% overall resolution
unresolved CIDs:                              050566, 090090, 160208, 210330, 260220, 261122, 370256
2024 CRS class suitable for H9c:              yes
policy data used to construct historical class:  NO
policy data used only for validation:         yes — and it revealed that policy crsClassCode is
                                              NOT the published community CRS class (23.2%
                                              community agreement; 6.18% even where the class
                                              never changed). Flagged for H9b wording.
canonical source code modified:               NO
canonical outputs modified:                   NO
figure pipeline modified:                     NO
commit created:                               NO
```
