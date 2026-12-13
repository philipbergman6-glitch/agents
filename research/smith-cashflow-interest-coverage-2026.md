# Operating cash flow / interest expense coverage, live check of all 23 snapshotted tickers

Researched 2026-12-13 (single agent, live SEC read). Resolves #140, the gate for a possible
`smith` whale ([`terry-smith-fundsmith-2026.md`](terry-smith-fundsmith-2026.md) §3). Method
follows [`greenblatt-nfa-coverage-live.md`](greenblatt-nfa-coverage-live.md).

**Live, read-only.** One companyfacts JSON per ticker was pulled through edgartools 5.43.0
(the `whale_engine/uv.lock` pin), with the owner-authorised identity read from the
environment only. **All 23 pulls succeeded on the first attempt.** No `whale fetch`, no
`whale prices`, **0 Alpha Vantage calls**, no snapshot writes. Four extra SEC submissions
lookups gave the live SIC for AAPL, BLDR, MSFT and NVDA, whose snapshots carry none.

Labels: **observed** means it was read from companyfacts or the code. *Inferred* means
reasoned from those observations. *Assumed* means not checked.

## Answer

**Go-with-conditions for both fields. No-go for the obvious implementation**, which is to
append `operating_cash_flow` and `interest_expense` to `FLOW_TAGS`
(`whale_engine/src/whale_engine/fetch.py:53-87`).

- **The tags exist, and the annual path is safe.** Observed:
  - `NetCashProvidedByUsedInOperatingActivities` is filed by 23/23 tickers. The annual
    path resolves **206/208** fiscal years.
  - The interest chain resolves **167/208** fiscal years.
  - The annual path matches a filed fiscal-year duration exactly (±5 days,
    `fetch.py:190-191`, `382-407`), so it has no stale-tag trap.
  - The two misses on the OCF annual path are short first years: CIFR FY2020 and WULF FY2021.
- **TTM is where it breaks, and that decides the gate.** The engine takes whatever
  `company.get_ttm()` returns (`fetch.py:410-428`, `1231`). Only the window warnings are
  recorded (`fetch.py:1261-1262`). Flow fields have no freshness gate except combine legs
  (`fetch.py:1241`).
  - edgartools *does* turn year-to-date (YTD) cash-flow facts into quarters (Q2 = 6M − Q1,
    Q3 = 9M − 6M, Q4 = FY − 9M). That is how capex already works.
  - But it **drops any derived quarter that comes out negative when the concept name contains
    "cash"** (`edgar/ttm/calculator.py:524-527`, `614`, `649`, `697`, `766`).
  - It then sums the 4 latest quarters that remain, **whether or not they are consecutive**
    (`calculator.py:1200`).
  - Result for OCF (observed): **175/230 TTM windows are right. 48 are stored with a wrong
    value, and 21 of those raise no staleness flag.** Examples:
    - KO FY2024: +57.7% vs the filed 10-K.
    - AAL FY2025: +32.1%.
    - JPM FY2024: engine 92.300B vs filed −42.012B (sign flip).
    - WULF FY2025: 0.107B vs −0.123B (sign flip).
- **Interest expense** (`InterestExpense` → `InterestExpenseNonoperating`): **144/230 TTM
  windows are right**, and 12/23 tickers are clean at all 10.
  - Filers moved from `InterestExpense` to `InterestExpenseNonoperating` in 2023-2024
    (14 tickers, observed; 17 file IENonop). The engine's freshest-across-tags rule (`fetch.py:410-428`)
    handles that switch correctly.
  - The failures are tags that stopped or were never quarterly:
    - **AAPL:** none since FY2023.
    - **GM:** none since FY2020.
    - **BLDR:** none since 2018.
    - **META:** 10-K only.
    - **F:** quarterly only from 2025.
    - **JPM:** bank format.
    - **CAVA, LULU:** no tag at all.
  - For tags filed in 10-Ks only, edgartools builds each "Q4" by pairing a fiscal year with an
    older 9-month YTD fact (`calculator.py:1064`). It then sums four of those Q4s into a
    "TTM" covering up to 14 years. Example: META at 2026-06-30 sums four fiscal-year Q4s and
    covers 3,743 days.
- **Conditions for "go":**
  1. **A strict TTM gate or builder for the new fields.** Accept a TTM only if it ends on
     the window end and has no gaps, or build it directly from filed YTD durations.
     Otherwise store `None`. (Decision 1 below.)
  2. **Absent is not zero** for interest: LULU and CAVA file no tag.
  3. **`InterestPaidNet` stays out of the chain.** At the same fiscal year it differs from
     interest expense by −100% to +414% (observed).
- **Sequencing (#140).** The TTM decision has to land *before* the refetch of the 15
  sidecar-less snapshots. A plain `FLOW_TAGS` append would bake the 48 wrong OCF windows
  into those snapshots.
- **Optional instants:**
  - **`Goodwill`** is fine where filed, but absent ≠ 0:
    - AAPL has no fact after 2017-12-30.
    - CIFR has never filed it.
    - GM tags it only intermittently in 10-Qs.
    - F files it in 10-Ks only.
  - **`OperatingLeaseLiability`** (the total) is mostly filed in 10-Ks only. It lands on the
    exact date at 195/385 dates (51%). At Q1 the prior year-end is taken through the 135-day
    window, which is up to −15.8% off (LULU). GM never files it.
- **Banks and financials:**
  - JPM (SIC 6021) gets a sign-flipped OCF TTM, and its interest sits under the bank tag
    `InterestExpenseOperating`.
  - The four miners (SIC 6199) are the worst hit on OCF.
  - All five likely walk away under a Smith leverage-sector rule.

## Method

- **Probe.** One `download_company_facts_from_sec(cik)` per ticker, saved to the session
  scratchpad and parsed offline with edgartools' own `EntityFactsParser`. Probe scripts lived
  in the scratchpad (not committed).
- **Resolution uses the engine's own functions, not re-implementations.** The scripts
  imported them from `whale_engine.fetch` at `693b073`:
  - `_ttm_value` (`fetch.py:410-428`)
  - `_annual_at` (`382-407`)
  - `_balance_at` (`309-335`)
  - `_concept_history` (`292-306`)

  The chains were passed in as `FLOW_TAGS` would pass them.
- **Fidelity check (observed).** The script replayed `net_income` and `capital_expenditure`
  TTM at all 230 pinned windows:
  - Window end and both tags matched the snapshots **230/230**.
  - Net-income values were identical except IREN at 3 windows (≤0.25%; *inferred* to be
    later restatements, since the live data is 2 to 5 months newer).
  - Capex is a cash-flow line built from YTD facts (its `_warning` reads "derived from YTD
    or annual facts"). This proves the engine's TTM path already handles the YTD format.
- **Targets.** The newest snapshot per ticker supplies:
  - the TTM windows: `periods[*].period_end`, 10 each, 230 in total
  - the annual windows: `annual_periods[*].period_end`, 208 in total (CAVA, CIFR and HUT
    have 5 each, IREN has 3)
  - the instant checks: the union of both sets
- **`as_of`.** `get_ttm` was called with the window date. The engine passes a calendar-quarter
  string whose quarter end is on or after that date (`fetch.py:1192`, `1231`). *Assumed
  equivalent:* the two differ only if a tag files a quarter that `net_income` does not, and
  the 230/230 fidelity match supports that.
- **Window classes** (for the engine-chosen tag):
  - **clean:** the TTM ends on the window end and has no gaps.
  - **benign-gap:** it ends on the window end and covers ≤380 days, but edgartools flags a
    gap. CAVA's 16-week Q1 trips the 70-110-day test (`calculator.py:1224`). Counted as
    resolved.
  - **spur:** it ends on the window end but covers more than 380 days, so it sums
    non-consecutive quarters. Stored with only a generic `ttm_stitched` WARN.
  - **lagS:** it ends 1-185 days before the window end. Stored, and **not** flagged:
    `ttm_stale_window` fires only past 185 days (`validation.py:63`, `164-185`, `291-356`).
  - **lagF:** it lags by more than 185 days. Stored, and flagged `ttm_stale_window`.
  - **miss:** no tag resolves.
- **Percentages** compare the engine's value with a filed 10-K fiscal-year fact on the same
  end date, or one candidate tag with another on the same end. No ratios were computed.

### Engine and edgartools rules relied on

| Rule | Where |
|---|---|
| TTM = freshest window end across the fallback tags; tag order breaks ties | `fetch.py:410-428` |
| Every flow field goes through `_ttm_value(company, tags, q)` | `fetch.py:1230-1231` |
| Freshness gate only for multi-leg combine legs, not single flows | `fetch.py:1235-1255` (`1241`) |
| Gaps or warnings are recorded as `<field>_warning`; the value is kept | `fetch.py:1261-1262` |
| 10-TTM-window rule: 10 distinct net-income windows or a hard fail | `fetch.py:1190-1205` |
| Annual: first tag in list order with a 350-380-day duration ending ±5 days of the fiscal-year end; latest filing wins | `fetch.py:190-191`, `382-407`, `1090-1102` |
| Instants: latest end in `[window − 135d, window]`, first tag wins | `fetch.py:165`, `309-335` |
| `get_ttm` also matches `ifrs-full:<name>` | `edgar/entity/entity_facts.py:1666` |
| Quarterization: Q2 = 6M − Q1, Q3 = 9M − 6M, Q4 = FY − 9M | `edgar/ttm/calculator.py:550-593`, `595-787` |
| Negative derived quarter dropped for "positive" concepts; the keyword list includes `cash`, `property`, `equipment` | `calculator.py:508-548`, `614`, `649`, `697`, `766` |
| Q4 falls back to "latest YTD_9M before the date", even from another year | `calculator.py:1027-1066` (`1064`) |
| Window = 4 latest quarters ≤ `as_of`, continuity not required | `calculator.py:1177-1203` (`1200`) |
| Gap test: 70-110 days between quarter ends | `calculator.py:1205-1227` |
| edgartools `is_stale` past 185 days; the engine escalates only past 185 | `calculator.py:55`; `validation.py:63` |

## Coverage table

The TTM cell gives **clean + benign-gap / 10** and the tag(s) that resolved, then the
count for each failure class. The annual cell gives resolved / fiscal years. Instants give
exact-date / dates checked, plus the count resolved stale inside the 135-day window.
Abbreviations:

- **OCF** = `NetCashProvidedByUsedInOperatingActivities`
- **OCF-CO** = `…ContinuingOperations`
- **IE** = `InterestExpense`
- **IENonop** = `InterestExpenseNonoperating`
- **IPN** = `InterestPaidNet`, reported separately and not in the chain

| Ticker | Snapshot | SIC | OCF TTM | OCF annual | Interest TTM | Interest annual | IPN TTM | IPN annual | OpLeaseLiab | Goodwill |
|---|---|---|---|---|---|---|---|---|---|---|
| AAL | AAL-2026-10-13 | 4512 | **3/10** (OCF); spur 5, lagS 2 | 10/10 (OCF) | **10/10** (IENonop/IE) | 10/10 (IENonop/IE) | **10/10** (IPN) | 10/10 | 8/18 (+3 stale) | 18/18 |
| AAPL | AAPL-2026-07-27 | 3571 *(live)* | **10/10** (OCF) | 10/10 (OCF) | **0/10**; lagF 8, lagS 2 | 8/10 (IE) | **0/10**; lagF 8, lagS 2 | 8/10 | 6/18 (+3 stale) | 2/18 |
| BLDR | BLDR-2026-07-28 | 5211 *(live)* | **10/10** (OCF) | 10/10 (OCF) | **0/10**; lagF 10 | 2/10 (IE) | **10/10** (IPN) | 6/10 | 7/17 (+3 stale) | 17/17 |
| CAVA | CAVA-2026-08-04 | 5812 | **9/10** (OCF; 6 benign-gap); miss 1 | 5/5 (OCF) | **0/10**; miss 10 | 0/5 | **0/10**; lagS 3, spur 3, lagF 2, miss 2 | 5/5 | 4/12 (+3 stale) | 10/12 (+1 stale) |
| CCL | CCL-2026-10-13 | 4400 | **10/10** (OCF) | 10/10 (OCF) | **10/10** (IENonop) | 10/10 (IENonop/IE) | **0/10**; miss 10 | 10/10 | 6/18 (+2 stale) | 18/18 |
| CIFR | CIFR-2026-10-13 | **6199** | **0/10**; lagS 5, spur 3, lagF 2 | 4/5 (OCF) | **10/10** (IENonop/IE) | 4/5 (IENonop/IE) | **4/10**; spur 2, miss 4 | 3/5 | 12/13 | **0/13** |
| F | F-2026-10-13 | 3711 | **10/10** (OCF) | 10/10 (OCF/OCF-CO) | **2/10** (IENonop); lagF 5, lagS 2, spur 1 | 10/10 (IENonop/IE) ⚠ scope | **0/10**; miss 10 | 0/10 | 7/17 (+3 stale) | 10/17 (+3 stale) |
| GM | GM-2026-10-13 | 3711 | **10/10** (OCF) | 10/10 (OCF) | **0/10**; lagF 10 | 5/10 (IE) | **0/10**; miss 10 | 10/10 | **0/18** | 13/18 (+2 stale) |
| GOOGL | GOOGL-2026-10-13 | 7370 | **10/10** (OCF) | 10/10 (OCF) | **10/10** (IENonop/IE) | 10/10 (IENonop/IE) | **0/10**; miss 10 | 3/10 | 12/18 (+1 stale) | 18/18 |
| HUT | HUT-2026-08-12 | **6199** | **0/10**; lagS 5, spur 4, lagF 1 | 5/5 (OCF) | **8/10** (IENonop); spur 2 | 5/5 (IENonop/IE) | **7/10**; spur 3 | 5/5 | 13/13 | 11/13 |
| IREN | IREN-2026-08-12 | **6199** | **4/10** (OCF); miss 6 | 3/3 (OCF) | **4/10** (IENonop); miss 6 | 3/3 (IENonop) | **4/10**; miss 6 | 3/3 | 2/11 (+2 stale) | 3/11 (+2 stale) |
| JNJ | JNJ-2026-10-13 | 2834 | **10/10** (OCF) | 10/10 (OCF) | **10/10** (IENonop/IE) ⚠ tie | 10/10 (IENonop/IE) | **0/10**; miss 10 | 10/10 | 7/18 (+3 stale) | 18/18 |
| JPM | JPM-2026-10-13 | **6021** | **2/10** (OCF); spur 5, lagS 3 | 10/10 (OCF) | **1/10** (IE); lagF 7, lagS 2 | 8/10 (IE) | **10/10** (IPN) | 10/10 | 15/18 | 18/18 |
| KO | KO-2026-10-13 | 2080 | **6/10** (OCF); spur 3, lagS 1 | 10/10 (OCF) | **10/10** (IE) | 10/10 (IE) | **0/10**; miss 10 | 0/10 | 7/17 (+3 stale) | 17/17 |
| LULU | LULU-2026-10-13 | 2300 | **10/10** (OCF) | 10/10 (OCF) | **0/10**; miss 10 | 0/10 | **0/10**; miss 10 | 10/10 | 8/18 (+3 stale) | 18/18 |
| MA | MA-2026-10-13 | 7389 | **10/10** (OCF) | 10/10 (OCF) | **10/10** (IENonop/IE) | 10/10 (IENonop/IE) | **0/10**; miss 10 | 8/10 | 7/18 (+3 stale) | 18/18 |
| META | META-2026-10-13 | 7370 | **10/10** (OCF) | 10/10 (OCF) | **0/10**; lagF 8, lagS 2 | 9/10 (IENonop/IE) | **10/10** (IPN) | 8/10 | 7/18 (+3 stale) | 18/18 |
| MSFT | MSFT-2026-07-29 | 7372 *(live)* | **10/10** (OCF) | 10/10 (OCF) | **10/10** (IENonop/IE) | 10/10 (IENonop/IE) | **0/10**; miss 10 | 0/10 | 18/18 | 18/18 |
| MU | MU-2026-10-13 | 3674 | **10/10** (OCF) | 10/10 (OCF) | **10/10** (IENonop/IE) | 10/10 (IENonop/IE) | **0/10**; lagS 4, spur 3, lagF 3 | 10/10 | 11/17 (+1 stale) | 17/17 |
| NVDA | NVDA-2026-07-27 | 3674 *(live)* | **10/10** (OCF) | 10/10 (OCF) | **10/10** (IENonop/IE) | 10/10 (IENonop/IE) | **0/10**; lagF 4, lagS 4, spur 2 | 9/10 | 14/17 | 17/17 |
| PG | PG-2026-10-13 | 2840 | **10/10** (OCF) | 10/10 (OCF) | **10/10** (IENonop/IE) | 10/10 (IENonop/IE) | **0/10**; miss 10 | 5/10 | 5/17 (+3 stale) | 17/17 |
| V | V-2026-10-13 | 7389 | **10/10** (OCF) | 10/10 (OCF) | **9/10** (IENonop); lagF 1 | 4/10 (IENonop) | **10/10** (IPN) | 9/10 | 6/18 (+3 stale) | 18/18 |
| WULF | WULF-2026-08-12 | **6199** | **1/10** (OCF); lagS 5, spur 3, lagF 1 | 9/10 (OCF) | **10/10** (IENonop/IE) | 9/10 (IENonop/IE) | **10/10** (IPN) | 9/10 | 13/18 | 6/18 (+1 stale) |

**Totals** over 230 TTM windows:

| Field | clean | benign-gap | spur | lagS (unflagged) | lagF | miss | Annual resolved |
|---|---|---|---|---|---|---|---|
| OCF | 169 | 6 | 23 | **21** | 4 | 7 | 206/208 |
| Interest (IE → IENonop) | 144 | 0 | 3 | **8** | 49 | 26 | 167/208 |
| IPN (separate) | 75 | 0 | 13 | 13 | 17 | 112 | 151/208 |

`…ContinuingOperations` never wins a TTM window. Its newest duration ends in 2019 or earlier
for every filer except WULF. It fills only F FY2016 on the annual path. Where both OCF tags
cover the same fiscal year, they agree to 0.00% for BLDR, F and MSFT. They differ for GM
(−2.27% FY2016), AAPL (+0.62% FY2016) and WULF (+2.48% FY2023, +5.59% FY2022). In each case
OCF is first and wins.

## TTM derivability: the deciding finding

**Does the engine handle cumulative YTD cash-flow facts? Yes.** Observed:

- The quarterization at `calculator.py:550-787` turns Q1 / 6M / 9M / FY facts into quarters.
- Capex (a cash-flow line) already resolves 230/230 windows this way, matching the snapshots.
- OCF resolves cleanly at all 10 windows for 15/23 tickers: AAPL BLDR CCL F GM GOOGL JNJ LULU
  MA META MSFT MU NVDA PG V.
- In the 6 tickers with wrong windows, the failures trace to dropped quarters (below), not to
  missing YTD facts. IREN, which lacks quarterly us-gaap history before FY2025, and CAVA's
  pre-IPO window are the only cases of too few quarters.

**What breaks is how edgartools treats bad or missing quarters, and that the engine keeps
the result.**

### 1. Negative OCF quarters are dropped (OCF only)

`_is_positive_concept` (`calculator.py:508-548`) puts `cash` among the "must be positive"
keywords. None of its negative-OK keywords (`income`, `loss`, `expense` and others) appears
in `NetCashProvidedByUsedInOperatingActivities`. So when a derived Q2, Q3 or Q4 comes out
negative, edgartools logs "Data quality issue … skipping" and drops it (`614`, `649`, `697`,
`766`).

A negative operating cash flow quarter is legitimate: miners, banks, an airline's Q4, KO's
Q3 2024. `_select_ttm_window` then takes the 4 newest remaining quarters with no continuity
check (`1200`).

| Ticker | Quarters dropped (whole history) | Windows wrong | Worst observed effect |
|---|---|---|---|
| AAL | 22 | 7/10 | 2026-06-30 sums 2025-03-31, 2025-06-30, 2026-03-31, 2026-06-30 (545 days). FY2025: lag 184 days (unflagged); engine 4.094B vs filed 3.099B, **+32.1%** |
| CIFR | 16 | 10/10 | Spans up to 1,004 days. FY2025 **−74.9%**, FY2024 **−82.6%** vs filed |
| HUT | 8 | 10/10 | Spans 639-822 days. FY2025 **−58.9%**, FY2024 **−56.2%** |
| JPM | 19 | 8/10 | FY2025 engine 45.190B vs filed −147.782B; FY2024 92.300B vs −42.012B (**sign flips**) |
| KO | 1 (Q3 2024: 9-month YTD 2.85B < 6-month YTD 4.11B) | 4/10 | FY2024 engine 10.734B vs filed 6.805B, **+57.7%**. 2024-09-27 lags 91 days (unflagged) |
| WULF | 16 | 9/10 | FY2025 0.107B vs filed −0.123B; FY2024 0.052B vs −0.024B (**sign flips**) |

Of the 48 wrong OCF windows, **21 are lagS (lag ≤185 days)**. They carry no
`ttm_stale_window` flag, only the generic `ttm_stitched` WARN that every derived TTM
carries. A scorer cannot tell them apart from a clean value.

*Unverified side note:* the same keyword list includes `property` and `equipment`, so
`capital_expenditure` (`PaymentsToAcquirePropertyPlantAndEquipment`) would lose a negative
derived quarter the same way. Whether that ever happens in the pinned data was not checked.
It is out of scope and belongs to the #118 class of findings.

### 2. Tags filed in 10-Ks only become fake TTMs

When a tag has only fiscal-year facts in recent years, `_find_matching_ytd9` falls back to
"latest YTD_9M before the date" (`calculator.py:1064`), even from another year. So each
fiscal year yields a "Q4" = FY − (some old 9-month YTD), and the window sums four of them.
Observed:

| Ticker / tag | Window | TTM end | Span | Quarters summed |
|---|---|---|---|---|
| META IE | 2026-06-30 | 2023-12-31 | 3,743 d | "Q4"s of FY2019, FY2021, FY2022, FY2023 |
| F IE | 2026-03-31 | 2023-12-31 | 2,282 d | "Q4"s of FY2020-FY2023 |
| GM IE | 2026-06-30 | 2020-12-31 | 2,283 d | "Q4"s of FY2017-FY2020 |
| MU IPN | 2026-09-03 | **2026-09-03 (lag 0)** | 5,207 d | "Q4"s of FY2023-FY2026 |
| NVDA IPN | 2026-04-26 | 2025-01-26 | 4,108 d | "Q4"s of FY2022-FY2025 |

The MU case ends exactly on the window, so it gets no staleness flag at all. Only `has_gaps`
reveals it. These are the "10-K-only" filers #140 asked about:

- META IE and IENonop
- F IE (before 2025)
- IPN for CCL, GM, GOOGL (ended 2018), JNJ, LULU, MA, MU, NVDA and PG

### 3. Abandoned tags are still stored

For a single flow there is no freshness gate (`fetch.py:1241` covers combine legs only). So
a tag that stopped years ago still gives a value for every window:

- AAPL IE at 2023-09-30 for all 10 windows, lag 91-910 days.
- BLDR IE at 2018-06-30.
- JPM IE at 2024-03-31.
- V IE at 2016-03-31 for the 2023-12-31 window, lag 2,831 days.

Windows lagging more than 185 days are flagged `ttm_stale_window` (`validation.py:291-356`).
**The 8 interest windows lagging 91-184 days are not flagged:** AAPL 2, F 2, JPM 2, META 2.

### 4. Tag order wins ties, even against a gapped or different value

Both cases below are observed.

- **JNJ 2024-03-31.** Both tags end on 2024-03-31 and use the same four quarter ends. IE is
  0.844B, IENonop 0.715B, so IE is **+18.0%**. IE wins the tie. *Cause unverified:* the
  annual values tie at 0.0%, so some 10-Q quarter differs.
- **HUT 2024-06-30.** IE has a gap (span 456 days, around the 10-KT transition), while
  IENonop is clean. IE wins the tie (−1.3%).

### 5. IREN before FY2025: no quarterly us-gaap history

OCF, IE and IPN all miss the 6 windows up to 2025-03-31 because there are fewer than 4
quarters. Observed: IREN's us-gaap OCF durations start with the FY2024 10-K
(2023-07-01..2024-06-30) and the FY2025 10-Qs.

The snapshot still has net income for those windows because `get_ttm` also matches
`ifrs-full:ProfitLoss` (`entity_facts.py:1666`). IREN's earlier 6-K/20-F facts are IFRS.
The IFRS cash-flow concept has a different name, so OCF has no such fallback.

## Traps

### Interest: `InterestExpense` → `InterestExpenseNonoperating` migration (observed)

| Ticker | IE last duration end | IENonop first duration end |
|---|---|---|
| AAL, GOOGL, JNJ, PG, WULF | 2024-03-31 | 2022-06-30 to 2023-01-01 (comparatives) |
| CCL | 2024-02-29 | 2022-11-30 |
| CIFR, HUT | 2024-06-30 | 2023-09-30 / 2022-06-30 |
| MA | 2024-09-30 | 2022-12-31 |
| MSFT | 2024-06-30 | 2023-06-30 |
| MU | 2024-05-30 | 2022-09-01 |
| NVDA | 2024-04-28 | 2023-01-29 |
| F | 2023-12-31 (10-K only) | 2023-12-31 (quarterly from 2025) |
| META | 2023-12-31 (10-K only) | 2022-12-31 (10-K only, ends 2025-12-31) |
| KO | still filed (2026-10-02) | 2022-12-31; both filed in parallel |
| V | 2016-03-31 | 2022-09-30 |
| AAPL, BLDR, GM, JPM | 2023-09-30, 2018-06-30, 2020-12-31, 2024-03-31 | never |

**Where both tags cover the same end, they agree to 0.0%:**

- annual: AAL, CCL, CIFR, GOOGL, HUT, JNJ, KO (4 years), MA, META, MSFT, MU, NVDA, PG, WULF
- TTM: KO at all 9 shared windows

The exceptions:

- **F FY2023: IE 7.613B vs IENonop 1.302B, +484.7%.** First-tag-wins picks IE. F's annual
  interest series also changes scope over time:

  | Fiscal years | Tag | Value |
  |---|---|---|
  | FY2016 | IE | 0.894B |
  | FY2017-FY2022 | IE | 4.364B to 5.409B |
  | FY2023 | IE | 7.613B |
  | FY2024-FY2025 | IENonop | 1.115B / 1.254B |

  *Inferred:* IE includes Ford Credit's interest and IENonop is "Company excluding Ford
  Credit". Unverified; no filing text was read. F also files `InterestExpenseOther` and
  `InterestExpenseDebt` for some years.
- **JNJ 2024-03-31 TTM: +18.0%** (see TTM derivability §4).

### OCF

See the table in TTM derivability §1. All other tickers: no trap. Both OCF tags agree where
they overlap, apart from the GM, AAPL and WULF gaps noted under Totals.

### `InterestPaidNet` is not interest expense (observed, same fiscal year, IPN vs the chain's value)

| Ticker | IPN vs interest expense |
|---|---|
| CIFR | −96% to −100% (FY2023-FY2025) |
| META | −100% (FY2017, FY2021, FY2022), −32% / −40% (FY2024 / FY2025) |
| WULF | −43% to −83% (FY2022-FY2025) |
| HUT | −55% to −80% (FY2023-FY2025) |
| JNJ | **+92% to +414%** (FY2019-FY2025) |
| MU | −7% to −59%, then **+86%** (FY2026) |
| CCL | −3% to −33% |
| MA | −7% to −18% |
| AAL, NVDA (recent years), PG, V, GM, JPM | within about ±13%, except AAL FY2020 −23% and JPM FY2020 +31% |

*Inferred:* capitalised interest, non-cash interest (convertibles, PIK) and timing explain
the miners and META. The JNJ excess is unexplained. Either way, putting IPN in the chain would
silently change the concept for exactly the filers that need the fallback.

### `OperatingLeaseLiability` (optional)

Most filers tag the total only in the 10-K. Their 10-Qs carry
`OperatingLeaseLiabilityCurrent` and `OperatingLeaseLiabilityNoncurrent`. So:

- At Q1 the 135-day window takes the prior year-end total.
- At Q2 and Q3 nothing resolves.

Stale Q1 value vs Current + Noncurrent on the exact date:

| Ticker | Error |
|---|---|
| LULU | −15.8% (2026-05-03), −7.7% (2025-05-04) |
| META | −10.2% (2026-03-31) |
| F | +9.5% (2024-03-31), −6.9% (2025-03-31) |
| CAVA | −4.2% to −8.2% |
| AAL, BLDR, CCL, GOOGL, IREN | within ±3.1% |

Where the total was filed, it equalled the pair (GOOGL 2025-12-31; JNJ 2019-12-29 is +1.5%).

**GM never files the total.** JNJ, JPM and MSFT file the total but not the pair (MSFT 18/18
on the total).

### `Goodwill` (optional)

These are misses, not traps: no stale-value conflicts. Absent ≠ 0, as in #107:

- **AAPL:** no fact after 2017-12-30.
- **CIFR:** never filed.
- **GM:** intermittent in 10-Qs; last fact 2025-12-31. 2024-06-30, 2024-09-30 and
  2026-06-30 miss. 2024-03-31 and 2026-03-31 resolve stale to the prior year-end.
- **F:** 10-K only. Q1 resolves stale; Q2 and Q3 miss.
- **IREN:** sparse.
- **WULF:** only since 2024-12-31.
- **CAVA:** FY2021 missing.

## Misses with reasons

Every TTM window that is not clean or benign-gap, and every annual miss.

**Operating cash flow**

- **AAL:** 7 TTM windows. Negative derived quarters were dropped: 5 spur, plus 2 lagS at
  2025-12-31 and 2025-09-30, which end 2025-06-30.
- **CAVA:** 1 TTM window (2023-04-16), fewer than 4 quarters. *Inferred:* the quarterly
  history starts with the first 10-Q after the June 2023 IPO. The 6 benign-gap windows
  (16-week Q1) cover 363-370 days and count as resolved.
- **CIFR:** 10/10 TTM windows, from dropped negative quarters. Annual FY2020 misses: the only
  FY2020 OCF fact is the stub 2020-06-24..2020-12-31. The snapshot's FY2020 anchor is a
  full-year net-income fact from a 10-K/A.
- **HUT:** 10/10 TTM windows, from dropped negative quarters.
- **IREN:** 6 TTM windows (≤2025-03-31). There are no us-gaap quarterly facts before FY2025;
  earlier facts are IFRS 6-K filings (see TTM derivability §5).
- **JPM:** 8 TTM windows, from dropped negative quarters (a bank).
- **KO:** 4 TTM windows. One negative derived Q3 2024 was dropped.
- **WULF:** 9 TTM windows, from dropped negative quarters. Annual FY2021 misses: OCF covers
  only 2021-02-08..2021-12-31 (326 days, inception stub). The snapshot's FY2021 anchor is a
  full-year net-income fact from a **DEF 14A** (observed).

**Interest expense**

- **AAPL:** 10 TTM windows plus annual FY2024 and FY2025. IE was last filed for FY2023, and
  there is no IENonop. AAPL files no other us-gaap interest-expense tag in the last 3 years.
  *Inferred:* it stopped disclosing interest expense separately.
- **BLDR:** 10 TTM windows plus annual FY2018-FY2025. IE ended in 2018 and there is no
  IENonop. BLDR files `InterestIncomeExpenseNonoperatingNet` (net, a different concept;
  10/10 TTM) and IPN (10/10 TTM).
- **CAVA:** all TTM and annual windows. No IE or IENonop ever. It files
  `InterestIncomeExpenseNonoperatingNet` (net). Its IPN is 0.16M to 0.77M a year.
  *Inferred:* no funded debt.
- **CIFR:** annual FY2020 (stub year, as for OCF).
- **F:** 8 TTM windows. IE is 10-K only and ends FY2023. IENonop has fewer than 4 quarters
  until 2025-12-31. The result is 5 lagF, 2 lagS and 1 spur.
- **GM:** 10 TTM windows plus annual FY2021-FY2025. IE ended FY2020, and companyfacts shows
  no us-gaap interest-expense tag after that. *Inferred:* a company-extension tag, which
  companyfacts does not carry.
- **HUT:** 2 TTM windows, both spur. At 2024-06-30 the tie went to the gapped IE. At
  2024-03-31, IE is gapped and IENonop has fewer than 4 quarters.
- **IREN:** 6 TTM windows (pre-10-Q, as for OCF).
- **JPM:** 9 TTM windows plus annual FY2024 and FY2025. IE ended 2024-03-31. JPM files the
  bank-format `InterestExpenseOperating` (10/10 TTM) and component tags (deposits,
  long-term debt, repo and others).
- **LULU:** all TTM and annual windows. No interest-expense tag at all. IPN is 0.008M to
  5.2M a year. *Inferred:* no funded debt.
- **META:** 10 TTM windows plus annual FY2020. IE and IENonop are 10-K only. Quarterly
  interest appears only as `InterestExpenseDebt`, which is gapped (0/10 clean). For FY2020
  there is no IE or IENonop fact. *Inferred:* no debt that year; unverified.
- **V:** 1 TTM window (2023-12-31): IENonop has fewer than 4 quarters, so stale IE from
  2016 wins. Annual FY2016-FY2021 miss: V files no us-gaap interest-expense duration for
  those years (only `IncomeTaxExaminationInterestExpense`).
- **WULF:** annual FY2021 (stub year).

**`InterestPaidNet` (separate):**

- **10-K only, so no TTM:** CCL, GM, JNJ, LULU, MA, PG, plus MU and NVDA, which give spur or
  lag values instead.
- **Ended:** GOOGL (last 2018), F (last 2013), AAPL (FY2023).
- **Never filed:** KO and MSFT. KO and JNJ use `InterestPaid` in 10-Ks only.
- **Partial:**
  - CAVA has no 10-Q Q1 discrete fact, so gaps.
  - CIFR has fewer than 4 quarters before 2025.
  - IREN misses the pre-10-Q windows.

## Other interest tags filers actually use (listed, not a chain)

These are us-gaap duration tags with a fact within 200 days of the newest window
(**Q** = filed in 10-Qs, **K** = 10-K only).

| Tag | Filers |
|---|---|
| `InterestExpenseOperating` | JPM (Q; 10/10 TTM; bank format) |
| `InterestExpenseDebt` | META (Q; gapped), IREN (Q; fewer than 4 quarters), MA (K) |
| `InterestExpenseDebtExcludingAmortization` | HUT (Q; 7/10), IREN (Q) |
| `InterestExpenseOther` | WULF (Q; 4/10), F (annual FY2019-FY2024) |
| `InterestIncomeExpenseNonoperatingNet` (net, includes interest income) | BLDR (Q; 10/10), CAVA (Q; 2/10 clean) |
| `FinanceLeaseInterestExpense` (component) | AAL, BLDR, F (K); CIFR, GOOGL, HUT, IREN, META, MSFT, WULF (Q) |
| `InterestPaid` (older cash-paid tag) | JNJ, KO (K) |
| JPM components | `InterestExpenseDeposits`, `…LongTermDebt`, `…ShortTermBorrowings`, `…TradingLiabilities`, `…FederalFundsPurchased…`, `…BeneficialInterests…VIEs` |

## Banks and financials

- **JPM (SIC 6021):**
  - The OCF TTM is wrong at 8/10 windows, with sign flips.
  - A bank's operating cash flow is dominated by trading and loan flows. *Inferred:* it is
    not meaningful for cash conversion anyway.
  - JPM's interest expense is its cost of funding, tagged `InterestExpenseOperating`.
    *Inferred:* interest cover does not apply.
  - The Smith OM names banks among the leverage-dependent sectors
    ([`terry-smith-fundsmith-2026.md`](terry-smith-fundsmith-2026.md) §3, C5).
- **CIFR, HUT, IREN, WULF (SIC 6199 "Finance Services"):**
  - These are the worst OCF cases, because negative quarters are common.
  - As in the Greenblatt note, a "SIC 60-67" walk-away would catch them too.
- **V and MA (7389):** not financials by SIC. Their OCF and interest resolve cleanly.

## Open design decisions for the owner

1. **TTM builder for the new fields.** Pick one:
   - **(a) Strict gate on `get_ttm`:** accept only `as_of_date == window_end` and either no
     gaps or a span ≤ about 380 days (the CAVA carve-out); otherwise `None`. OCF would then
     be `None` at the 48 wrong windows (AAL CIFR HUT JPM KO WULF), and interest at its 60.
   - **(b) Engine-side builder from filed durations** (FY + YTD_n − prior YTD_n at the
     window end). This would recover the negative-quarter windows exactly. It is new code,
     and the `_ttm_from_filing_durations` D&A fallback at `fetch.py:706` is a precedent.
   - **(c) An upstream edgartools fix** for the `cash` keyword and the cross-year 9-month
     fallback. It is not in 5.43.0.
2. **Whether the same gate applies to existing flow fields.** That would be a scoring change,
   needing a signed review and `rubric_version` (#118 class). Not assessed here.
3. **`InterestPaidNet` in the interest chain.** The evidence is against it: −100% to +414% vs
   expense at the same fiscal year. It would be the only resolver for BLDR, META and JPM TTM.
4. **Tie order within the chain.** IE is being retired. IENonop → IE would have avoided the
   JNJ (+18.0%) and HUT (gapped) ties. Elsewhere the tags agree to 0.0%.
5. **Absent ≠ zero for interest.** LULU and CAVA file no tag, and AAPL and GM stopped. Decide
   whether interest cover is "not applicable (no debt)", a walk-away, or unscorable. By the
   hard-fail rule it must never be a silent 0. Telling "no debt" from "untagged" needs
   `long_term_debt`/`short_term_debt` evidence, not this field.
6. **Extra tags.** Whether to add any of these:
   - `InterestExpenseOperating`: JPM only, and probably a walk-away anyway.
   - `InterestExpenseDebt`: META's only quarterly tag, but gapped.
   - `InterestExpenseDebtExcludingAmortization`: HUT.

   Net tags (`InterestIncomeExpenseNonoperatingNet`) are a different concept. AAPL and GM have
   nothing usable in companyfacts.
7. **F's annual interest scope break** (+484.7% at FY2023 between tags; series about 5× apart
   before and after FY2024). Either a per-filer walk-away or accept it.
8. **`OperatingLeaseLiability`**, if wanted: add a Current + Noncurrent pair rung
   (freshest-across, named total wins ties, the NFA precedent), or skip it. GM never files
   the total.
9. **`Goodwill`**, if wanted: `Goodwill` alone, absent ≠ 0 (AAPL, CIFR, GM 2026, F in
   10-Qs).
10. **Sequencing.** Decide item 1 before the pending refetch (#140 sequencing). The annual
    path can ship as-is.

## Unverified / open

- Whether every dropped OCF quarter is a true negative quarter. *Inferred* yes: each comes
  from filed YTDs (e.g. KO 9-month YTD 2.85B < 6-month YTD 4.11B). No filing text was read.
- The causes of JNJ +18.0% (2024-03-31), F's IE scope, and JNJ's IPN running above its
  expense.
- That GM and V use company-extension interest tags. Companyfacts carries no extensions, so
  this can't be seen either way (as in the Greenblatt note).
- The `as_of` equivalence (Method). It is supported by the 230/230 fidelity match.
- The live data is newer than the snapshots (pulled 2026-12-13 vs 2026-07-26 to 2026-10-13).
  Restated values may differ slightly from what fetch saw, as with IREN's net income at
  ≤0.25%.
- Whether capex is ever hit by the same negative-quarter drop. Not checked.

## Sources

- **Live SEC companyfacts** via edgartools 5.43.0, pulled 2026-12-13, one pull per ticker,
  all on the first attempt. CIKs:

  | | | | | | |
  |---|---|---|---|---|---|
  | AAL 6201 | AAPL 320193 | BLDR 1316835 | CAVA 1639438 | CCL 815097 | CIFR 1819989 |
  | F 37996 | GM 1467858 | GOOGL 1652044 | HUT 1964789 | IREN 1878848 | JNJ 200406 |
  | JPM 19617 | KO 21344 | LULU 1397187 | MA 1141391 | META 1326801 | MSFT 789019 |
  | MU 723125 | NVDA 1045810 | PG 80424 | V 1403161 | WULF 1083301 | |

  Live SIC (submissions) for AAPL 3571, BLDR 5211, MSFT 7372, NVDA 3674.
- **`whale_engine/src/whale_engine/fetch.py` at `693b073`:**
  - `FLOW_TAGS` at 53-87
  - `BALANCE_STALENESS_DAYS` at 165
  - `_ANNUAL_DAYS` / `_END_MATCH_DAYS` at 190-191
  - `_concept_history` at 292-306
  - `_balance_at` at 309-335
  - `_annual_at` at 382-407
  - `_ttm_value` at 410-428
  - `_ttm_from_filing_durations` at 706
  - `_fetch_annual_periods` at 1060-1135
  - `_collect_periods` at 1183-1314
- **`whale_engine/src/whale_engine/validation.py` at `693b073`:**
  - `STALE_WINDOW_DAYS` at 63
  - `stale_ttm_fields` at 164-185
  - `_check_ttm_warnings` at 291-356
- **edgartools 5.43.0** (`whale_engine/.venv/.../edgar/`):
  - `ttm/calculator.py` at 28-55, 139-217, 508-548, 550-787, 1027-1066, 1177-1227
  - `entity/entity_facts.py` at 1659-1676
- **Snapshots (read-only):** `whale_engine/snapshots/{AAL-2026-10-13, AAPL-2026-07-27,
  BLDR-2026-07-28, CAVA-2026-08-04, CCL-2026-10-13, CIFR-2026-10-13, F-2026-10-13,
  GM-2026-10-13, GOOGL-2026-10-13, HUT-2026-08-12, IREN-2026-08-12, JNJ-2026-10-13,
  JPM-2026-10-13, KO-2026-10-13, LULU-2026-10-13, MA-2026-10-13, META-2026-10-13,
  MSFT-2026-07-29, MU-2026-10-13, NVDA-2026-07-27, PG-2026-10-13, V-2026-10-13,
  WULF-2026-08-12}.json`.
- **Related:** #118 (stale-tag trap), #107 / #116 (NFA coverage precedent).
