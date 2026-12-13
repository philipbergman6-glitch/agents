# Smith metric preview across the 23-ticker roster (research preview, not a diagnosis)

Researched 2026-12-13 (single agent, live SEC read). Resolves #146, part of map #143. Precedent:
#116 (preview before a rubric lock). Inputs: the #145 field builder
(`whale_engine/src/whale_engine/fetch.py:496-557`, PR #153) and the newest pinned snapshot's
`market_cap`. Background: [`terry-smith-fundsmith-2026.md`](terry-smith-fundsmith-2026.md),
[`smith-cashflow-interest-coverage-2026.md`](smith-cashflow-interest-coverage-2026.md) (#140),
`research/existing-flow-fields-ttm-audit-2026.md` (#144, on branch
`research/existing-flow-fields-ttm-audit`).

**Not a diagnosis.** Every ratio in this note is a ***research preview***: computed by a
throwaway script from engine-built fields, never by the engine's scorers. **Fundsmith publishes no
thresholds.** No bar here is Smith's; the one bar used (ROCE ≥ 15% in the annual view) is
**INVENTED** for counting only. Greenblatt's 6% earnings-yield hurdle is not used or relabelled.

**Expected output (stated before the work).** 23 rows (one per roster ticker) of TTM metrics,
a 10-fiscal-year consistency view, min/median/max distributions, a FCF-yield date check, an
absent-interest table, Buffett + Greenblatt engine signals, and the four special sections.
**Success criteria:** 23/23 rows; every blank cell carries a stated reason; every ratio labelled
*research preview*; no un-labelled bar; 0 Alpha Vantage calls; no snapshot writes; identity
never echoed. Checked at the end (§ Criteria check).

**Live, read-only.**

- One companyfacts pull per ticker through edgartools **5.43.0** (`_edgartools_version()`,
  `fetch.py:270`; the `whale_engine/uv.lock` pin). **23/23 pulls succeeded on the first
  attempt** (live read 2026-12-13).
- Identity from the environment only, through `_edgar_company` → `_require_identity`
  (`fetch.py:262-267`, `252`). Never printed, logged or written (grep check, § Criteria check).
- No `whale fetch`, no `whale prices`, nothing that calls `fetch_snapshot`,
  `_derive_market_cap` or `_av_*`: **0 Alpha Vantage calls**. No `--market-cap`. No snapshot
  writes (`git status --porcelain` clean before and after). No engine change.

Labels: **observed** = read from companyfacts, a snapshot, engine output or the code.
*Inferred* = reasoned from those. *Assumed* = not checked.

## Answer

**23/23 tickers have a row; every blank has a reason** (engine `_missing_reason` text or a
stated computed condition). All values are ***research preview***. Observed:

- **TTM ends** (latest end where the net-income chain builds): 2026-08-31 (CCL) … 2026-11-01
  (LULU); 15/23 at 2026-09-30.
- **Headline distributions** (TTM, printed values only):
  - ROCE FT2013 median **18.1%** (n 21; CIFR −9.2% … NVDA 75.2%); "operating capital" form
    median **19.3%** (WULF −11.8% … MA 89.3%). The cash deduction lifts cash-rich names most (MA
    62.6% → 89.3%, LULU 26.9% → 32.6%).
  - Op margin median 16.6% (n 21); gross margin median 62.3% but **n 9** (12 never file
    `GrossProfit`).
  - Cash conversion median 0.95 (n 16); interest cover median 10.0× (n 15); net debt / equity
    median 0.39 (n 15); FCF yield median 3.1% (n 21).
- **Coverage is the binding constraint, not the values.** Gross margin 9/23, interest cover
  15/23, net debt / equity 15/23. Notable blanks:
  - **JNJ**: `OperatingIncomeLoss` builds at no TTM end and no FY end in 10 years → both ROCEs,
    op margin and interest cover blank everywhere.
  - **JPM**: all 8 metrics blank (no OI, GP, current liabilities, capex or LTD in chain; revenue
    FY-only; interest unbuildable since FY2024).
  - **Interest absent (7):** AAPL, BLDR, GM, META untagged (debt present); CAVA, LULU look like
    no debt; JPM bank format (§ Interest cover).
  - **Debt untagged in chain:** F, GM, HUT (no LTD/STD at the TTM end despite total liabilities of
    8.4B / 255.5B / 224.7B for HUT / F / GM); **AAL negative equity** (−4.22B) → net debt / equity suppressed, ROCE flagged.
- **FCF yield: 9/23 mismatched dates** (TTM end newer than the snapshot `market_cap` date): AAPL,
  BLDR, CAVA, HUT, IREN, LULU, MSFT, NVDA, WULF.
- **F interest scope break:** FY2022 `InterestExpense` 4.593B → FY2023 onward
  `InterestExpenseNonoperating` 1.115-1.440B. Interest cover steps 1.37× (FY2022) → 4.19×
  (FY2023) from the tag switch alone; FY2023 under the old tag would be 0.72×.
- **SIC 6199 = CIFR, HUT, IREN, WULF** ("Finance Services"): every one has negative TTM ROCE, op
  margin and interest cover; `GrossProfit` absent for 3/4; HUT files no capex in chain.
- **IREN:** us-gaap history starts at FY ending 2023-06-30, all from its first 10-K (filed
  2025-08-28) onward → 4 annual years, ROCE computable 3/4.
- **Buffett correlation (observed, no verdict):** a median split on TTM ROCE separates Buffett's
  *score* with no overlap (above 54.5-88.9%, below 11.1-44.4%), and Greenblatt's
  return-on-capital dimension (5/5 vs 0-1/5). Buffett's *signal* does not track it: 8/10
  above-median names are bearish, each with margin of safety ≤ −0.30 (the valuation gate).

## Method

Scripts (session scratchpad, not committed; run as `cd whale_engine && uv run python <script>`):

| Script | Does | Network |
|---|---|---|
| `smith146/pull_fields.py` | Per ticker: `_edgar_company` → `_concept_history` for every `FLOW_TAGS`, `BUILT_FLOW_TAGS`, `BALANCE_TAGS`, ST-debt, NFA, `LIABILITIES_TOTAL_TAG`, `SHARES_PROXY_TAG` tag (the same set `_collect_periods` builds, `fetch.py:1363-1384`); SIC via `_company_sic`; writes `raw/<T>.json` | SEC companyfacts + submissions only |
| `smith146/run_diagnose.py` | `uv run whale diagnose T --whale buffett` / `--whale greenblatt` on the default (newest) snapshot; keeps signal, rubric_version, score, dimension scores, or stderr verbatim → `diagnose.json` | none |
| `smith146/compute.py` | Ratios (*research preview*) from `raw/` + newest snapshot `market_cap` + `diagnose.json` → `computed.json` | none |
| `smith146/render.py` | Tables in this note → `tables.md` | none |
| `smith146/corr.py` | Median-split cross-tab (§ signals) → `corr.md` | none |
| `smith146/assemble.py` | Stitches this note from the template + tables | none |

**Fields (all from the engine's own functions, imported, not reimplemented):**

- **TTM window end** per ticker = the latest duration end, over the net-income chain's histories,
  at which `_built_flow_hit(FLOW_TAGS["net_income"], …, stitch=True)` builds (the engine anchors
  windows on net income, `fetch.py:1340-1350`; here the strict builder replaces `get_ttm`).
  Every field is taken at that one end.
- **Flows:** revenue, gross_profit, operating_income, net_income, capital_expenditure via
  `_built_flow_hit(FLOW_TAGS[f], histories, end, stitch)` (`fetch.py:527`; chains
  `fetch.py:60-87`); a miss carries `_missing_reason` text (`fetch.py:546`).
  operating_cash_flow + interest_expense via `_build_engine_ttm` (`fetch.py:496`; chains
  `BUILT_FLOW_TAGS`, `fetch.py:106-114`). TTM: `stitch=True` (direct 12-month duration, else
  FY + YTD − prior YTD, one tag, `fetch.py:454-493`). Annual: `stitch=False` (exact
  fiscal-year duration, `_annual_at`, `fetch.py:407`). Capex is filed positive; `|capex|` used.
- **Balance:** `_build_balance` itself (`fetch.py:1125`) at the window end / FY end:
  `_balance_at` over `BALANCE_TAGS` (`fetch.py:117-146`; first tag with a value within
  `BALANCE_STALENESS_DAYS` = 135, `fetch.py:190`), total_liabilities derived from
  `LiabilitiesAndStockholdersEquity` − equity where `Liabilities` is unfiled (`fetch.py:182`,
  `1156-1173`), short-term debt = `DebtCurrent` else sum of one tag per slot
  (`fetch.py:153-159`, `1183-1205`).
- **Annual view:** the 10 newest fiscal-year ends from `_annual_fiscal_year_ends` over the
  net-income chain (`fetch.py:390`, same rule as `_fetch_annual_periods`, `fetch.py:1226-1229`).
- **market_cap:** top-level `market_cap` of each ticker's newest `snapshots/<T>-YYYY-MM-DD.json`
  (never refetched; `MA-2026-07-29.json`, the poisoned fixture, is not the newest MA file and was
  not read). Its date is parsed from `market_cap_source` (`cboe.close@…` /
  `global_quote.price@…`), else `fetched_at` (the two yfinance-era files, AAPL and NVDA).

**Ratio definitions (all *research preview*):**

| Metric | Formula | Not printed when |
|---|---|---|
| ROCE FT2013 | OI / (equity + total_liabilities − current_liabilities) | any input None; capital employed ≤ 0 |
| ROCE "operating capital" | OI / (equity + TL − CL − cash) | same; operating capital ≤ 0 |
| Gross margin | gross_profit / revenue | either None |
| Op margin | OI / revenue | either None |
| Cash conversion | (OCF − \|capex\|) / net_income | any None; net income ≤ 0 (sign meaningless) |
| Interest cover | OI / interest_expense | either None (printed when OI < 0, flagged ‡) |
| Net debt / equity | (LTD + STD − cash) / equity | LTD or STD None (missing ≠ 0); **equity ≤ 0 (flagged, ratio suppressed)** |
| FCF yield | (OCF − \|capex\|) / snapshot market_cap | OCF or capex None |

**Shipped snapshots vs this preview.** The pinned snapshots carry edgartools `get_ttm` values for
revenue, gross_profit, operating_income, net_income and capex; #144 found those wrong at some
windows (e.g. F net income −12…−42%, JPM revenue +68…+97%, CIFR capex +13…+77% outflow). This
preview deliberately uses the strict builder, so **a future Smith scorer that reads the existing
snapshot fields could see different numbers** than the ones below. Cross-check (*observed*): only
3/23 newest snapshots hold a period ending at the live TTM end (CCL 2026-08-31, KO 2026-10-02,
MU 2026-09-03); at those, **0 fields differ from the builder by > 1%**. The other 20 snapshots stop
1-2 quarters earlier, so no like-for-like comparison exists.

## TTM metrics, 23 tickers (*research preview*)

‡ = printed with a flag (see flags column). — = blank; every blank's reason is in the next table.

| Ticker | SIC (`_company_sic`) | TTM end | ROCE FT2013 | ROCE op-cap | Gross margin | Op margin | Cash conv | Int cover | Net debt/Eq | FCF yield | flags |
|---|---|---|---|---|---|---|---|---|---|---|---|
| AAL | 4512 Air Transportation, Scheduled | 2026-09-30 | 2.6%‡ | 2.7%‡ | — | 1.6% | — | 0.6× | — | -1.1% | ROCE FT2013: negative equity (-4.22B) inside capital employed; ROCE op-cap: negative equity (-4.22B) inside capital |
| AAPL | 3571 Electronic Computers | 2026-09-26 | 67.4% | 79.7% | 48.8% | 33.0% | 1.03 | — | 0.39 | 2.8% | FCF-yield dates mismatched |
| BLDR | 5211 Retail-Lumber & Other Building Materials Dealers | 2026-09-30 | 3.2% | 3.2% | 28.5% | 2.1% | 6.19 | — | 1.12 | 3.2% | FCF-yield dates mismatched |
| CAVA | 5812 Retail-Eating  Places | 2026-10-04 | 5.2% | 6.7% | — | 4.9% | 0.62 | — | — | 0.5% | FCF-yield dates mismatched |
| CCL | 4400 Water Transportation | 2026-08-31 | 11.5% | 11.8% | — | 16.0% | 1.01 | 3.7× | 1.60 | 8.9% |  |
| CIFR | 6199 Finance Services | 2026-09-30 | -9.2% | -10.3% | — | -387.2% | — | -2.6×‡ | 8.36 | -57.1% | Int cover: OI < 0 |
| F | 3711 Motor Vehicles & Passenger Car Bodies | 2026-09-30 | -4.0% | -4.5% | — | -3.8% | — | -5.0×‡ | — | 10.7% | Int cover: OI < 0 |
| GM | 3711 Motor Vehicles & Passenger Car Bodies | 2026-09-30 | 2.4% | 2.7% | — | 2.6% | 3.56 | — | — | 19.9% |  |
| GOOGL | 7370 Services-Computer Programming, Data Processing, Etc. | 2026-09-30 | 18.1% | 19.3% | — | 33.3% | 0.08 | 51.0× | 0.10 | 0.5% |  |
| HUT | 6199 Finance Services | 2026-09-30 | -7.6% | -7.7% | — | -226.9% | — | -4.0×‡ | — | — | Int cover: OI < 0; FCF-yield dates mismatched |
| IREN | 6199 Finance Services | 2026-09-30 | -6.9% | -8.8% | — | -128.5% | — | -9.4×‡ | 1.25 | -17.3% | Int cover: OI < 0; FCF-yield dates mismatched |
| JNJ | 2834 Pharmaceutical Preparations | 2026-09-27 | — | — | 67.6% | — | 1.28 | — | 0.34 | 3.2% |  |
| JPM | 6021 National Commercial Banks | 2026-09-30 | — | — | — | — | — | — | — | — |  |
| KO | 2080 Beverages | 2026-10-02 | 18.8% | 22.5% | 62.3% | 30.0% | 0.98 | 10.0× | 0.75 | 3.5% |  |
| LULU | 2300 Apparel & Other Finishd Prods of  Fabrics & Similar Matl | 2026-11-01 | 26.9% | 32.6% | 56.4% | 16.6% | 1.00 | — | — | 13.1% | FCF-yield dates mismatched |
| MA | 7389 Services-Business Services, NEC | 2026-09-30 | 62.6% | 89.3% | — | 58.6% | 0.95 | 26.2× | 2.04 | 3.1% |  |
| META | 7370 Services-Computer Programming, Data Processing, Etc. | 2026-09-30 | 19.1% | 19.6% | — | 32.9% | 0.38 | — | 0.27 | 1.5% |  |
| MSFT | 7372 Services-Prepackaged Software | 2026-09-30 | 26.0% | 26.9% | 67.7% | 47.1% | 0.42 | 50.6× | 0.03 | 2.1% | FCF-yield dates mismatched |
| MU | 3674 Semiconductors & Related Devices | 2026-09-03 | 59.0% | 76.4% | 80.7% | 74.6% | 0.69 | 937.2× | -0.25 | 5.3% |  |
| NVDA | 3674 Semiconductors & Related Devices | 2026-10-25 | 75.2% | 82.8% | 74.9% | 66.1% | 0.66 | 298.5× | 0.01 | 3.0% | FCF-yield dates mismatched |
| PG | 2840 Soap, Detergents, Cleang Preparations, Perfumes, Cosmetics | 2026-09-30 | 22.5% | 27.2% | — | 22.6% | 0.96 | 22.0× | 0.43 | 4.3% |  |
| V | 7389 Services-Business Services, NEC | 2026-09-30 | 44.8% | 56.4% | — | 61.2% | 0.94 | 37.1× | 0.25 | 3.2% |  |
| WULF | 6199 Finance Services | 2026-09-30 | -8.5% | -11.8% | 25.7% | -250.0% | — | -2.0×‡ | — | -37.2% | Int cover: OI < 0; FCF-yield dates mismatched |

### Reasons for every TTM blank

Engine `_missing_reason` text verbatim, except `no 12-month duration or FY+YTD-YTD stitch ends at`
is shortened to `nothing builds at`. "no chain tag resolved at this end" = `_build_balance` left the
balance field None (no tag in its `BALANCE_TAGS` / ST-debt chain has an instant within 135 days).

| Ticker | Metric | Reason (engine `_missing_reason` text or computed condition) |
|---|---|---|
| AAL | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| AAL | Cash conv | net income ≤ 0 (-0.481B): ratio not meaningful |
| AAL | Net debt/Eq | NEGATIVE EQUITY (-4.22B): ratio not printed |
| AAPL | Int cover | interest_expense None (unbuildable: nothing builds at 2026-09-26 under InterestExpenseNonoperating or InterestExpense) |
| BLDR | Int cover | interest_expense None (unbuildable: nothing builds at 2026-09-30 under InterestExpenseNonoperating or InterestExpense) |
| CAVA | Gross margin | gross_profit None (unbuildable: nothing builds at 2026-10-04 under GrossProfit) |
| CAVA | Int cover | interest_expense None (absent: no InterestExpenseNonoperating or InterestExpense duration filed) |
| CAVA | Net debt/Eq | long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) |
| CCL | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| CIFR | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| CIFR | Cash conv | net income ≤ 0 (-1.084B): ratio not meaningful |
| F | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| F | Cash conv | net income ≤ 0 (-7.776B): ratio not meaningful |
| F | Net debt/Eq | long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) |
| GM | Gross margin | gross_profit None (unbuildable: nothing builds at 2026-09-30 under GrossProfit) |
| GM | Int cover | interest_expense None (unbuildable: nothing builds at 2026-09-30 under InterestExpenseNonoperating or InterestExpense) |
| GM | Net debt/Eq | long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) |
| GOOGL | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| HUT | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| HUT | Cash conv | capital_expenditure None (absent: no PaymentsToAcquirePropertyPlantAndEquipment or PaymentsToAcquireProductiveAssets or PaymentsForCapitalImprovements duration filed) |
| HUT | Net debt/Eq | long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) |
| HUT | FCF yield | capital_expenditure None (absent: no PaymentsToAcquirePropertyPlantAndEquipment or PaymentsToAcquireProductiveAssets or PaymentsForCapitalImprovements duration filed) |
| IREN | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| IREN | Cash conv | net income ≤ 0 (-1.351B): ratio not meaningful |
| JNJ | ROCE FT2013 | operating_income None (unbuildable: nothing builds at 2026-09-27 under OperatingIncomeLoss) |
| JNJ | ROCE op-cap | operating_income None (unbuildable: nothing builds at 2026-09-27 under OperatingIncomeLoss) |
| JNJ | Op margin | operating_income None (unbuildable: nothing builds at 2026-09-27 under OperatingIncomeLoss) |
| JNJ | Int cover | operating_income None (unbuildable: nothing builds at 2026-09-27 under OperatingIncomeLoss) |
| JPM | ROCE FT2013 | operating_income None (absent: no OperatingIncomeLoss duration filed); current_liabilities None (no chain tag resolved at this end) |
| JPM | ROCE op-cap | operating_income None (absent: no OperatingIncomeLoss duration filed); current_liabilities None (no chain tag resolved at this end) |
| JPM | Gross margin | gross_profit None (absent: no GrossProfit duration filed); revenue None (unbuildable: nothing builds at 2026-09-30 under RevenueFromContractWithCustomerExcludingAssessedTax or Revenues or SalesRevenueNet or RevenueFromContractWithCustomerIncludingAssessedTax) |
| JPM | Op margin | operating_income None (absent: no OperatingIncomeLoss duration filed); revenue None (unbuildable: nothing builds at 2026-09-30 under RevenueFromContractWithCustomerExcludingAssessedTax or Revenues or SalesRevenueNet or RevenueFromContractWithCustomerIncludingAssessedTax) |
| JPM | Cash conv | capital_expenditure None (absent: no PaymentsToAcquirePropertyPlantAndEquipment or PaymentsToAcquireProductiveAssets or PaymentsForCapitalImprovements duration filed) |
| JPM | Int cover | operating_income None (absent: no OperatingIncomeLoss duration filed); interest_expense None (unbuildable: nothing builds at 2026-09-30 under InterestExpenseNonoperating or InterestExpense) |
| JPM | Net debt/Eq | long_term_debt None (no chain tag resolved at this end) |
| JPM | FCF yield | capital_expenditure None (absent: no PaymentsToAcquirePropertyPlantAndEquipment or PaymentsToAcquireProductiveAssets or PaymentsForCapitalImprovements duration filed) |
| LULU | Int cover | interest_expense None (absent: no InterestExpenseNonoperating or InterestExpense duration filed) |
| LULU | Net debt/Eq | long_term_debt None (no chain tag resolved at this end) |
| MA | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| META | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| META | Int cover | interest_expense None (unbuildable: nothing builds at 2026-09-30 under InterestExpenseNonoperating or InterestExpense) |
| PG | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| V | Gross margin | gross_profit None (absent: no GrossProfit duration filed) |
| WULF | Cash conv | net income ≤ 0 (-0.784B): ratio not meaningful |
| WULF | Net debt/Eq | short_term_debt None (no chain tag resolved at this end) |

## Distributions across tickers, TTM (*research preview*)

Over the tickers where the metric prints (n). Median of the printed values only.

| Metric (TTM) | n | min | median | max |
|---|---|---|---|---|
| ROCE FT2013 | 21/23 | -9.2% (CIFR) | 18.1% | 75.2% (NVDA) |
| ROCE op-cap | 21/23 | -11.8% (WULF) | 19.3% | 89.3% (MA) |
| Gross margin | 9/23 | 25.7% (WULF) | 62.3% | 80.7% (MU) |
| Op margin | 21/23 | -387.2% (CIFR) | 16.6% | 74.6% (MU) |
| Cash conv | 16/23 | 0.08 (GOOGL) | 0.95 | 6.19 (BLDR) |
| Int cover | 15/23 | -9.4× (IREN) | 10.0× | 937.2× (MU) |
| Net debt/Eq | 15/23 | -0.25 (MU) | 0.39 | 8.36 (CIFR) |
| FCF yield | 21/23 | -57.1% (CIFR) | 3.1% | 19.9% (GM) |

*Observed:* gross margin prints for only 9/23 — 12 tickers never file `GrossProfit` (absent) and
CAVA/GM file it but not at the TTM end. Interest cover's max (MU 937×) and the cash-conversion max
(BLDR 6.19) are small-denominator effects (MU interest 0.106B; BLDR net income small relative to
FCF).

## FCF yield and market-cap date (*research preview*)

| Ticker | TTM end (live) | FCF (OCF−\|capex\|), $B | market_cap snapshot | market_cap date | market_cap, $B | FCF yield | dates |
|---|---|---|---|---|---|---|---|
| AAL | 2026-09-30 | -0.09 | AAL-2026-10-13.json | 2026-10-12 (market_cap_source) | 8.4 | -1.1% | ok |
| AAPL | 2026-09-26 | 136.06 | AAPL-2026-07-27.json | 2026-07-27 (fetched_at) | 4,891.2 | 2.8% | **MISMATCHED** (TTM end newer) |
| BLDR | 2026-09-30 | 0.25 | BLDR-2026-07-28.json | 2026-07-27 (market_cap_source) | 7.8 | 3.2% | **MISMATCHED** (TTM end newer) |
| CAVA | 2026-10-04 | 0.04 | CAVA-2026-08-04.json | 2026-08-03 (market_cap_source) | 7.5 | 0.5% | **MISMATCHED** (TTM end newer) |
| CCL | 2026-08-31 | 3.18 | CCL-2026-10-13.json | 2026-10-12 (market_cap_source) | 35.6 | 8.9% | ok |
| CIFR | 2026-09-30 | -3.08 | CIFR-2026-10-13.json | 2026-10-12 (market_cap_source) | 5.4 | -57.1% | ok |
| F | 2026-09-30 | 5.14 | F-2026-10-13.json | 2026-10-12 (market_cap_source) | 47.9 | 10.7% | ok |
| GM | 2026-09-30 | 14.39 | GM-2026-10-13.json | 2026-10-12 (market_cap_source) | 72.3 | 19.9% | ok |
| GOOGL | 2026-09-30 | 19.75 | GOOGL-2026-10-13.json | 2026-10-12 (market_cap_source) | 4,313.8 | 0.5% | ok |
| HUT | 2026-09-30 | — | HUT-2026-08-12.json | 2026-08-11 (market_cap_source) | 10.9 | — | **MISMATCHED** (TTM end newer) |
| IREN | 2026-09-30 | -2.46 | IREN-2026-08-12.json | 2026-08-11 (market_cap_source) | 14.2 | -17.3% | **MISMATCHED** (TTM end newer) |
| JNJ | 2026-09-27 | 20.59 | JNJ-2026-10-13.json | 2026-10-12 (market_cap_source) | 635.6 | 3.2% | ok |
| JPM | 2026-09-30 | — | JPM-2026-10-13.json | 2026-10-12 (market_cap_source) | 888.6 | — | ok |
| KO | 2026-10-02 | 14.28 | KO-2026-12-13.json | 2026-12-11 (market_cap_source) | 405.2 | 3.5% | ok |
| LULU | 2026-11-01 | 1.31 | LULU-2026-10-13.json | 2026-10-12 (market_cap_source) | 10.0 | 13.1% | **MISMATCHED** (TTM end newer) |
| MA | 2026-09-30 | 16.08 | MA-2026-10-13.json | 2026-10-12 (market_cap_source) | 524.9 | 3.1% | ok |
| META | 2026-09-30 | 28.65 | META-2026-10-13.json | 2026-10-12 (market_cap_source) | 1,889.3 | 1.5% | ok |
| MSFT | 2026-09-30 | 59.96 | MSFT-2026-07-29.json | 2026-07-29 (market_cap_source) | 2,901.2 | 2.1% | **MISMATCHED** (TTM end newer) |
| MU | 2026-09-03 | 58.96 | MU-2026-10-13.json | 2026-10-12 (market_cap_source) | 1,119.0 | 5.3% | ok |
| NVDA | 2026-10-25 | 148.72 | NVDA-2026-07-27.json | 2026-07-27 (fetched_at) | 5,009.9 | 3.0% | **MISMATCHED** (TTM end newer) |
| PG | 2026-09-30 | 15.34 | PG-2026-10-13.json | 2026-10-12 (market_cap_source) | 356.1 | 4.3% | ok |
| V | 2026-09-30 | 22.06 | V-2026-10-13.json | 2026-10-12 (market_cap_source) | 694.6 | 3.2% | ok |
| WULF | 2026-09-30 | -3.11 | WULF-2026-08-12.json | 2026-08-11 (market_cap_source) | 8.4 | -37.2% | **MISMATCHED** (TTM end newer) |

**Mismatched dates (TTM end newer than the market_cap date): 9/23** — AAPL, BLDR, CAVA, HUT,
IREN, LULU, MSFT, NVDA, WULF. Their FCF comes from a period the price did not yet reflect
(*inferred*). The 14 "ok" rows only pass the stated rule: for most of them the 10-Q that delivered
the 2026-09-30 window was filed after the 2026-10-12 close (e.g. F's Q3 10-Q, filed 2026-10-29,
§ F), so the price still predates the filing (*inferred*; filing dates of the TTM leg were not
recorded for every ticker).

## Interest cover: absent-interest tickers and their debt fields

7 tickers have no TTM `interest_expense`. Debt fields at the same end separate "no debt" from
"untagged" (*research preview* readings; nothing scored):

| Ticker | interest_expense TTM | `_missing` reason | long_term_debt $B (tag) | short_term_debt $B (tag) | latest FY interest (annual path) | reading |
|---|---|---|---|---|---|---|
| AAPL | None | unbuildable: nothing builds at 2026-09-26 under InterestExpenseNonoperating or InterestExpense | 68.208 (LongTermDebtNoncurrent@2026-09-26) | 11.903 (CommercialPaper+LongTermDebtCurrent) | 3.933B @ FY 2023-09-30 | **untagged**: debt filed (LTD+STD); last FY interest FY2023 (*observed*), tag stopped |
| BLDR | None | unbuildable: nothing builds at 2026-09-30 under InterestExpenseNonoperating or InterestExpense | 4.615 (LongTermDebtAndCapitalLeaseObligations@2026-09-30) | 0.004 (LongTermDebtAndCapitalLeaseObligationsCurrent) | 0.193B @ FY 2017-12-31 | **untagged**: debt filed; last FY interest FY2017 (*observed*) |
| CAVA | None | absent: no InterestExpenseNonoperating or InterestExpense duration filed | None | None | none in 10 FYs | **no debt** (*inferred*): no debt tag and no interest tag ever filed |
| GM | None | unbuildable: nothing builds at 2026-09-30 under InterestExpenseNonoperating or InterestExpense | None | None | 4.121B @ FY 2020-12-31 | **untagged**: no chain debt tag resolves and interest stops after FY2020, yet total_liabilities 224.7B (*inferred*: debt filed under tags outside the chain) |
| JPM | None | unbuildable: nothing builds at 2026-09-30 under InterestExpenseNonoperating or InterestExpense | None | 71.339 (ShortTermBorrowings) | 81.321B @ FY 2023-12-31 | **bank format**: interest filed through FY2023, unbuildable after (*inferred*: tag moved); LTD not in chain |
| LULU | None | absent: no InterestExpenseNonoperating or InterestExpense duration filed | None | 0.000 (ShortTermBorrowings) | none in 10 FYs | **no debt** (*inferred*): ShortTermBorrowings = 0, no LTD tag, interest never filed |
| META | None | unbuildable: nothing builds at 2026-09-30 under InterestExpenseNonoperating or InterestExpense | 80.922 (LongTermDebtNoncurrent@2026-09-30) | 2.747 (LongTermDebtCurrent) | 1.165B @ FY 2025-12-31 | **untagged quarterly**: LTD 80.9B; interest filed in 10-K only (FY2025 present), so no TTM stitch |

Debt-side gaps that do not touch interest cover (they blank net debt / equity): **F**
(LTD/STD None at 2026-09-30: F's only resolving LTD tag is `FinanceLeaseLiabilityNoncurrent`,
filed at fiscal-year ends — the snapshot shows 0.754B @2025-12-31, out of the 135-day window here
— against total_liabilities 255.5B), **HUT** (LTD/STD None, TL 8.4B), **CAVA**, **GM**, **WULF**
(STD None; see § Side observations for WULF's LTD = 0).

## N-of-10 annual consistency view (*research preview*)

Fiscal-year ends: up to 10 newest. Counts = years the metric prints / years available.

| Ticker | FYs (of 10) | FY range | ROCE FT2013 | ROCE op-cap | Gross margin | Op margin | Cash conv | Int cover | Net debt/Eq |
|---|---|---|---|---|---|---|---|---|---|
| AAL | 10 | 2016-12-31 … 2025-12-31 | 10/10 | 10/10 | 0/10 | 10/10 | 8/10 | 10/10 | 0/10 |
| AAPL | 10 | 2017-09-30 … 2026-09-26 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 7/10 | 10/10 |
| BLDR | 10 | 2016-12-31 … 2025-12-31 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 2/10 | 9/10 |
| CAVA | 5 | 2021-12-26 … 2025-12-28 | 3/5 | 3/5 | 3/5 | 5/5 | 3/5 | 0/5 | 0/5 |
| CCL | 10 | 2016-11-30 … 2025-11-30 | 10/10 | 10/10 | 0/10 | 10/10 | 6/10 | 10/10 | 10/10 |
| CIFR | 5 | 2020-12-31 … 2025-12-31 | 5/5 | 5/5 | 0/5 | 4/5 | 0/5 | 4/5 | 3/5 |
| F | 10 | 2016-12-31 … 2025-12-31 | 9/10 | 9/10 | 0/10 | 9/10 | 7/10 | 9/10 | 0/10 |
| GM | 10 | 2016-12-31 … 2025-12-31 | 10/10 | 10/10 | 0/10 | 10/10 | 9/10 | 5/10 | 0/10 |
| GOOGL | 10 | 2016-12-31 … 2025-12-31 | 10/10 | 10/10 | 0/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| HUT | 5 | 2022-06-30 … 2025-12-31 | 5/5 | 5/5 | 0/5 | 5/5 | 0/5 | 5/5 | 4/5 |
| IREN | 4 | 2023-06-30 … 2026-06-30 | 3/4 | 3/4 | 0/4 | 4/4 | 1/4 | 4/4 | 2/4 |
| JNJ | 10 | 2017-01-01 … 2025-12-28 | 0/10 | 0/10 | 10/10 | 0/10 | 10/10 | 0/10 | 10/10 |
| JPM | 10 | 2016-12-31 … 2025-12-31 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 | 0/10 |
| KO | 10 | 2016-12-31 … 2025-12-31 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| LULU | 10 | 2017-01-29 … 2026-02-01 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 0/10 | 0/10 |
| MA | 10 | 2016-12-31 … 2025-12-31 | 10/10 | 10/10 | 0/10 | 10/10 | 10/10 | 10/10 | 9/10 |
| META | 10 | 2016-12-31 … 2025-12-31 | 10/10 | 10/10 | 0/10 | 10/10 | 10/10 | 9/10 | 1/10 |
| MSFT | 10 | 2017-06-30 … 2026-06-30 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| MU | 10 | 2017-08-31 … 2026-09-03 | 10/10 | 10/10 | 10/10 | 10/10 | 9/10 | 10/10 | 10/10 |
| NVDA | 10 | 2017-01-29 … 2026-01-25 | 10/10 | 10/10 | 10/10 | 10/10 | 5/10 | 10/10 | 8/10 |
| PG | 10 | 2017-06-30 … 2026-06-30 | 10/10 | 10/10 | 0/10 | 10/10 | 10/10 | 10/10 | 10/10 |
| V | 10 | 2017-09-30 … 2026-09-30 | 10/10 | 10/10 | 0/10 | 10/10 | 10/10 | 5/10 | 10/10 |
| WULF | 10 | 2016-12-31 … 2025-12-31 | 9/10 | 9/10 | 8/10 | 8/10 | 1/10 | 9/10 | 10/10 |

### Min / median / max across those fiscal years

| Ticker | ROCE FT2013 min / med / max | ROCE op-cap min / med / max | Gross margin min / med / max | Op margin min / med / max | Cash conv min / med / max | Int cover min / med / max | Net debt/Eq min / med / max |
|---|---|---|---|---|---|---|---|
| AAL | -22.9% / 6.6% / 13.5% | -23.1% / 6.7% / 13.7% | — | -60.1% / 5.3% / 12.6% | -6.13 / -0.21 / 1.54 | -8.5× / 1.4× / 5.1× | — |
| AAPL | 22.3% / 51.7% / 68.7% | 24.1% / 60.8% / 84.4% | 37.8% / 42.5% / 48.8% | 24.1% / 29.8% / 33.0% | 0.88 / 1.07 / 1.28 | 17.9× / 26.4× / 41.2× | 0.39 / 0.99 / 1.90 |
| BLDR | 8.1% / 17.2% / 43.1% | 8.3% / 17.6% / 43.5% | 24.6% / 28.3% / 35.2% | 3.7% / 5.9% / 16.6% | 0.47 / 1.19 / 2.99 | 1.1× / 1.3× / 1.5× | 0.59 / 0.98 / 4.59 |
| CAVA | 0.5% / 4.2% / 4.6% | 0.9% / 6.0% / 6.4% | 16.4% / 17.4% / 24.7% | -10.6% / 0.6% / 4.7% | -3.14 / 0.41 / 0.41 | — | — |
| CCL | -19.7% / 9.0% / 11.6% | -25.0% / 9.1% / 12.2% | — | -371.5% / 15.0% / 18.7% | 0.02 / 0.71 / 0.94 | -9.9× / 2.7× / 17.1× | 0.36 / 1.42 / 4.32 |
| CIFR | -11.8% / -9.9% / -3.8% | -78.7% / -10.2% / -4.4% | — | -1232.2% / -108.6% / -15.9% | — | -273.1× / -18.6× / -10.1× | -0.13 / 0.04 / 2.68 |
| F | -5.3% / 2.7% / 3.9% | -6.1% / 3.1% / 4.7% | — | -4.9% / 2.8% / 4.0% | 0.53 / 1.54 / 119.13 | -7.3× / 1.0× / 4.7× | — |
| GM | 1.6% / 5.5% / 7.1% | 1.8% / 6.2% / 7.9% | — | 1.7% / 5.9% / 8.2% | 0.70 / 1.01 / 6.32 | 1.1× / 1.6× / 3.4× | — |
| GOOGL | 13.9% / 20.5% / 31.1% | 15.2% / 22.4% / 33.3% | — | 20.1% / 26.4% / 32.1% | 0.55 / 0.92 / 1.89 | 175.3× / 240.8× / 419.4× | -0.07 / -0.04 / 0.04 |
| HUT | -38.2% / -13.7% / 33.8% | -40.6% / -15.6% / 36.1% | — | -136.9% / -26.9% / 283.6% | — | -10.7× / -2.5× / 15.5× | 0.22 / 0.77 / 5.14 |
| IREN | -7.7% / -2.5% / 0.6% | -13.6% / -3.9% / 0.8% | — | -208.2% / -81.3% / 3.5% | -3.77 / -3.77 / -3.77 | -277.9× / -13.7× / 1.6× | 0.22 / 0.31 / 0.41 |
| JNJ | — | — | 65.6% / 68.3% / 70.3% | — | 0.52 / 1.08 / 13.67 | — | 0.11 / 0.23 / 0.35 |
| JPM | — | — | — | — | — | — | — |
| KO | 12.7% / 14.8% / 17.6% | 14.1% / 17.1% / 21.1% | 58.1% / 60.7% / 62.1% | 20.7% / 26.0% / 28.7% | 0.40 / 0.97 / 4.24 | 6.0× / 8.7× / 12.4× | 1.09 / 1.57 / 2.44 |
| LULU | 24.8% / 33.5% / 44.6% | 38.1% / 60.2% / 100.4% | 51.2% / 55.9% / 59.2% | 16.4% / 20.6% / 23.7% | 0.38 / 0.92 / 1.28 | — | — |
| MA | 37.4% / 53.4% / 60.2% | 59.4% / 85.3% / 122.1% | — | 33.4% / 53.2% / 57.6% | 0.96 / 1.08 / 1.37 | 21.3× / 26.1× / 60.6× | -0.09 / 0.89 / 1.51 |
| META | 18.2% / 24.3% / 32.3% | 20.1% / 28.3% / 36.5% | — | 24.8% / 40.5% / 49.7% | 0.69 / 0.93 / 1.15 | 71.5× / 1199.3× / 3367.2× | 0.11 / 0.11 / 0.11 |
| MSFT | 14.9% / 26.6% / 30.9% | 15.5% / 28.0% / 32.6% | 64.5% / 68.2% / 69.8% | 30.1% / 41.7% / 46.8% | 0.50 / 0.91 / 1.95 | 12.8× / 33.5× / 53.9× | 0.04 / 0.26 / 1.00 |
| MU | -9.7% / 15.1% / 59.0% | -11.3% / 17.5% / 76.4% | -9.1% / 40.7% / 80.7% | -37.0% / 27.5% / 74.6% | 0.03 / 0.42 / 0.69 | -14.8× / 27.4× / 937.2× | -0.25 / -0.03 / 0.32 |
| NVDA | 12.2% / 28.5% / 87.1% | 13.5% / 43.4% / 95.9% | 56.9% / 62.2% / 75.0% | 15.7% / 32.8% / 62.4% | 0.81 / 0.83 / 0.91 | 16.1× / 53.7× / 503.4× | -0.73 / 0.09 / 0.36 |
| PG | 6.4% / 20.9% / 22.9% | 6.8% / 23.3% / 25.7% | — | 8.1% / 22.1% / 24.3% | 0.61 / 1.02 / 3.05 | 10.8× / 25.2× / 40.6× | 0.40 / 0.47 / 0.56 |
| V | 20.9% / 27.2% / 44.8% | 25.2% / 34.8% / 56.4% | — | 60.0% / 64.4% / 66.2% | 0.89 / 1.11 / 1.29 | 32.6× / 36.8× / 40.7× | 0.11 / 0.22 / 0.26 |
| WULF | -22.8% / -6.4% / 1.4% | -23.0% / -12.0% / 1.6% | 26.3% / 33.8% / 53.5% | -291.0% / -27.9% / 1.2% | 4.89 / 4.89 / 4.89 | -20.6× / -2.3× / 2.5× | -1.20 / 0.16 / 1.05 |

### ROCE FT2013 series

| Ticker | ROCE FT2013 by FY end, newest → oldest (%; — = blank) | FYs ≥ 15% (**INVENTED** bar) |
|---|---|---|
| AAL | 25-12:4 24-12:7 23-12:7 22-12:4 21-12:-2 20-12:-23 19-12:7 18-12:6 17-12:11 16-12:14 | 0/10 |
| AAPL | 26-09:67 25-09:69 24-09:65 23-09:55 22-09:60 21-09:48 20-09:30 19-09:27 18-09:28 17-09:22 | 10/10 |
| BLDR | 25-12:8 24-12:18 23-12:25 22-12:43 21-12:28 20-12:18 19-12:16 18-12:17 17-12:13 16-12:11 | 7/10 |
| CAVA | 25-12:5 24-12:4 23-12:1 22-12:— 21-12:— | 0/3 |
| CCL | 25-11:12 24-11:10 23-11:5 22-11:-11 21-11:-17 20-11:-20 19-11:9 18-11:10 17-11:9 16-11:10 | 0/10 |
| CIFR | 25-12:-12 24-12:-6 23-12:-4 22-12:-10 20-12:-10 | 0/5 |
| F | 25-12:-5 24-12:3 23-12:3 22-12:4 21-12:3 20-12:-3 19-12:0 18-12:2 17-12:3 16-12:— | 0/9 |
| GM | 25-12:2 24-12:7 23-12:5 22-12:6 21-12:6 20-12:4 19-12:4 18-12:3 17-12:6 16-12:6 | 0/10 |
| GOOGL | 25-12:26 24-12:31 23-12:26 22-12:25 21-12:27 20-12:16 19-12:15 18-12:14 17-12:15 16-12:16 | 8/10 |
| HUT | 25-12:-15 24-12:34 23-12:1 23-06:-38 22-06:-14 | 1/5 |
| IREN | 26-06:-8 25-06:1 24-06:-2 23-06:— | 0/3 |
| JNJ | 25-12:— 24-12:— 23-12:— 23-01:— 22-01:— 21-01:— 19-12:— 18-12:— 17-12:— 17-01:— | 0/0 |
| JPM | 25-12:— 24-12:— 23-12:— 22-12:— 21-12:— 20-12:— 19-12:— 18-12:— 17-12:— 16-12:— | 0/0 |
| KO | 25-12:17 24-12:14 23-12:16 22-12:15 21-12:14 20-12:13 19-12:18 18-12:17 17-12:13 16-12:14 | 5/10 |
| LULU | 26-02:34 25-02:43 24-01:39 23-01:32 22-01:38 21-01:25 20-02:33 19-02:45 18-01:27 17-01:30 | 10/10 |
| MA | 25-12:60 24-12:54 23-12:54 22-12:50 21-12:41 20-12:37 19-12:56 18-12:55 17-12:53 16-12:50 | 10/10 |
| META | 25-12:26 24-12:29 23-12:24 22-12:18 21-12:32 20-12:23 19-12:20 18-12:28 17-12:25 16-12:20 | 10/10 |
| MSFT | 26-06:26 25-06:27 24-06:28 23-06:29 22-06:31 21-06:29 20-06:23 19-06:20 18-06:17 17-06:15 | 9/10 |
| MU | 26-09:59 25-08:14 24-08:2 23-08:-10 22-09:17 21-09:12 20-09:6 19-08:18 18-08:41 17-08:20 | 5/10 |
| NVDA | 26-01:75 25-01:87 24-01:60 23-01:12 22-01:25 21-01:18 20-01:18 19-01:32 18-01:32 17-01:24 | 9/10 |
| PG | 26-06:22 25-06:23 24-06:21 23-06:21 22-06:21 21-06:21 20-06:18 19-06:6 18-06:15 17-06:15 | 8/10 |
| V | 26-09:45 25-09:37 24-09:35 23-09:31 22-09:29 21-09:24 20-09:21 19-09:25 18-09:22 17-09:21 | 10/10 |
| WULF | 25-12:-4 24-12:-10 23-12:-13 22-12:-23 21-12:— 20-12:-15 19-12:-6 18-12:1 17-12:-3 16-12:0 | 0/9 |

*Observed:* duplicate-looking years are real fiscal-year ends — JNJ's 52/53-week year
(2023-01-01 = FY2022, 2017-01-01 = FY2016); HUT's change from June to December year-end
(2023-06-30 and 2023-12-31). CIFR has no FY2021 annual net-income duration, so its 5 years skip
2021. AAL's ROCE prints in all 10 years with **negative equity inside capital employed** in every
year (equity −0.12B … −7.34B).

### Reasons for every annual blank

Same texts; annual `no fiscal-year duration ends at <date>` is shortened to `no FY duration` and
grouped, with the fiscal-year ends (YYYY-MM) in brackets.

| Ticker | Metric | FYs blank | Reason(s) |
|---|---|---|---|
| AAL | Gross margin | 10 | gross_profit None (absent: no GrossProfit duration filed) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| AAL | Cash conv | 2 | net income ≤ 0: ratio not meaningful [2021-12, 2020-12] |
| AAL | Net debt/Eq | 10 | NEGATIVE EQUITY: ratio not printed [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| AAPL | Int cover | 3 | interest_expense None (unbuildable: no FY duration under InterestExpenseNonoperating or InterestExpense) [2026-09, 2025-09, 2024-09] |
| BLDR | Int cover | 8 | interest_expense None (unbuildable: no FY duration under InterestExpenseNonoperating or InterestExpense) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12] |
| BLDR | Net debt/Eq | 1 | long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) [2016-12] |
| CAVA | ROCE FT2013 | 2 | capital employed ≤ 0: ratio not printed [2022-12]; total_liabilities None (no chain tag resolved at this end); current_liabilities None (no chain tag resolved at this end) [2021-12] |
| CAVA | ROCE op-cap | 2 | operating capital ≤ 0: ratio not printed [2022-12]; total_liabilities None (no chain tag resolved at this end); current_liabilities None (no chain tag resolved at this end) [2021-12] |
| CAVA | Gross margin | 2 | gross_profit None (unbuildable: no FY duration under GrossProfit) [2025-12, 2024-12] |
| CAVA | Cash conv | 2 | net income ≤ 0: ratio not meaningful [2022-12, 2021-12] |
| CAVA | Int cover | 5 | interest_expense None (absent: no InterestExpenseNonoperating or InterestExpense duration filed) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12] |
| CAVA | Net debt/Eq | 5 | long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12] |
| CCL | Gross margin | 10 | gross_profit None (absent: no GrossProfit duration filed) [2025-11, 2024-11, 2023-11, 2022-11, 2021-11, 2020-11, 2019-11, 2018-11, 2017-11, 2016-11] |
| CCL | Cash conv | 4 | net income ≤ 0: ratio not meaningful [2023-11, 2022-11, 2021-11, 2020-11] |
| CIFR | Gross margin | 5 | gross_profit None (absent: no GrossProfit duration filed) [2025-12, 2024-12, 2023-12, 2022-12]; gross_profit None (absent: no GrossProfit duration filed); revenue None (unbuildable: no FY duration under RevenueFromContractWithCustomerExcludingAssessedTax or Revenues or SalesRevenueNet or RevenueFromContractWithCustomerIncludingAssessedTax) [2020-12] |
| CIFR | Op margin | 1 | revenue None (unbuildable: no FY duration under RevenueFromContractWithCustomerExcludingAssessedTax or Revenues or SalesRevenueNet or RevenueFromContractWithCustomerIncludingAssessedTax) [2020-12] |
| CIFR | Cash conv | 5 | net income ≤ 0: ratio not meaningful [2025-12, 2024-12, 2023-12, 2022-12]; operating_cash_flow None (unbuildable: no FY duration under NetCashProvidedByUsedInOperatingActivities or NetCashProvidedByUsedInOperatingActivitiesContinuingOperations); capital_expenditure None (unbuildable: no FY duration under PaymentsToAcquirePropertyPlantAndEquipment or PaymentsToAcquireProductiveAssets or PaymentsForCapitalImprovements) [2020-12] |
| CIFR | Int cover | 1 | interest_expense None (unbuildable: no FY duration under InterestExpenseNonoperating or InterestExpense) [2020-12] |
| CIFR | Net debt/Eq | 2 | short_term_debt None (no chain tag resolved at this end) [2022-12]; long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) [2020-12] |
| F | ROCE FT2013 | 1 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss) [2016-12] |
| F | ROCE op-cap | 1 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss) [2016-12] |
| F | Gross margin | 10 | gross_profit None (absent: no GrossProfit duration filed) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| F | Op margin | 1 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss) [2016-12] |
| F | Cash conv | 3 | net income ≤ 0: ratio not meaningful [2025-12, 2022-12, 2020-12] |
| F | Int cover | 1 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss) [2016-12] |
| F | Net debt/Eq | 10 | short_term_debt None (no chain tag resolved at this end) [2025-12, 2024-12, 2020-12, 2019-12, 2018-12]; long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) [2023-12, 2022-12, 2021-12, 2017-12, 2016-12] |
| GM | Gross margin | 10 | gross_profit None (unbuildable: no FY duration under GrossProfit) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| GM | Cash conv | 1 | net income ≤ 0: ratio not meaningful [2017-12] |
| GM | Int cover | 5 | interest_expense None (unbuildable: no FY duration under InterestExpenseNonoperating or InterestExpense) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12] |
| GM | Net debt/Eq | 10 | long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| GOOGL | Gross margin | 10 | gross_profit None (absent: no GrossProfit duration filed) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| HUT | Gross margin | 5 | gross_profit None (absent: no GrossProfit duration filed) [2025-12, 2024-12, 2023-12, 2023-06, 2022-06] |
| HUT | Cash conv | 5 | capital_expenditure None (absent: no PaymentsToAcquirePropertyPlantAndEquipment or PaymentsToAcquireProductiveAssets or PaymentsForCapitalImprovements duration filed) [2025-12, 2024-12, 2023-12, 2023-06, 2022-06] |
| HUT | Net debt/Eq | 1 | short_term_debt None (no chain tag resolved at this end) [2025-12] |
| IREN | ROCE FT2013 | 1 | total_liabilities None (no chain tag resolved at this end); current_liabilities None (no chain tag resolved at this end) [2023-06] |
| IREN | ROCE op-cap | 1 | total_liabilities None (no chain tag resolved at this end); current_liabilities None (no chain tag resolved at this end) [2023-06] |
| IREN | Gross margin | 4 | gross_profit None (absent: no GrossProfit duration filed) [2026-06, 2025-06, 2024-06, 2023-06] |
| IREN | Cash conv | 3 | net income ≤ 0: ratio not meaningful [2026-06, 2024-06, 2023-06] |
| IREN | Net debt/Eq | 2 | long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) [2024-06, 2023-06] |
| JNJ | ROCE FT2013 | 10 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss) [2025-12, 2024-12, 2023-12, 2023-01, 2022-01, 2021-01, 2019-12, 2018-12, 2017-12, 2017-01] |
| JNJ | ROCE op-cap | 10 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss) [2025-12, 2024-12, 2023-12, 2023-01, 2022-01, 2021-01, 2019-12, 2018-12, 2017-12, 2017-01] |
| JNJ | Op margin | 10 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss) [2025-12, 2024-12, 2023-12, 2023-01, 2022-01, 2021-01, 2019-12, 2018-12, 2017-12, 2017-01] |
| JNJ | Int cover | 10 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss) [2025-12, 2024-12, 2023-12, 2023-01, 2022-01, 2021-01, 2019-12, 2018-12, 2017-12, 2017-01] |
| JPM | ROCE FT2013 | 10 | operating_income None (absent: no OperatingIncomeLoss duration filed); current_liabilities None (no chain tag resolved at this end) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| JPM | ROCE op-cap | 10 | operating_income None (absent: no OperatingIncomeLoss duration filed); current_liabilities None (no chain tag resolved at this end) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| JPM | Gross margin | 10 | gross_profit None (absent: no GrossProfit duration filed) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| JPM | Op margin | 10 | operating_income None (absent: no OperatingIncomeLoss duration filed) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| JPM | Cash conv | 10 | capital_expenditure None (absent: no PaymentsToAcquirePropertyPlantAndEquipment or PaymentsToAcquireProductiveAssets or PaymentsForCapitalImprovements duration filed) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| JPM | Int cover | 10 | operating_income None (absent: no OperatingIncomeLoss duration filed); interest_expense None (unbuildable: no FY duration under InterestExpenseNonoperating or InterestExpense) [2025-12, 2024-12]; operating_income None (absent: no OperatingIncomeLoss duration filed) [2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| JPM | Net debt/Eq | 10 | long_term_debt None (no chain tag resolved at this end) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| LULU | Int cover | 10 | interest_expense None (absent: no InterestExpenseNonoperating or InterestExpense duration filed) [2026-02, 2025-02, 2024-01, 2023-01, 2022-01, 2021-01, 2020-02, 2019-02, 2018-01, 2017-01] |
| LULU | Net debt/Eq | 10 | long_term_debt None (no chain tag resolved at this end) [2026-02, 2025-02, 2024-01, 2023-01, 2022-01, 2021-01, 2020-02]; long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) [2019-02, 2018-01, 2017-01] |
| MA | Gross margin | 10 | gross_profit None (absent: no GrossProfit duration filed) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| MA | Net debt/Eq | 1 | short_term_debt None (no chain tag resolved at this end) [2016-12] |
| META | Gross margin | 10 | gross_profit None (absent: no GrossProfit duration filed) [2025-12, 2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2019-12, 2018-12, 2017-12, 2016-12] |
| META | Int cover | 1 | interest_expense None (unbuildable: no FY duration under InterestExpenseNonoperating or InterestExpense) [2020-12] |
| META | Net debt/Eq | 9 | short_term_debt None (no chain tag resolved at this end) [2024-12, 2023-12, 2022-12, 2021-12, 2020-12, 2018-12]; long_term_debt None (no chain tag resolved at this end); short_term_debt None (no chain tag resolved at this end) [2019-12, 2017-12, 2016-12] |
| MU | Cash conv | 1 | net income ≤ 0: ratio not meaningful [2023-08] |
| NVDA | Cash conv | 5 | capital_expenditure None (unbuildable: no FY duration under PaymentsToAcquirePropertyPlantAndEquipment or PaymentsToAcquireProductiveAssets or PaymentsForCapitalImprovements) [2021-01, 2020-01, 2019-01, 2018-01, 2017-01] |
| NVDA | Net debt/Eq | 2 | short_term_debt None (no chain tag resolved at this end) [2018-01, 2017-01] |
| PG | Gross margin | 10 | gross_profit None (absent: no GrossProfit duration filed) [2026-06, 2025-06, 2024-06, 2023-06, 2022-06, 2021-06, 2020-06, 2019-06, 2018-06, 2017-06] |
| V | Gross margin | 10 | gross_profit None (absent: no GrossProfit duration filed) [2026-09, 2025-09, 2024-09, 2023-09, 2022-09, 2021-09, 2020-09, 2019-09, 2018-09, 2017-09] |
| V | Int cover | 5 | interest_expense None (unbuildable: no FY duration under InterestExpenseNonoperating or InterestExpense) [2021-09, 2020-09, 2019-09, 2018-09, 2017-09] |
| WULF | ROCE FT2013 | 1 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss) [2021-12] |
| WULF | ROCE op-cap | 1 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss) [2021-12] |
| WULF | Gross margin | 2 | gross_profit None (unbuildable: no FY duration under GrossProfit); revenue None (unbuildable: no FY duration under RevenueFromContractWithCustomerExcludingAssessedTax or Revenues or SalesRevenueNet or RevenueFromContractWithCustomerIncludingAssessedTax) [2021-12]; revenue None (unbuildable: no FY duration under RevenueFromContractWithCustomerExcludingAssessedTax or Revenues or SalesRevenueNet or RevenueFromContractWithCustomerIncludingAssessedTax) [2016-12] |
| WULF | Op margin | 2 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss); revenue None (unbuildable: no FY duration under RevenueFromContractWithCustomerExcludingAssessedTax or Revenues or SalesRevenueNet or RevenueFromContractWithCustomerIncludingAssessedTax) [2021-12]; revenue None (unbuildable: no FY duration under RevenueFromContractWithCustomerExcludingAssessedTax or Revenues or SalesRevenueNet or RevenueFromContractWithCustomerIncludingAssessedTax) [2016-12] |
| WULF | Cash conv | 9 | net income ≤ 0: ratio not meaningful [2025-12, 2024-12, 2023-12, 2022-12, 2020-12, 2019-12, 2017-12, 2016-12]; operating_cash_flow None (unbuildable: no FY duration under NetCashProvidedByUsedInOperatingActivities or NetCashProvidedByUsedInOperatingActivitiesContinuingOperations); capital_expenditure None (unbuildable: no FY duration under PaymentsToAcquirePropertyPlantAndEquipment or PaymentsToAcquireProductiveAssets or PaymentsForCapitalImprovements) [2021-12] |
| WULF | Int cover | 1 | operating_income None (unbuildable: no FY duration under OperatingIncomeLoss); interest_expense None (unbuildable: no FY duration under InterestExpenseNonoperating or InterestExpense) [2021-12] |

## F: the interest scope break

**What the builder gets per year** (`interest_expense` chain `InterestExpenseNonoperating` →
`InterestExpense`, `fetch.py:113`; annual = exact FY duration). Interest cover is *research
preview*:

| FY end | operating_income $B | interest_expense $B (builder, chain IENonop→IE) | tag won | Int cover | InterestExpense filed for same FY? | cover if IE used |
|---|---|---|---|---|---|---|
| 2025-12-31 | -9.169 | 1.254 | InterestExpenseNonoperating | -7.31× | no |  |
| 2024-12-31 | 5.219 | 1.115 | InterestExpenseNonoperating | 4.68× | no |  |
| 2023-12-31 | 5.458 | 1.302 | InterestExpenseNonoperating | 4.19× | yes | 0.72× (IE 7.613) |
| 2022-12-31 | 6.276 | 4.593 | InterestExpense | 1.37× | yes |  |
| 2021-12-31 | 4.523 | 4.593 | InterestExpense | 0.98× | yes |  |
| 2020-12-31 | -4.408 | 5.051 | InterestExpense | -0.87× | n/a (pre-2021 not dumped) |  |
| 2019-12-31 | 0.574 | 5.409 | InterestExpense | 0.11× | n/a (pre-2021 not dumped) |  |
| 2018-12-31 | 3.203 | 5.157 | InterestExpense | 0.62× | n/a (pre-2021 not dumped) |  |
| 2017-12-31 | 4.881 | 4.364 | InterestExpense | 1.12× | n/a (pre-2021 not dumped) |  |
| 2016-12-31 | — | 0.894 | InterestExpense | — | n/a (pre-2021 not dumped) |  |
| TTM 2026-09-30 | -7.136 | 1.440 | derived:InterestExpenseNonoperating | -4.96× | no | |

**What F filed** (companyfacts rows since 2021, deduplicated on span + value):

| Tag | Duration | Days | Value $B | Form | Filed |
|---|---|---|---|---|---|
| InterestExpenseNonoperating | 2023-01-01..2023-12-31 | 364 | 1.302 | 10-K | 2026-02-11 |
| InterestExpenseNonoperating | 2024-01-01..2024-12-31 | 365 | 1.115 | 10-K | 2026-02-11 |
| InterestExpenseNonoperating | 2025-01-01..2025-03-31 | 89 | 0.288 | 10-Q | 2026-04-30 |
| InterestExpenseNonoperating | 2025-01-01..2025-06-30 | 180 | 0.585 | 10-Q | 2026-07-29 |
| InterestExpenseNonoperating | 2025-04-01..2025-06-30 | 90 | 0.297 | 10-Q | 2026-07-29 |
| InterestExpenseNonoperating | 2025-01-01..2025-09-30 | 272 | 0.906 | 10-Q | 2026-10-29 |
| InterestExpenseNonoperating | 2025-07-01..2025-09-30 | 91 | 0.321 | 10-Q | 2026-10-29 |
| InterestExpenseNonoperating | 2025-01-01..2025-12-31 | 364 | 1.254 | 10-K | 2026-02-11 |
| InterestExpenseNonoperating | 2026-01-01..2026-03-31 | 89 | 0.350 | 10-Q | 2026-04-30 |
| InterestExpenseNonoperating | 2026-01-01..2026-06-30 | 180 | 0.707 | 10-Q | 2026-07-29 |
| InterestExpenseNonoperating | 2026-04-01..2026-06-30 | 90 | 0.357 | 10-Q | 2026-07-29 |
| InterestExpenseNonoperating | 2026-01-01..2026-09-30 | 272 | 1.092 | 10-Q | 2026-10-29 |
| InterestExpenseNonoperating | 2026-07-01..2026-09-30 | 91 | 0.385 | 10-Q | 2026-10-29 |
| InterestExpense | 2021-01-01..2021-12-31 | 364 | 4.593 | 10-K | 2022-02-04 |
| InterestExpense | 2022-01-01..2022-12-31 | 364 | 4.593 | 10-K | 2023-02-03 |
| InterestExpense | 2023-01-01..2023-12-31 | 364 | 7.613 | 10-K | 2024-02-07 |

Observed:

- `InterestExpense` is filed **only in 10-Ks** since 2021, last for FY2023 (filed 2024-02-07).
- `InterestExpenseNonoperating` first appears in the **FY2025 10-K (filed 2026-02-11)** with
  FY2023/FY2024 comparatives, and quarterly in the 2026 10-Qs (2025 quarters as comparatives).
- FY2023 is the only overlap: 7.613B (IE) vs 1.302B (IENonop). The #145 chain puts IENonop first,
  so the builder takes 1.302B there (#140's first-tag-wins took IE).
- FY2021 and FY2022 IE are both exactly 4.593B (every filing). Not checked against filing text.

Why it matters for interest cover:

- **The 10-year series mixes two scopes.** FY2017-FY2022 run −0.87× to 1.37×, and FY2023-FY2024 run
  4.19×-4.68×, at similar operating income (5.2-6.3B in FY2022-FY2024). Any N-of-10 count crosses
  the break at FY2023.
- *Inferred* (from #140, unverified; no filing text read): IE is consolidated interest including
  Ford Credit, and IENonop is "Company excluding Ford Credit". Operating income stays
  consolidated, so after FY2023 the numerator includes Ford Credit and the denominator does not.
  The cover then overstates F's consolidated coverage by about the IE/IENonop gap (+484.7% at
  FY2023, #140).
- TTM 2026-09-30 builds cleanly (IENonop, FY2025 + 9M 2026 − 9M 2025 = 1.440B). Cover is
  −4.96× only because TTM operating income is −7.136B.
- Rubric-lock options stay as #140 framed them (per-filer walk-away, or accept). Not decided here.

## Banks (JPM) and SIC 6199 miners

Same TTM end (2026-09-30) for all five. Values *research preview*; "—" reasons are from the
TTM blanks table.

| Metric | JPM (6021 National Commercial Banks) | CIFR (6199) | HUT (6199) | IREN (6199) | WULF (6199) |
|---|---|---|---|---|---|
| ROCE FT2013 | — OI absent; `LiabilitiesCurrent` not filed (unclassified balance sheet) | −9.2% | −7.6% | −6.9% | −8.5% |
| ROCE op-cap | — same | −10.3% | −7.7% | −8.8% | −11.8% |
| Gross margin | — GP absent; revenue unbuildable at TTM | — GP absent | — GP absent | — GP absent | 25.7% |
| Op margin | — OI absent | −387.2% | −226.9% | −128.5% | −250.0% |
| Cash conversion | — capex absent | — NI ≤ 0 | — capex absent | — NI ≤ 0 | — NI ≤ 0 |
| Interest cover | — OI absent; IE unbuildable since FY2024 | −2.6×‡ | −4.0×‡ | −9.4×‡ | −2.0×‡ |
| Net debt / equity | — LTD None (STD 71.3B `ShortTermBorrowings`) | 8.36 | — LTD/STD None | 1.25 | — STD None (LTD 0.0, see Side obs.) |
| FCF yield | — capex absent | −57.1% | — capex absent | −17.3% | −37.2% |
| Buffett | no signal: financial-sector validation failure | bearish | no signal: A ≠ L + E at FY2025 | no signal: < 5 complete periods | bearish |
| Greenblatt | no signal: SIC 6021 walk-away | bearish | no signal: same validation failure | no signal: pre-NFA snapshot | no signal: pre-NFA snapshot |

Observed:

- **JPM.** Only net income (65.9B), OCF (−84.2B), equity (372.4B), total liabilities (4,719B),
  cash (326.3B, `CashCashEquivalentsRestrictedCash…`) and short-term borrowings resolve at TTM.
  Annually, `Revenues` builds 10/10 (182.4B FY2025), but no 9-month YTD stitches at 2026-09-30.
  Interest builds through FY2023 (81.3B), then not. A bank's OCF swings with trading and loan
  books (−147.8B FY2025, +107.1B FY2022), so OCF-based metrics would not mean what they mean for
  an industrial even if capex existed (*inferred*).
- **Miners (all SIC 6199 "Finance Services", `_company_sic`).**
  - TTM capex dwarfs revenue: IREN 4.95B vs 0.90B, WULF 2.85B vs 0.19B, CIFR 2.74B vs 0.15B.
    So FCF yield is deeply negative and cash conversion is suppressed (NI ≤ 0). *Inferred:* an
    AI/HPC build-out phase.
  - HUT files none of the three capex chain tags in any year (`absent`), so cash conversion and
    FCF yield are blank 5/5 years.
  - HUT FY2024 ROCE +33.8% with OI 0.461B on 0.162B revenue. *Assumed* (not checked):
    fair-value marks on bitcoin holdings run through operating income, so miner ROCE tracks the
    BTC price.
  - Greenblatt exempts 6199 from its financials walk-away by charter
    (`scorers/greenblatt.py:96-103`, `WALK_AWAY_SIC_EXEMPT = {6199}`). *Inferred:* an SIC-range
    financials exclusion for Smith (a rubric-lock item) would catch all four miners unless it
    copies that exemption.

## IREN before FY2025

Observed (companyfacts via `_concept_history`, which keeps only `us-gaap:` / `dei:` concepts,
`fetch.py:330`):

- `NetIncomeLoss` annual durations exist for FY ending **2023-06-30, 2024-06-30, 2025-06-30,
  2026-06-30**. The earliest filing date among all its rows is **2025-08-28**, a 10-K:
  FY2023-FY2024 enter only as comparatives in that first 10-K. `ProfitLoss`: none. Forms seen:
  10-K, 10-Q, DEF 14A. Revenue durations also start at FY2023.
- Annual view: **4 fiscal years** (not 10).
  - Op margin and interest cover compute 4/4.
  - Both ROCEs compute 3/4: FY2023 has equity (0.305B) but no `Liabilities` / `LiabilitiesCurrent`.
  - Net debt / equity computes 2/4: FY2023-FY2024 have no chain debt tag (FY2024 total
    liabilities only 55.3M).
  - Cash conversion computes 1/4: NI ≤ 0 in FY2023, FY2024 and FY2026.
  - ROCE FT2013: FY2024 −2%, FY2025 +1%, FY2026 −8%.
- *Inferred, not checked:* before its FY2025 10-K, IREN filed as a foreign private issuer under
  IFRS. Any `ifrs-full` facts in companyfacts are filtered out by the exact us-gaap/dei match, so
  the pre-FY2023 history is invisible to the engine. #144 reached the same boundary ("IREN's
  us-gaap history starts with that 10-K").
- TTM 2026-09-30 builds every field except gross profit. Engine signals: Buffett
  `only 4 complete periods (need >= 5)`; Greenblatt pre-NFA snapshot (verbatim in § signals).
- **Proxy-statement rounding (observed).** IREN's annual net income comes from **DEF 14A**
  pay-versus-performance facts, because `_annual_at` keeps the latest-filed row
  (`fetch.py:428-430`): FY2026 −703.0M (DEF 14A, filed 2026-10-13) vs −702.621M (10-K). The
  same holds for FY2025 (87.0M vs 86.941M) and FY2023 (−172.0M vs −171.827M). All within 0.25%.

## Buffett and Greenblatt engine signals (the correlation concern)

Offline `uv run whale diagnose T --whale buffett|greenblatt` on the default (newest) snapshot,
quoted as emitted. Rows sorted by TTM ROCE FT2013 (*research preview*). † = the run exited 1 with
no JSON, so no `rubric_version` was emitted; the version shown is the scorer constant
(`scorers/buffett.py:63` `RUBRIC_VERSION = 3`, `scorers/greenblatt.py:69` `RUBRIC_VERSION = 2`).

| Ticker | ROCE FT2013 TTM (*research preview*) | Buffett signal (rubric_version) or verbatim stderr, exit 1 | Buffett score; fundamentals /7; moat /5 | Greenblatt signal (rubric_version) or verbatim stderr, exit 1 | Greenblatt return_on_capital /5 | snapshot read |
|---|---|---|---|---|---|---|
| NVDA | 75.2% | bearish (v3) | 24/27; 7/7; 4/5 | no signal (v2†): `error: MissingDataError: NVDA: snapshot predates the net_fixed_assets field; refetch before diagnosing` | — | NVDA-2026-07-27.json |
| AAPL | 67.4% | bearish (v3) | 15/27; 4/7; 4/5 | no signal (v2†): `error: MissingDataError: AAPL: snapshot predates the net_fixed_assets field; refetch before diagnosing` | — | AAPL-2026-07-27.json |
| MA | 62.6% | bearish (v3) | 13/22; 4/7; 4/5 | neutral (v2) | 5/5 | MA-2026-10-13.json |
| MU | 59.0% | neutral (v3) | 21/27; 7/7; 2/5 | bullish (v2) | 5/5 | MU-2026-10-13.json |
| V | 44.8% | bearish (v3) | 12/22; 4/7; 3/5 | neutral (v2) | 5/5 | V-2026-10-13.json |
| LULU | 26.9% | bullish (v3) | 23/27; 7/7; 5/5 | bullish (v2) | 5/5 | LULU-2026-10-13.json |
| MSFT | 26.0% | bearish (v3) | 22/27; 6/7; 4/5 | no signal (v2†): `error: MissingDataError: MSFT: snapshot predates the net_fixed_assets field; refetch before diagnosing` | — | MSFT-2026-07-29.json |
| PG | 22.5% | bearish (v3) | 13/22; 4/7; 4/5 | neutral (v2) | 5/5 | PG-2026-10-13.json |
| META | 19.1% | bearish (v3) | 19/22; 7/7; 4/5 | neutral (v2) | 5/5 | META-2026-10-13.json |
| KO | 18.8% | bearish (v3) | 16/27; 4/7; 3/5 | neutral (v2) | 5/5 | KO-2026-12-13.json |
| GOOGL | 18.1% | bearish (v3) | 18/22; 7/7; 4/5 | neutral (v2) | 5/5 | GOOGL-2026-10-13.json |
| CCL | 11.5% | bearish (v3) | 7/22; 4/7; 0/5 | neutral (v2) | 1/5 | CCL-2026-10-13.json |
| CAVA | 5.2% | bearish (v3) | 12/27; 3/7; 0/5 | no signal (v2†): `error: MissingDataError: CAVA: snapshot predates the net_fixed_assets field; refetch before diagnosing` | — | CAVA-2026-08-04.json |
| BLDR | 3.2% | bearish (v3) | 12/27; 1/7; 3/5 | no signal (v2†): `error: MissingDataError: BLDR: snapshot predates the net_fixed_assets field; refetch before diagnosing` | — | BLDR-2026-07-28.json |
| AAL | 2.6% | bearish (v3) | 4/22; 2/7; 0/5 | bearish (v2) | 1/5 | AAL-2026-10-13.json |
| GM | 2.4% | bearish (v3) | 5/22; 0/7; 0/5 | no signal (v2†): `error: MissingDataError: GM: latest quarterly period 2026-06-30 is missing rubric inputs -- net_fixed_assets (no net PP&E tag resolved, filed or derived), short_term_debt+long_term_debt (neither resolved: real debt may be invisible, refusing to score enterprise value)` | — | GM-2026-10-13.json |
| F | -4.0% | bearish (v3) | 5/22; 2/7; 0/5 | bearish (v2) | 0/5 | F-2026-10-13.json |
| IREN | -6.9% | no signal (v3†): `error: MissingDataError: IREN: only 4 complete periods (need >= 5). Gaps -- 2025-Q1: depreciation_and_amortization, capital_expenditure, revenue, total_assets, total_liabilities; 2024-Q4: depreciation_and_amortization, capital_expenditure, revenue, total_assets, total_liabilities; 2024-Q3: depreciation_and_amortization, capital_expenditure, revenue; 2024-Q2: capital_expenditure, revenue; 2024-Q1: depreciation_and_amortization, capital_expenditure, revenue, shareholders_equity, outstanding_shares, total_assets, total_liabilities; 2023-Q4: depreciation_and_amortization, capital_expenditure, revenue, shareholders_equity, outstanding_shares, total_assets, total_liabilities` | — | no signal (v2†): `error: MissingDataError: IREN: snapshot predates the net_fixed_assets field; refetch before diagnosing` | — | IREN-2026-08-12.json |
| HUT | -7.6% | no signal (v3†): `error: MissingDataError: HUT: validation failed -- annual_periods: assets != liabilities + equity beyond 8% in 1/5 periods: 2025-12-31 (gap 9.7%)` | — | no signal (v2†): `error: MissingDataError: HUT: validation failed -- annual_periods: assets != liabilities + equity beyond 8% in 1/5 periods: 2025-12-31 (gap 9.7%)` | — | HUT-2026-08-12.json |
| WULF | -8.5% | bearish (v3) | 3/27; 0/7; 1/5 | no signal (v2†): `error: MissingDataError: WULF: snapshot predates the net_fixed_assets field; refetch before diagnosing` | — | WULF-2026-08-12.json |
| CIFR | -9.2% | bearish (v3) | 5/17; 1/7; 0/5 | bearish (v2) | 0/5 | CIFR-2026-10-13.json |
| JNJ | — | bearish (v3) | 13/27; 2/7; 2/5 | neutral (v2) | 5/5 | JNJ-2026-10-13.json |
| JPM | — | no signal (v3†): `error: MissingDataError: JPM: validation failed -- capital_expenditure, current_assets, current_liabilities are structurally absent from all 20 periods — financial-sector filer (banks/insurers file no capex or classified balance sheet); rubric not applicable to financial-sector filers` | — | no signal (v2†): `error: MissingDataError: JPM: SIC 6021 is in 6000–6499 (banks, savings institutions, insurance, brokers): EBIT and working capital do not describe the business — Greenblatt walks away` | — | JPM-2026-10-13.json |

**Observed cross-tab** (median split on TTM ROCE FT2013 = 18.1%, GOOGL; the split is
descriptive, not a bar):

| ROCE FT2013 TTM group | Tickers | Buffett signals | Buffett score % range | fundamentals /7 range | moat /5 range | Greenblatt signals | Greenblatt ROC /5 range |
|---|---|---|---|---|---|---|---|
| above median | AAPL KO LULU MA META MSFT MU NVDA PG V | bearish 8, bullish 1, neutral 1 | 54.5–88.9% | 4–7 | 2–5 | bullish 2, neutral 5, no signal (exit 1) 3 | 5–5 |
| at median | GOOGL | bearish 1 | 81.8–81.8% | 7–7 | 4–4 | neutral 1 | 5–5 |
| below median | AAL BLDR CAVA CCL CIFR F GM HUT IREN WULF | bearish 8, no signal (exit 1) 2 | 11.1–44.4% | 0–4 | 0–3 | bearish 3, neutral 1, no signal (exit 1) 6 | 0–1 |
| ROCE blank | JNJ JPM | bearish 1, no signal (exit 1) 1 | 48.1–48.1% | 2–2 | 2–2 | neutral 1, no signal (exit 1) 1 | 5–5 |

Observed:

- **Score level: aligned.** Above-median ROCE names score 54.5-88.9% on Buffett. Below-median
  names score 11.1-44.4%. The two ranges do not overlap. Buffett fundamentals run 4-7 vs 0-4, and
  moat 2-5 vs 0-3.
- **Greenblatt's return_on_capital dimension: aligned.** 5/5 at every scored name at or above
  the median (8/8), and 0-1/5 at the 4 scored names below it.
- **Signal level: not aligned.** Buffett is bearish on 8/10 above-median names. Each of those 8
  has `margin_of_safety` ≤ −0.30: AAPL −0.7437, KO −0.5923, MA −0.5659, META −0.9288,
  MSFT −0.5445, NVDA −0.561, PG −0.4747, V −0.4895 (and GOOGL −0.8204). That trips the bearish
  rule (`scorers/buffett.py:833-838`, `BEARISH_MOS = -0.30` at line 68). LULU (MoS +1.2593) is
  the one bullish name; MU (−0.2878) is neutral.

*Inferred:* a Smith quality block built on ROCE and margins would rank this roster much like
Buffett's score and Greenblatt's ROC dimension. Whether a Smith whale adds independent
information then rests on the rubric-lock choices that are not quality: the FCF-yield / valuation
treatment, and the sector exclusions.

**Alternative explanation:** the roster mixes mega-cap compounders with loss-making miners and
cyclicals, so any quality metric splits it the same way. The alignment may reflect roster
composition more than redundancy between the metrics. A roster of only profitable names would
test that. No verdict here.

## Side observations (not asked; for the rubric lock)

- **JNJ operating income.** `OperatingIncomeLoss` is unbuildable at every FY end and at TTM.
  #144 found the snapshot's OI is the 2015-03-29 TTM (21.767B, abandoned tag). Greenblatt still
  scores JNJ return_on_capital 5/5 off the snapshot. *Inferred:* that 5/5 rests on the stale value.
- **WULF LTD = 0.0 at TTM** comes from `FinanceLeaseLiabilityNoncurrent@2026-09-30`. The earlier
  chain tags have no value within 135 days. The 2026-06-30 snapshot window shows
  `LongTermDebtNoncurrent@2026-03-31` = 3.06B. So a filed-zero lease tag stands in for ~3B of
  debt (*inferred*). F has the same pattern: its only resolving LTD tag is the annual
  finance-lease one. Net debt for Smith would need a stricter "missing ≠ 0" rule than `_balance_at`
  first-tag-with-a-value gives.
- **GOOGL TTM:** net income 235.7B > OCF 179.6B, and capex 159.8B → cash conversion 0.08,
  FCF yield 0.5%. *Inferred:* non-cash gains in net income. META (0.38) and MSFT (0.42) show a
  similar capex drag at a smaller scale (*inferred*).
- **CAVA FY2022:** equity −0.45B, so capital employed −0.16B and ROCE is suppressed. *Inferred:*
  pre-IPO redeemable preferred sat outside equity and liabilities.
- **Snapshot windows lag live data:** 20/23 newest snapshots end 1-2 quarters before the live TTM
  end (§ Method), so a Smith scorer on today's snapshots sees older windows than this note.

## Criteria check

| Criterion | Result |
|---|---|
| 23/23 rows | **Met**: TTM table, FCF table, signals table each 23 rows |
| Every blank has a reason | **Met**: TTM blanks table (45 cells) + annual blanks table; every "—" in the TTM table has a row there |
| Every ratio labelled *research preview* | **Met**: header note + every metrics table heading |
| No un-labelled bar; nothing presented as Smith's | **Met**: one bar (ROCE ≥ 15%), labelled **INVENTED**; Greenblatt's 6% not used; the median split is descriptive |
| Field values from engine functions only | **Met**: `fetch.py` helpers imported (§ Method); only the 8 ratios computed |
| Buffett/Greenblatt from offline `whale diagnose` only, verbatim | **Met**: 46 runs, signal + rubric_version or stderr quoted |
| 0 Alpha Vantage calls; no fetch / prices / `--market-cap` | **Met** |
| No snapshot writes; `git status --porcelain` unchanged | **Met**: clean before and after |
| Identity never echoed | **Met**: `grep -rqF "$EDGAR_IDENTITY"` over the scratchpad → clean |
| F / banks + 6199 / IREN sections | **Met** |
