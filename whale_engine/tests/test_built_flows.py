"""Engine-built TTM flows: operating_cash_flow + interest_expense (#145, map #143).

Additive snapshot fields (SIC / net_fixed_assets precedent): no
schema_version bump, no new validation finding. Their TTM is built by the
engine from filed fiscal-year + year-to-date durations — never edgartools
get_ttm, which drops negative derived quarters for `*cash*` concepts and sums
non-consecutive quarters (research/smith-cashflow-interest-coverage-2026.md).

Fixture: tests/fixtures/edgar_companyfacts_ocf_interest.json, a read-only SEC
companyfacts pull (see its _meta). Expected values are the filed 10-K figures,
or hand-stitched from the fixture rows quoted next to each assertion.
"""

import json
from datetime import date
from pathlib import Path

import pandas as pd

import whale_engine.fetch as fetch

FIXTURE = Path(__file__).parent / "fixtures" / "edgar_companyfacts_ocf_interest.json"

OCF = "NetCashProvidedByUsedInOperatingActivities"
OCF_CO = "NetCashProvidedByUsedInOperatingActivitiesContinuingOperations"
IE_NONOP = "InterestExpenseNonoperating"
IE = "InterestExpense"


def _histories(ticker: str) -> dict:
    """Fixture rows -> companyfacts-shaped histories, keyed by tag (None = no fact)."""
    raw = json.loads(FIXTURE.read_text())[ticker]
    out = {}
    for tag, rows in raw.items():
        if not rows:
            out[tag] = None
            continue
        out[tag] = pd.DataFrame(
            {
                "concept": f"us-gaap:{tag}",
                "period_type": "duration",
                "period_start": [date.fromisoformat(r[0]) for r in rows],
                "period_end": [date.fromisoformat(r[1]) for r in rows],
                "numeric_value": [r[2] for r in rows],
                "filing_date": [date.fromisoformat(r[3]) for r in rows],
                "form_type": [r[4] for r in rows],
            }
        )
    return out


def _quarterly(ticker: str, window_end: date):
    return fetch._build_engine_ttm(window_end, _histories(ticker), stitch=True)


def test_ko_fy2024_ocf_is_the_filed_10k_figure():
    # get_ttm dropped KO's negative derived Q3 2024 and stored 10.734B (+57.7%).
    # Filed FY2024 OCF: 2024-01-01..2024-12-31 = 6,805M (10-K 2026-02-20).
    ttm, tags = _quarterly("KO", date(2024, 12, 31))
    assert ttm["operating_cash_flow"] == 6_805_000_000.0
    assert tags["operating_cash_flow"] == f"{OCF}@2024-01-01..2024-12-31"


def test_ko_q3_2024_stitch_keeps_the_negative_quarter():
    # Q3 2024 alone is negative (9M YTD 2,854M < 6M YTD 4,113M); get_ttm dropped
    # it and lagged 91 days. FY2023 11,599 + YTD-9M 2024 2,854 - YTD-9M 2023 8,929.
    ttm, tags = _quarterly("KO", date(2024, 9, 27))
    assert ttm["operating_cash_flow"] == 5_524_000_000.0
    assert tags["operating_cash_flow"] == (
        f"derived:{OCF}@FY2023-01-01..2023-12-31"
        "+YTD2024-01-01..2024-09-27-YTD2023-01-01..2023-09-29"
    )


def test_jpm_fy2024_ocf_keeps_its_filed_negative_sign():
    # get_ttm: +92.300B. Filed FY2024 OCF: -42,012M.
    ttm, tags = _quarterly("JPM", date(2024, 12, 31))
    assert ttm["operating_cash_flow"] == -42_012_000_000.0
    assert tags["operating_cash_flow"] == f"{OCF}@2024-01-01..2024-12-31"


def test_jpm_mid_year_stitch_is_negative():
    # FY2024 -42,012 + YTD-6M 2025 -222,292 - YTD-6M 2024 -115,689 = -148,615M.
    ttm, tags = _quarterly("JPM", date(2025, 6, 30))
    assert ttm["operating_cash_flow"] == -148_615_000_000.0
    assert tags["operating_cash_flow"].startswith(f"derived:{OCF}@FY2024-01-01..2024-12-31")


def test_wulf_fy2025_ocf_keeps_its_filed_negative_sign():
    # get_ttm: +0.107B. Filed FY2025 OCF: -123.18M.
    ttm, tags = _quarterly("WULF", date(2025, 12, 31))
    assert ttm["operating_cash_flow"] == -123_180_000.0
    assert tags["operating_cash_flow"] == f"{OCF}@2025-01-01..2025-12-31"


def test_wulf_q3_2025_stitch():
    # FY2024 -24.422 + YTD-9M 2025 -35.009 - YTD-9M 2024 18.302 = -77.733M.
    ttm, _ = _quarterly("WULF", date(2025, 9, 30))
    assert ttm["operating_cash_flow"] == -77_733_000.0


def test_lulu_interest_is_absent_never_zero():
    # LULU files no InterestExpenseNonoperating or InterestExpense at all.
    ttm, tags = _quarterly("LULU", date(2026, 5, 3))
    assert ttm["interest_expense"] is None
    assert "interest_expense" not in tags
    assert tags["interest_expense_missing"] == (
        f"absent: no {IE_NONOP} or {IE} duration filed"
    )
    # OCF still builds: FY ending 2026-02-01 1,602.477 + Q1 YTD 2026-05-03 214.440
    # - Q1 YTD 2025-05-04 -118.954 = 1,935.871M.
    assert ttm["operating_cash_flow"] == 1_935_871_000.0


def test_meta_10k_only_interest_is_unbuildable_off_fiscal_year_end():
    # META tags interest in 10-Ks only: no YTD leg, so no window but the FY end.
    ttm, tags = _quarterly("META", date(2026, 6, 30))
    assert ttm["interest_expense"] is None
    assert "interest_expense" not in tags
    assert tags["interest_expense_missing"] == (
        "unbuildable: no 12-month duration or FY+YTD-YTD stitch ends at "
        f"2026-06-30 under {IE_NONOP} or {IE}"
    )


def test_meta_interest_resolves_at_its_fiscal_year_end():
    ttm, tags = _quarterly("META", date(2025, 12, 31))
    assert ttm["interest_expense"] == 1_165_000_000.0
    assert tags["interest_expense"] == f"{IE_NONOP}@2025-01-01..2025-12-31"
    assert "interest_expense_missing" not in tags


def test_jnj_2024_03_31_falls_through_to_the_tag_that_builds():
    # get_ttm let InterestExpense win a tie at +18.0% (0.844B vs 0.715B).
    # InterestExpenseNonoperating has no Q1-2023 comparative, so it cannot
    # stitch; legs never mix tags, so the chain falls through to InterestExpense:
    # FY2023 772 + Q1-2024 155 - Q1-2023 212 (restated in the 2024-05-01 10-Q;
    # the 2023-04-28 original said 215 — latest filing wins) = 715M, the same
    # figure as the four clean IENonop quarters (217 + 192 + 151 + 155).
    ttm, tags = _quarterly("JNJ", date(2024, 3, 31))
    assert ttm["interest_expense"] == 715_000_000.0
    assert tags["interest_expense"] == (
        f"derived:{IE}@FY2023-01-02..2023-12-31"
        "+YTD2024-01-01..2024-03-31-YTD2023-01-02..2023-04-02"
    )


def test_chain_order_breaks_a_tie_when_both_tags_build():
    # JNJ FY2023: both tags file 2023-01-02..2023-12-31 = 772M; the newer tag wins.
    ttm, tags = _quarterly("JNJ", date(2023, 12, 31))
    assert ttm["interest_expense"] == 772_000_000.0
    assert tags["interest_expense"] == f"{IE_NONOP}@2023-01-02..2023-12-31"


def test_non_numeric_filed_value_hard_fails():
    import pytest

    histories = _histories("KO")
    bad = histories[OCF].copy()
    bad.loc[bad["period_end"] == date(2024, 12, 31), "numeric_value"] = float("nan")
    histories[OCF] = bad
    with pytest.raises(fetch.FetchError, match=r"operating_cash_flow.*2024-12-31.*not a finite"):
        fetch._build_engine_ttm(date(2024, 12, 31), histories, stitch=True)
