# Does `get_ttm` corrupt the existing snapshot flow fields? Live audit of all 23 tickers

Researched 2026-12-13 (single agent, live SEC read). Resolves #144, part of map #143.
Follow-up to [`smith-cashflow-interest-coverage-2026.md`](smith-cashflow-interest-coverage-2026.md)
(#140 / PR #142), whose OCF finding raised the question. Method follows that note and
[`greenblatt-nfa-coverage-live.md`](greenblatt-nfa-coverage-live.md).

**Expected output (stated before the work).** One table cell for every `FLOW_TAGS` field ×
23 tickers × 10 TTM windows. Each cell compares the value **stored in the pinned snapshot**
with a reference TTM built from filed full-year + YTD durations ending at the window end.

**Success criteria:**

1. Every cell is classified.
2. Every miss has a stated mechanism, and a mismatch % wherever a reference exists.
3. The concept names that trip the `cash` keyword are listed.
4. Every wrong cell is mapped to the whale dimensions that read it, by code read.
5. The #142 capex question is answered.
6. A closing recommendation is given: file an off-map owner-signed fix issue, or no action.

Checked at the end (§ Criteria check).

**Live, read-only.**

- One companyfacts JSON per ticker was pulled through edgartools 5.43.0 (the
  `whale_engine/uv.lock` pin). The identity came from the environment only.
- **23/23 pulls succeeded on the first attempt.**
- No `whale fetch`, no `whale prices`, **0 Alpha Vantage calls**, no snapshot writes, no
  engine change.
- Scripts lived in the session scratchpad and were not committed.

Labels: **observed** means read from companyfacts, a snapshot or the code. *Inferred* means
reasoned from those observations. *Assumed* means not checked.

## Answer

**Yes. `get_ttm` corrupts some existing fields, but mostly not through the flaw #142 found.**

**The negative-quarter drop barely touches existing fields.** Observed:

- No `FLOW_TAGS` concept contains `cash`.
- The four concepts that edgartools still treats as "must be positive" lost **2 quarters in
  their whole history**, across all 23 tickers:
  - CIFR capex at 2023-12-31
  - AAL `PaymentsToAcquireProductiveAssets` at 2021-06-30, a tag that never wins a window
- That gives **3 wrong windows in 2,070**: CIFR capex at w7-w9.

Other `get_ttm` mechanisms are what corrupt values. Of 2,070 field-windows (9 fields
counting the two share legs separately, × 230 windows), observed:

| Class | Cells | Mechanism |
|---|---|---|
| clean | 1,470 | Equals the reference within 0.5%; 1,393 are exact to 0.001% |
| absent (correct `None`) | 349 | No chain tag is filed |
| gate-dropped (correct) | 83 | Engine dropped a stale combine leg (`fetch.py:1241`) |
| **cross-year fake quarter** | **62** | A derived quarter pairs a fiscal year with a YTD from another year (`calculator.py:1002`, `1024`, `1064`) |
| **mixed-vintage derivation** (new; not in #142) | **24** | A quarter is derived from an original fact while dedup keeps the restated twin (`calculator.py:584-589`, `1002`) |
| **stale tag, flagged** | **24** | Abandoned tag clamped to its last window; `ttm_stale_window` fires |
| **stale tag, unflagged** | **23** | Same, but no flag (≤185 days, or a pre-gate snapshot carries no warning text) |
| **non-consecutive sum** | **12** | A quarter is missing; the 4 latest are summed anyway (`calculator.py:1200`) |
| mixed-vintage, ambiguous | 4 | WULF gross profit; the reference itself mixes presentations |
| missing (`None`, reference exists) | 4 | `get_ttm` found fewer than 4 quarters |
| **dropped negative quarter** | **3** | The #142 flaw (`calculator.py:614`, `649`, `697`, `766`) |
| no reference / fallback, no reference | 5 / 6 | Value present but unverifiable (CAVA pre-IPO window; MSFT extension-tag D&A) |
| fallback, clean | 1 | IREN D&A through the filing fallback, matches |

**156 cells are wrong or structurally invalid** (the bold rows, plus the ambiguous and missing
rows). Observed:

- **50 of them sit at a window that a scored dimension reads** (§ Who reads the wrong cells).
- Quantified errors where a reference exists:
  - **F net income** w3-w9: −11.6% to −42.4% (cross-year fake, unflagged).
  - **JPM revenue**: +97.3% at FY2025 and +68.5% at FY2024. Fake at all 10 windows; flagged
    at only 2.
  - **CIFR capex**: outflow overstated by 13% to 77% at w0-w4 (mixed vintage), and 21% to
    300% at w7-w9 (dropped quarter).
  - **CIFR D&A** w0: −15.9% (non-consecutive).
  - **HUT revenue** w8-w9: −12.0% / −17.0%.
  - **CAVA share repurchase** w7: +38.5%.
  - **WULF gross profit** w4-w7: +4.8% to +6.9%.
  - Small ones, 0.7% to 7.2%:
    - BLDR repurchase
    - GOOGL repurchase
    - META capex
    - CIFR net income, operating income and share issuance
- **Abandoned tags** (flagged, but still scored by some whales):
  - **JNJ `operating_income`** is a TTM ending **2015-03-29** at every window (21.767B). It
    is Greenblatt's EBIT, read by `return_on_capital` and `earnings_yield`.
  - **GM gross profit** ends 2012-12-31. No scored dimension reads it.

**Capex (#142 open item): yes, hit, once.** `PaymentsToAcquirePropertyPlantAndEquipment`
trips the `property` / `equipment` keywords. Observed: only CIFR ever lost a quarter: the
derived Q4 2023 of −12.5M. Its windows w7-w9 store −96.8M, −30.8M and −40.9M against
references of −79.9M, −7.7M and −10.4M. Those windows are not read by any scored dimension
(Buffett's maintenance-capex ratio reads w0-w4). CIFR's *scored* capex windows (w0-w4) are
wrong for a different reason, mixed vintage.

**Recommendation: file an off-map owner-signed fix issue** (§ Recommendation). It is a
recommendation only. This note files nothing.

## Method

**Snapshots.** The newest snapshot per ticker, 23 files:

- AAL CCL CIFR F GM GOOGL JNJ JPM KO LULU MA META MU PG V: `2026-10-13`
- AAPL NVDA: `2026-07-27`
- BLDR: `2026-07-28`
- MSFT: `2026-07-29`
- CAVA: `2026-08-04`
- HUT IREN WULF: `2026-08-12`

Windows are `periods[0..9]`, written w0 (newest) to w9. That makes 230 windows.

**What the fetch saw (the effective cutoff).** Companyfacts rows were filtered to
`filed ≤ cutoff` before parsing. The cutoff is `fetched_at`, capped at the day before the
first net-income filing whose period ends after the snapshot's newest window.

- With that cutoff, the engine's own window walk (`_candidate_quarters` + `_ttm_value` on
  `FLOW_TAGS["net_income"]`, `fetch.py:1190-1205`) **reproduced all 230 stored window ends
  (23/23 tickers)**. It also recovered the calendar-quarter string `q` the engine used for
  each window.
- For F, KO and V (`2026-10-13`) and MSFT, the cutoff falls on 2026-07-28 (see § Side
  observations).

**Replay with the engine's own code.** Each field was re-run with
`_ttm_value(company, FLOW_TAGS[field], q)` (`fetch.py:410-428`), imported from
`whale_engine.fetch` at `178addc`. A shim exposed the parsed `EntityFacts` as
`company.facts` and `company.get_ttm`. Fidelity against the stored snapshot values, observed:

- **All `get_ttm` fields reproduce the stored value exactly**, and with the stored tag.
- Exceptions, all explained:
  - **Seven D&A cells came from the per-filing fallback**, not `get_ttm` (IREN w7; MSFT
    w4-w9, `msft:DepreciationAmortizationAndOther`, `fetch.py:1317-1360`).
  - **The share combine for AAPL, NVDA (`07-27`) and BLDR (`07-28`)** includes a stale
    issuance leg that today's freshness gate would drop. Those snapshots predate the gate
    (`e3927f0`, 2026-07-28; `fetch.py:1235-1255`). The stored value is used as ground truth.
  - **AAPL and NVDA store dividends under the pre-rename key**, because `_realign_tags`
    postdates them. The values match.

The share legs are not stored separately, only `issuance_or_purchase_of_equity_shares`. So
leg cells use the replayed leg, and the stored combine was checked against the replayed sum.

**Reference.** The engine's own `_ttm_from_filing_durations` (`fetch.py:706-753`) was applied
per tag to that tag's companyfacts durations (latest periodic filing wins per (start, end)):

- a direct 350-380-day duration ending within ±5 days of the window end, else
- FY(prior) + YTD(window) − YTD(prior year)

The engine-chosen tag is tried first, then the other chain tags. A cross-tag reference is
marked. The reference was built from the same cutoff facts as the replay, so post-fetch
restatements do not count as mismatches. Live (uncut) references differ in only a handful
of cells, such as CIFR capex w3 (309.2M cut vs 310.1M live).

**Classification**, for the engine-chosen tag's `TTMMetric`, first match wins:

1. **dropped-negative-quarter.** Quarterizing with `_is_positive_concept` forced to `False`
   produces a quarter, ending in (E−366d, E], that the real run drops.
2. **cross-year fake.** Any summed quarter is longer than 120 days. A derived Q2, Q3 or Q4
   took its subtrahend from another fiscal year (`period_start` reaches back years).
3. **stale tag.** The TTM ends more than 5 days before E.
   - It counts as *flagged* iff the engine's own `validation.stale_ttm_fields` flags that
     stored period (`validation.py:164`).
4. **non-consecutive.** The TTM ends at E but spans more than 380 days.
5. **no reference.** No chain tag has a reference at E.
6. **clean.** Within 0.5% of the reference.
7. **mixed-vintage.** Otherwise, if quarterizing over facts deduplicated *first* (latest
   filing per (start, end)) reproduces the reference.
8. **mixed-vintage, ambiguous.** Otherwise.

**Percent convention.** % = (stored − reference) / |reference|, on the signed stored value.
For the negated outflows (capex, dividends, repurchase, `fetch.py:91`), a negative % means
the stored outflow is *larger* than filed.

**Dimension map: code read only, no diagnosis run.** Sources:

- `scorers/buffett.py:95-118`, `223-262`, `293-320`, `368`, `521-545`, `708-757`
- `scorers/graham.py:65-74`, `191-271`, `280`
- `scorers/lynch.py:69-79`, `263`, `299-335`, `426-427`
- `scorers/greenblatt.py:98-125`, `255-268`, `428`

### Engine and edgartools rules relied on

| Rule | Where |
|---|---|
| TTM = freshest window across chain tags; tag order breaks ties | `fetch.py:410-428` |
| Every flow field goes through `_ttm_value(company, tags, q)`; warnings kept as `<field>_warning` | `fetch.py:1230-1262` |
| Freshness gate only for the two combine legs (>185 days → leg dropped) | `fetch.py:1235-1255` |
| Capex, dividends and repurchase stored negated | `fetch.py:91`, `1256` |
| Quarterize first (reported + derived Q2/Q3/Q4), *then* dedup by period end | `calculator.py:576-589` |
| Q2 = YTD6 − "latest quarter before", from the **un-deduplicated** list, any year | `calculator.py:614`, `1002-1003` |
| Q3 = YTD9 − "latest YTD6 before", any year | `calculator.py:649`, `1024-1025` |
| Q4 = FY − matching YTD9, falling back to the latest YTD9 before, any year | `calculator.py:697`, `1064-1066` |
| Dedup by period end: periodic form, then latest filing | `calculator.py:1138-1175` |
| Negative derived quarter dropped if `_is_positive_concept` | `calculator.py:508-548`, `614`, `649`, `697`, `766` |
| Window = 4 latest quarters ≤ `as_of`, no continuity requirement | `calculator.py:1177-1203` (`1200`) |
| `ttm_stale_window` only when the window-end text is present and lags >185 days | `validation.py:63`, `164-185`, `291-356` |
| Buffett replaces or discards a flagged-stale `periods[0]` field; other whales only WARN | `buffett.py:223-262`, `908` |

## The `cash` keyword: which chain concepts trip the positive-concept rule

Observed, by calling edgartools' own `TTMCalculator._is_positive_concept` on each tag:

- **No `FLOW_TAGS` concept contains `cash`.**
- The rule is wider than `cash`. Negative-OK keywords are checked first (`calculator.py:525-540`).

| Field | Concept | Contains `cash` | Drops negative derived quarters |
|---|---|---|---|
| net_income | `NetIncomeLoss`, `ProfitLoss` | no | no (`income` / `loss` / `profit`) |
| revenue | `RevenueFromContractWithCustomerExcludingAssessedTax` | no | **no**: `tax` is negative-OK and shadows `revenue` |
| revenue | `Revenues` | no | **yes** (`revenue`) |
| revenue | `SalesRevenueNet` | no | **yes** (`sales`) |
| revenue | `RevenueFromContractWithCustomerIncludingAssessedTax` | no | no (`tax`) |
| gross_profit | `GrossProfit` | no | no (`profit` shadows `grossprofit`) |
| operating_income | `OperatingIncomeLoss` | no | no |
| capital_expenditure | `PaymentsToAcquirePropertyPlantAndEquipment` | no | **yes** (`property`, `equipment`) |
| capital_expenditure | `PaymentsToAcquireProductiveAssets` | no | **yes** (`asset`) |
| capital_expenditure | `PaymentsForCapitalImprovements` | no | no |
| depreciation_and_amortization | all 5 tags | no | no (`depreciation`) |
| dividends_paid | all 3 tags | no | no |
| share_repurchase / share_issuance | all 3 tags | no | no |

Quarters actually dropped over each tag's full companyfacts history, all 23 tickers (observed):

- **CIFR** `PaymentsToAcquirePropertyPlantAndEquipment`: 2023-12-31, −12.5M.
- **AAL** `PaymentsToAcquireProductiveAssets`: 2021-06-30, −99M. AAL's capex resolves on the
  PP&E tag at all 10 windows, so this one has no effect.
- `Revenues` and `SalesRevenueNet`: none.

## Field × ticker × window table

One 10-character code per cell, w0 (newest) to w9.

| Code | Meaning |
|---|---|
| `c` | clean |
| `D` | dropped negative quarter |
| `Y` | cross-year fake quarter |
| `M` | mixed vintage |
| `m` | mixed vintage, ambiguous reference |
| `N` | non-consecutive sum |
| `S` | stale tag, flagged |
| `s` | stale tag, unflagged |
| `X` | missing (`None`, reference exists) |
| `R` | value present, no reference |
| `r` | filing-fallback, no reference |
| `f` | filing-fallback, clean |
| `-` | absent (correct `None`) |
| `g` | stale combine leg dropped by the engine (correct) |

Column key: NI = net_income, Rev = revenue, GP = gross_profit, OI = operating_income,
D&A = depreciation_and_amortization, Div = dividends, Iss = share_issuance leg,
Rep = share_repurchase leg.

| Ticker | Windows w0 → w9 | NI | Rev | GP | OI | Capex | D&A | Div | Iss | Rep |
|---|---|---|---|---|---|---|---|---|---|---|
| AAL | 2026-06-30 → 2024-03-31 | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `YYYYYYYYYY` | `ggggggggYY` | `gggggggggg` |
| AAPL | 2026-03-28 → 2023-12-30 | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `ssssssssss` | `cccccccccc` |
| BLDR | 2026-03-31 → 2023-12-31 | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `----------` | `YYYYYYYYYY` | `ccccccMMMM` |
| CAVA | 2026-04-19 → 2023-04-16 | `cccccccccR` | `cccccccccR` | `SSSSsccccR` | `cccccccccR` | `ccccccccc-` | `cccccccccR` | `----------` | `----------` | `ggggggsNX-` |
| CCL | 2026-08-31 → 2024-05-31 | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `NNNYYYYYYY` | `gggggYYYYY` | `YYYYYYgggg` |
| CIFR | 2026-06-30 → 2024-03-31 | `cccccccMMM` | `cccccccccc` | `----------` | `cccccccMMM` | `MMMMMccDDD` | `Nccccccccc` | `----------` | `cMMMcccccY` | `cccccccccc` |
| F | 2026-03-31 → 2023-12-31 | `cccYYYYYYY` | `cccccccccc` | `----------` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `gggggggggg` | `cccccccccc` |
| GM | 2026-06-30 → 2024-03-31 | `cccccccccc` | `cccccccccc` | `SSSSSSSSSS` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `gggggggggg` | `cccccccccc` |
| GOOGL | 2026-06-30 → 2024-03-31 | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `sccccccccY` | `----------` | `MMMMcccccc` |
| HUT | 2026-06-30 → 2024-03-31 | `cccccccccc` | `cccccccNNN` | `----------` | `cccccccccc` | `----------` | `cccccccccc` | `----------` | `----------` | `----------` |
| IREN | 2026-03-31 → 2023-12-31 | `cccccccccc` | `cccc---X--` | `----------` | `cccc---X--` | `cccc---X--` | `cccc---f--` | `----------` | `NNN-------` | `----------` |
| JNJ | 2026-06-28 → 2024-03-31 | `cccccccccc` | `cccccccccc` | `cccccccccc` | `SSSSSSSSSS` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` |
| JPM | 2026-06-30 → 2024-03-31 | `cccccccccc` | `YYYYYYYYYY` | `----------` | `----------` | `----------` | `cccccccccc` | `cccccccccc` | `gggggggggg` | `cccccccccc` |
| KO | 2026-04-03 → 2023-12-31 | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` |
| LULU | 2026-08-02 → 2024-04-28 | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `----------` | `----------` | `cccccccccc` |
| MA | 2026-06-30 → 2024-03-31 | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` |
| META | 2026-06-30 → 2024-03-31 | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` | `ccccccccMM` | `cccccccccc` | `cccccccccc` | `gggggggggg` | `cccccccccc` |
| MSFT | 2026-03-31 → 2023-12-31 | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `ccccrrrrrr` | `cccccccccc` | `cccccccccc` | `cccccccccc` |
| MU | 2026-09-03 → 2024-05-30 | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `gggggggggg` | `cccccccccc` |
| NVDA | 2026-04-26 → 2024-01-28 | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `ssssssssss` | `cccccccccc` |
| PG | 2026-06-30 → 2024-03-31 | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` | `cccccccccc` | `cccccccccN` | `cccccccccc` | `----------` | `cccccccccc` |
| V | 2026-03-31 → 2023-12-31 | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` |
| WULF | 2026-06-30 → 2024-03-31 | `cccccccccc` | `cccccccccc` | `ccccmmmmcc` | `cccccccccc` | `cccccccccc` | `cccccccccc` | `----------` | `cccccccccc` | `cccccccYYY` |

**Per-field totals** (observed; 230 cells each):

| Field | clean | D | Y | M | m | S | s | N | X | R / r | absent | gate-dropped | f |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| net_income | 219 | 0 | 7 | 3 | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 0 |
| revenue | 210 | 0 | 10 | 0 | 0 | 0 | 0 | 3 | 1 | 1 | 5 | 0 | 0 |
| gross_profit | 90 | 0 | 0 | 0 | 4 | 14 | 1 | 0 | 0 | 1 | 120 | 0 | 0 |
| operating_income | 200 | 0 | 0 | 3 | 0 | 10 | 0 | 0 | 1 | 1 | 15 | 0 | 0 |
| capital_expenditure | 193 | **3** | 0 | 7 | 0 | 0 | 0 | 0 | 1 | 0 | 26 | 0 | 0 |
| depreciation_and_amortization | 215 | 0 | 0 | 0 | 0 | 0 | 0 | 2 | 0 | 1 / 6 | 5 | 0 | 1 |
| dividends | 138 | 0 | 18 | 0 | 0 | 0 | 1 | 3 | 0 | 0 | 70 | 0 | 0 |
| share_issuance leg | 36 | 0 | 18 | 3 | 0 | 0 | 20 | 3 | 0 | 0 | 87 | 63 | 0 |
| share_repurchase leg | 169 | 0 | 9 | 8 | 0 | 0 | 1 | 1 | 1 | 0 | 21 | 20 | 0 |
| **all** | **1,470** | **3** | **62** | **24** | **4** | **24** | **23** | **12** | **4** | **5 / 6** | **349** | **83** | **1** |

## Every miss, with its reason

Values are stored / reference. The tag is the engine-chosen tag. "Flag" means the engine's
`ttm_stale_window` fires for that stored period. Grouped runs share one mechanism.

### Dropped negative quarter (the #142 flaw)

- **CIFR capex w7-w9** (2024-09-30 / 06-30 / 03-31), PP&E tag. Stored −96.8M / −30.8M /
  −40.9M vs −79.9M / −7.7M / −10.4M: **−21.2%, −299.7%, −291.8%** (outflow overstated).
  - The derived Q4 2023 (FY − YTD9 = −12.5M) is dropped. The 4 summed quarters span 456-458
    days.
  - No flag. Only the generic `ttm_stitched` WARN.

### Cross-year fake quarter (#142's "10-K-only fake TTM" and its Q2/Q3 analogues)

- **F net income w3-w9** (2025-06-30 back to 2023-12-31), `NetIncomeLoss`.
  - Stored 1.827B / 3.694B / 4.555B / 3.023B / 3.330B / 3.416B / 3.841B vs
    3.171B / 5.018B / 5.879B / 3.540B / 3.817B / 3.922B / 4.347B:
    **−42.4%, −26.4%, −22.5%, −14.6%, −12.8%, −12.9%, −11.6%**.
  - Mechanism: F's FY `NetIncomeLoss` has no same-year 9-month fact, so each Q4 = FY − **the
    2016 YTD9** (quarter `2016-10-01..2023-12-31`). Spans run 2,648-3,195 days.
  - The window *ends* on E, so nothing is flagged.
  - Why the tag wins: at **every one of w3-w9**, `ProfitLoss` gives a TTM ending on the same
    date (3.171B, 5.033B, 5.894B, 3.540B, 3.817B, 4.000B, 4.329B; observed). The tie goes to
    `NetIncomeLoss` by tag order: `>` not `>=`, `fetch.py:426`. At w0-w2, `ProfitLoss` is
    fresher and wins clean. The reference at w3, w6 and w7 comes from `ProfitLoss`; at the
    other windows it comes from `NetIncomeLoss`'s own filed durations.
  - **Net income is the window anchor**, but every window end is still right.
- **JPM revenue w0-w9**, `Revenues`. JPM files it in the 10-K only.
  - Each "Q4" = FY − the 2014 YTD9. The sum is 4 such "Q4"s: 360.030B (w0-w2),
    299.232B (w3-w6), 241.627B (w7-w9).
  - Against filed FY2025 182.447B: **+97.3%** (w2). Against FY2024 177.556B: **+68.5%**
    (w6). Other windows have no reference (no YTD revenue filed).
  - Lag 0-274 days; **flagged only at w3 and w7** (>185 days). The w0 value (lag 181) is
    unflagged.
- **BLDR share-issuance leg w0-w9**: −68.8M "proceeds", a sum of FY − older-YTD quarters
  ending 2015-12-31 (span 2,010 days).
  - It sits inside the stored combine because the snapshot predates the leg gate. The
    combine is −9.8% (w0) to −16.6% (w1) vs reference.
  - Flagged through the combine's warning at all 10 windows.
- **CCL share-repurchase leg w0-w5**: −929M, −287M, then +188M, +188M, +188M, +94M.
  - A Q2 derived from a Q1 of FY2021 (span 1,553-2,010 days). No reference, because
    repurchases are not filed for every period.
  - A **positive** repurchase leg (w2-w5) is impossible by construction (*inferred*). The
    stored combine equals this leg.
- **CIFR share-issuance leg w9**: 198.6M, span 1,278 days, no reference. The combine is
  192.0M vs a repurchase-only reference of −6.6M.
- **Zero-valued fakes** (wrong arithmetic, value 0; *inferred* numerically right because
  nothing was paid):
  - AAL dividends w0-w9: `PaymentsOfOrdinaryDividends` ending 2022-12-31, flagged.
  - CCL dividends w3-w9: flagged at w7-w9.
  - GOOGL dividends w9: before GOOGL's first dividend.
  - AAL issuance w8-w9.
  - CCL issuance w5-w9: 0, except 5M at w9.
  - WULF repurchase w7-w9: ≤0.1M.

### Mixed-vintage derivation (new: not in #142)

**Mechanism** (observed for every cell below):

1. edgartools derives each quarter from the **un-deduplicated** fact list. `_find_prior_quarter`
   takes `max` over all facts ending before the YTD (`calculator.py:1002-1003`); on a tie in
   period end, that is the first-listed, original filing.
2. Dedup by period end happens *after* derivation (`calculator.py:589`). It keeps the latest
   (restated) filing for the reported quarter.
3. When a later 10-Q restates comparatives, Q1 is restated but Q2 = YTD6 − the **original**
   Q1. Their sum no longer equals any filed YTD.

**Test.** Deduplicating facts *before* quarterizing reproduces the reference to the dollar in
all 24 cells.

| Ticker / field | Windows | Stored vs reference | Restated comparatives seen |
|---|---|---|---|
| **CIFR capex** | w0-w4 | **−13.2%, −25.2%, −48.7%, −76.8%, −22.0%** (outflow overstated) | Q1'25 24.6M → 99.7M; H1'25 55.9M → 218.2M (2026 10-Qs) |
| CIFR net income | w7-w9 | +1.2%, +3.9%, +3.4% | 2023 Q1-Q3 restated in 2024 10-Qs |
| CIFR operating income | w7-w9 | +1.4%, +2.4%, +2.1% | same |
| CIFR share issuance | w1-w3 | −0.9%, −0.8%, −1.3% | Q1'25, H1'25, FY2024 |
| BLDR repurchase | w6-w9 | +2.4%, +4.6%, +7.2%, +4.9% (outflow understated) | all of 2023 YTDs restated |
| GOOGL repurchase | w0-w3 | +2.3%, +1.3%, +0.9%, +0.7% (0.4B outflow understated) | H1'25 28.306B → 28.706B |
| META capex | w8-w9 | +0.9%, +1.0% | 2023 YTDs and FY restated |

The w2 cell for CIFR capex is the cleanest proof. The four summed quarters are exactly CY2025,
and the 10-K files FY2025 capex as 487.9M. The snapshot stores **725.4M** (observed).

**WULF gross profit w4-w7** (+6.8%, +6.9%, +4.8%, +5.0%) is the **ambiguous** variant:

- WULF re-tagged 2024 gross profit in its 2025-2026 filings: YTD9 2024 and FY2024 come only
  from comparatives filed 2025-11-10 and 2026-02-27.
- The original Q1 and Q2 2024 facts remain.
- The reference mixes the two presentations too (FY new, Q1'24 old). Neither number is on one
  basis.
- Gross profit is read by no scored dimension.

### Non-consecutive sum (a quarter is missing; the 4 latest are summed anyway, `calculator.py:1200`)

- **CIFR D&A w0**: 125.9M vs 149.8M, **−15.9%**.
  - `DepreciationDepletionAndAmortization` has no 9-month 2025 fact at the cutoff: only Q1'25
    and H1'25 comparatives, and FY2025. So Q3 and Q4 2025 cannot be derived.
  - The window sums Q1-Q2 2025 + Q1-Q2 2026 (546 days). No flag.
- **HUT revenue w7-w9**: the 6-month 10-KT transition period (2023-07-01..2023-12-31) leaves
  no Q4 2023, so the window skips it (456-458 days).
  - w8 −12.0% and w9 −17.0% vs the `…IncludingAssessedTax` tag's reference (cross-tag;
    *inferred* to be the same concept for a miner). w7 has no reference.
- **CCL dividends w0-w2**: −618M / −414M / −208M.
  - FY2025 (to 2025-11-30) files no `PaymentsOfDividends` fact, and its 9-month YTD is 0
    (observed). So Q4 FY2025 is missing (455-457 days). No reference.
  - *Inferred*: probably numerically right if no dividend was paid that quarter. Unverified.
- **IREN share-issuance leg w0-w2**: 2.738B / 2.506B / 0.958B (455-457 days). No reference.
- **CAVA repurchase leg w7**: −1.9M vs −3.1M, +38.5%.
- **PG D&A w9** (`DepreciationAndAmortization`): 456 days, no reference.

### Stale tag (abandoned tag clamped to its last window)

| Ticker / field | Windows | Stored | TTM ends | Lag | Flag |
|---|---|---|---|---|---|
| **JNJ operating income** | w0-w9 | 21.767B | **2015-03-29** | 3,290-4,109 d | yes |
| GM gross profit | w0-w9 | 10.059B | 2012-12-31 | 4,108-4,929 d | yes |
| CAVA gross profit | w0-w3 / w4 | 230.2M | 2024-10-06 | 196-560 d / 84 d | yes / **no** |
| AAPL share-issuance leg (`07-27` snapshot) | w0-w9 | +1.105B | 2021-09-25 | 826-1,645 d | **no**: pre-gate snapshot, no warning text stored |
| NVDA share-issuance leg (`07-27` snapshot) | w0-w9 | +89M | 2016-07-31 | 2,737-3,556 d | **no**: same |
| GOOGL dividends | w0 | −10.157B | 2026-03-31 | 91 d | **no** (≤185) |
| CAVA repurchase leg | w6 | −1.9M | 2023-12-31 | 112 d | **no** |

AAPL's stored combine is −77.091B vs −78.196B (+1.4%); NVDA's is +0.2% at w0.

### Missing, and no reference

- **Missing (`None` stored, a filed FY exists):** IREN revenue, operating income and capex
  at w7 (FY ending 2024-06-30). IREN's us-gaap history starts with that 10-K, so `get_ttm`
  has fewer than 4 quarters. Also CAVA repurchase at w8.
- **No reference** (value present, unverifiable):
  - CAVA w9 (2023-04-16) for NI, revenue, GP, OI and D&A: a pre-IPO window with no YTD facts.
  - MSFT D&A w4-w9 (filing fallback on the extension tag `msft:DepreciationAmortizationAndOther`,
    which companyfacts does not carry).

## Who reads the wrong cells (code read, no diagnosis run)

Which window each scored dimension reads, observed in code:

| Field | Reader | Windows |
|---|---|---|
| net_income | Buffett fundamentals, valuation; Graham valuation; Lynch valuation, fundamentals | w0 |
| net_income | Graham earnings_stability: positive count over all windows, plus w0 vs w9 growth (`graham.py:198-215`) | w0-w9 |
| net_income | Buffett `recent_trajectory` (unscored) | w0-w3 |
| revenue | Buffett fundamentals (operating margin, `buffett.py:315`, `368`); Lynch fundamentals (`lynch.py:323`) | w0 |
| revenue | Buffett valuation: maintenance-capex ratio (`buffett.py:708-727`) | w0-w4 |
| gross_profit | **none**: Buffett's present map lists `[]` (`buffett.py:99`); pricing_power reads annual | — |
| operating_income | Buffett fundamentals; Lynch fundamentals; Greenblatt return_on_capital and earnings_yield (`greenblatt.py:428`) | w0 |
| capital_expenditure | Buffett valuation | w0-w4 |
| capital_expenditure | Lynch fundamentals (FCF, `lynch.py:331`) | w0 |
| depreciation_and_amortization | Buffett valuation; Lynch fundamentals | w0 |
| dividends | Buffett management (sign only, `buffett.py:536-541`) | w0 |
| dividends | Graham financial_strength: count of windows with dividends < 0 (`graham.py:249-266`) | w0-w9 |
| issuance_or_purchase combine | Buffett management (sign only, `buffett.py:524-534`) | w0 |

Annual-period fields come from `_annual_at`, not `get_ttm`, and are outside this audit.

Wrong cells at a scored window: **50**, observed by joining the two tables above.

| Ticker | Field / class | Windows | Dimensions | Note |
|---|---|---|---|---|
| **JNJ** | operating income, stale (2015) | w0 | Buffett fundamentals; Lynch fundamentals; **Greenblatt return_on_capital, earnings_yield** | Flagged. Buffett discards it (`buffett.py:223-262`; no clean annual OI). Lynch and Greenblatt still use the 2015 value; Greenblatt only docks confidence (`greenblatt.py:41-43`). |
| **JPM** | revenue, cross-year fake | w0 | Buffett fundamentals, valuation; Lynch fundamentals | **Unflagged** (lag 181). +68% to +97% wherever checkable. Greenblatt walks JPM (SIC 6021, `greenblatt.py:98-103`). Whether Buffett or Lynch get that far for JPM was not checked. |
| JPM | revenue, cross-year fake | w1-w4 | Buffett valuation (maintenance-capex ratio) | Flagged only at w3. |
| **CIFR** | capex, mixed vintage | w0 | Buffett valuation; Lynch fundamentals (FCF) | Outflow +13.2%; unflagged. |
| CIFR | capex, mixed vintage | w1-w4 | Buffett valuation (maintenance-capex ratio) | Outflow +22% to +77%. |
| **CIFR** | D&A, non-consecutive | w0 | Buffett valuation; Lynch fundamentals | −15.9%; unflagged. |
| **F** | net income, cross-year fake | w3-w9 | Graham earnings_stability (w9 is the "oldest" in the EPS-growth test) | Unflagged. Every value stays positive (observed), so the positive-count part cannot change (*inferred*). Whether w0 vs w9 growth flips was not evaluated. |
| CIFR | net income, mixed vintage | w7-w9 | Graham earnings_stability | ≤3.9%; signs unchanged (observed). |
| AAPL, NVDA, BLDR | issuance leg, stale / fake in the stored combine | w0 | Buffett management | Combine signs match the reference sign (observed: AAPL −77.1B vs −78.2B; NVDA −45.2B vs −45.3B; BLDR −770M vs −702M). The sign-only rule cannot change (*inferred*). BLDR's combine is flagged, so Buffett's stale gate applies. |
| GOOGL | repurchase, mixed vintage; dividends, stale lag 91 | w0 | Buffett management; Graham financial_strength | Repurchase sign matches the reference (observed). Dividends have no reference at w0; the stored value is the TTM to 2026-03-31 (negative). |
| CCL | dividends, non-consecutive (w0-w2) and zero fakes (w3-w9); repurchase, fake (w0) | w0-w9 / w0 | Buffett management; Graham financial_strength | No reference; signs unverifiable. |
| IREN | issuance leg, non-consecutive | w0 | Buffett management | No reference. |
| AAL | dividends, zero fake | w0-w9 | Buffett management; Graham financial_strength | Value 0 = "not paid"; flagged. |

**Silent and material** means value off by >10% or unverifiable, no `ttm_stale_window`, and
read by a scored dimension:

- JPM revenue (w0-w2, w4)
- CIFR capex (w0-w4) and D&A (w0)
- F net income (w3-w9)
- CCL dividends and repurchase (w0)

## Recommendation

**File an off-map, owner-signed fix issue.** Reasons, all observed above:

1. **Wrong values reach scored dimensions silently.** JPM revenue (Buffett, Lynch), CIFR capex
   and D&A (Buffett valuation, Lynch FCF), F net income (Graham). Most carry only the generic
   `ttm_stitched` WARN, which Greenblatt's rubric v2 exempts from penalty and the others
   treat as informational.
2. **JNJ's Greenblatt EBIT is a 2015 TTM.** It is flagged, but Lynch and Greenblatt still
   score it. Whether a flagged-stale mandatory input should score at all is a rubric
   judgment, not a data fix.
3. **The defect classes are edgartools behaviours the engine passes through unchecked.**
   Cross-year subtrahends, mixed-vintage derivation and non-consecutive windows
   (`calculator.py:1002`, `1024`, `1064`, `589`, `1200`). #142's Decision 1 (a strict TTM gate,
   or a builder from filed FY + YTD durations, storing `None` otherwise) would remove all of
   them for the new Smith fields. The same builder already exists in the engine
   (`_ttm_from_filing_durations`, `fetch.py:706`), and it is what this audit used as the
   reference.

**Why it must be off-map and signed.** Replacing `get_ttm` for existing fields moves stored
values for at least these tickers:

- CIFR, F, JPM, BLDR, GOOGL, META, CCL, HUT, WULF and IREN
- AAPL and NVDA on any refetch

So it can move all four whales' scores: a rubric-version and golden-file change per whale (the
#40 precedent). Map #143 (Smith) does not depend on it. The Smith fields can adopt the strict
builder on their own, as #142 already concluded.

A fix issue would also need to decide:

- whether to also apply the strict builder to **annual-gap tickers** (IREN w7 "missing" would
  become filled)
- how to treat **abandoned tags** (JNJ OI, GM GP)

Both are owner judgments. This note does not decide them.

## Side observations (not part of the question)

- **Fetch dates overstate snapshot freshness for KO, V and F**, observed:
  - `KO-2026-10-13` and `V-2026-10-13` carry TTM values **identical at all 10 windows** to
    `KO-2026-08-04` and `V-2026-08-04`.
  - KO's newest window is 2026-04-03, though its 2026-07-03 10-Q was filed 2026-07-29.
  - The effective data cutoff for F, KO and V (`10-13`) is 2026-07-28.
  - *Cause not investigated.* A stale local edgartools companyfacts cache is one candidate
    (unverified). The `fundamentals_stale_vs_price` check (`validation.py:70`) exists for this
    case.
- **Pre-gate snapshots.** AAPL and NVDA (`07-27`) and BLDR (`07-28`) predate `e3927f0`, so
  they store stale issuance legs inside the combine. AAPL and NVDA also carry no leg warning
  text. Any refetch changes their combine.
- **The ±5-day window match matters for 52/53-week filers.** All stored window ends matched
  the replay exactly.

## Criteria check

| Criterion | Met? |
|---|---|
| 1. Every field × ticker × window classified | **Yes**: 2,070 leg-level cells plus the 230 stored combines (§ table). |
| 2. Every miss has a reason; mismatch % where a reference exists | **Yes**: § Every miss. Cells with no reference say so and why. |
| 3. `cash`-keyword concepts listed | **Yes**: none contain `cash`; the 4 positive-rule concepts are named. |
| 4. Wrong cells mapped to dimensions by code read | **Yes**: § Who reads, with file:line. No diagnosis run. |
| 5. Capex (#142 open item) | **Yes**: hit at CIFR w7-w9 only; those windows are unscored. |
| 6. Recommendation | **Yes**: file an off-map owner-signed fix issue (recommendation only). |

## Not verified

- Whether any whale's **score or signal** actually changes. No diagnosis was run, by
  instruction. The "signs unchanged" statements compare stored and reference values only.
- **Reference correctness under restatement.** The reference takes the latest filing per
  (start, end). Where a filer restated only some comparatives (CIFR capex w0-w1, WULF gross
  profit), the reference itself may mix bases. CIFR capex w2 is unambiguous: one filed FY fact.
- **Cross-tag references:** HUT revenue (`…Including…` vs `…Excluding…AssessedTax`) and F
  net income (`ProfitLoss` vs `NetIncomeLoss`) are assumed to be the same concept.
- **Zero-valued fakes and no-reference cells** (CCL, IREN, MSFT, CAVA w9) are unverifiable from
  companyfacts alone.
- The cause of the KO / V / F snapshot freshness gap.
