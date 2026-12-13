"""fetch_snapshot end to end over a fake edgartools company (offline).

The network seams (`_edgar_company`, the two Alpha Vantage seams
`_av_quote_json` and `_av_shares_json`, the filings-text and Form 4
collectors) are monkeypatched; everything between them — quarter dedupe, TTM assembly,
balance matching, annual periods, market cap derivation, snapshot shape and
the validation section — runs for real. The fake company answers the same
three questions edgartools does: `get_ttm`, `facts.query().by_concept()` and
`get_filings`.
"""

from dataclasses import dataclass
from datetime import date, timedelta

import pandas as pd
import pytest

from whale_engine import fetch, prices
from whale_engine.fetch import FetchError, fetch_snapshot

TODAY = date(2026, 7, 27)
LATEST_WINDOW = date(2026, 3, 31)  # what EDGAR has actually filed by TODAY
SHARES = 1_000_000.0
PRICE = 50.0
AV_SHARES = SHARES  # Alpha Vantage agrees with the filed count by default


def _av_shares(ticker, basic):
    return {
        "symbol": ticker,
        "status": "success",
        "data": [
            {
                "date": "2026-03-31",
                "shares_outstanding_diluted": str(int(basic)),
                "shares_outstanding_basic": str(int(basic)),
            }
        ],
    }


def _quarter_ends(latest: date, n: int) -> list[date]:
    ends, d = [], latest
    for _ in range(n):
        ends.append(d)
        # Previous quarter end: the last day of the month three months earlier.
        month = ends[-1].month - 3
        year = ends[-1].year
        if month <= 0:
            month, year = month + 12, year - 1
        d = (date(year, month, 28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
    return ends


@dataclass
class _TTM:
    value: float
    as_of_date: date
    has_gaps: bool = False
    warning: str | None = None


class _Query:
    def __init__(self, df):
        self._df = df

    def by_concept(self, tag):
        return _Query(self._df[self._df["concept"].str.endswith(":" + tag)])

    def to_dataframe(self):
        return self._df


class _Facts:
    def __init__(self, df):
        self._df = df

    def query(self):
        return _Query(self._df)


class _Filings(list):
    def head(self, n):
        return self[:n]


class FakeCompany:
    """Ten years of clean, boring filings: one net-income TTM window per
    quarter, a full balance sheet at every quarter end and fiscal year end."""

    sic = "7372"
    industry = "Services-Prepackaged Software"

    def __init__(self, distinct_windows: int = 12, with_shares: bool = True):
        self.window_ends = _quarter_ends(LATEST_WINDOW, distinct_windows)
        self.with_shares = with_shares
        self.facts = _Facts(self._facts_frame())

    # --- edgartools surface -------------------------------------------------
    def get_ttm(self, tag, as_of):
        year, q = int(as_of[:4]), int(as_of[-1])
        asked = (date(year, 3 * q, 28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        end = min(asked, LATEST_WINDOW)  # edgartools clamps to the latest window
        if end not in self.window_ends:
            return None
        i = self.window_ends.index(end)
        base = {
            "NetIncomeLoss": 10_000_000.0,
            "Revenues": 100_000_000.0,
            "NetCashProvidedByUsedInOperatingActivities": 12_000_000.0,
            "PaymentsToAcquirePropertyPlantAndEquipment": 2_000_000.0,
            "DepreciationDepletionAndAmortization": 1_500_000.0,
        }.get(tag)
        if base is None:
            return None
        return _TTM(value=base * (1 + 0.02 * (len(self.window_ends) - i)), as_of_date=end)

    def get_filings(self, form):
        return _Filings()  # no 8-K 4.02 restatements, no fallback filings needed

    # --- fixture data -------------------------------------------------------
    def _facts_frame(self):
        rows = []
        fy_ends = [e for e in self.window_ends if e.month == 12]
        for end in fy_ends:
            rows.append(
                ("us-gaap:NetIncomeLoss", "duration", end - timedelta(days=364), end, 40e6, end)
            )
        instants = {
            "us-gaap:StockholdersEquity": 200e6,
            "us-gaap:Assets": 500e6,
            "us-gaap:Liabilities": 300e6,
            "us-gaap:AssetsCurrent": 150e6,
            "us-gaap:LiabilitiesCurrent": 100e6,
            "us-gaap:CashAndCashEquivalentsAtCarryingValue": 80e6,
            "us-gaap:LongTermDebtNoncurrent": 50e6,
        }
        if self.with_shares:
            instants["us-gaap:CommonStockSharesOutstanding"] = SHARES
        for end in self.window_ends:
            for concept, value in instants.items():
                rows.append((concept, "instant", None, end, value, end + timedelta(days=40)))
        return pd.DataFrame(
            rows,
            columns=[
                "concept",
                "period_type",
                "period_start",
                "period_end",
                "numeric_value",
                "filing_date",
            ],
        )


@pytest.fixture
def offline_seams(monkeypatch):
    monkeypatch.setenv("EDGAR_IDENTITY", "Test Runner test@example.com")
    monkeypatch.setenv("ALPHAVANTAGE_API_KEY", "TESTKEY123")
    calls: list = []

    def quote(ticker, key):
        calls.append("GLOBAL_QUOTE")
        return {
            "Global Quote": {
                "01. symbol": ticker,
                "05. price": f"{PRICE:.4f}",
                "07. latest trading day": TODAY.isoformat(),
            }
        }

    def shares(ticker, key):
        calls.append("SHARES_OUTSTANDING")
        return _av_shares(ticker, AV_SHARES)

    monkeypatch.setattr(fetch, "_av_quote_json", quote)
    monkeypatch.setattr(fetch, "_av_shares_json", shares)
    # The free tier's ~1 request/second burst limit: record the pause, don't sleep.
    monkeypatch.setattr(prices, "_pause", lambda seconds: calls.append(f"pause {seconds}"))
    monkeypatch.setattr(fetch, "_edgartools_version", lambda: "0.0-test")
    monkeypatch.setattr(
        "whale_engine.filings_text.extract_filings_text", lambda company, ticker: (None, [])
    )
    monkeypatch.setattr(
        "whale_engine.insider.collect_insider_activity", lambda company, today: (None, None)
    )
    return calls


def test_happy_path_builds_a_complete_snapshot(offline_seams, monkeypatch):
    company = FakeCompany()
    monkeypatch.setattr(fetch, "_edgar_company", lambda ticker: company)

    snap = fetch_snapshot("FAKE", today=TODAY)

    assert snap["ticker"] == "FAKE" and snap["fetched_at"] == "2026-07-27"
    assert snap["schema_version"] == 2
    assert snap["source"]["fundamentals"] == "SEC EDGAR via edgartools 0.0-test"
    assert len(snap["periods"]) == fetch.N_PERIODS
    # Labelled from the window EDGAR actually returned, not the quarter asked for.
    assert snap["periods"][0]["period_end"] == "2026-03-31"
    assert snap["periods"][0]["as_of_quarter"] == "2026-Q1"
    assert [p["period_end"] for p in snap["periods"]] == sorted(
        (p["period_end"] for p in snap["periods"]), reverse=True
    )
    first = snap["periods"][0]
    assert first["ttm"]["revenue"] > first["ttm"]["net_income"] > 0
    assert first["balance"]["outstanding_shares"] == SHARES
    assert first["tags_used"]["net_income"] == "NetIncomeLoss"

    # Market cap is derived from the pinned price and the freshest filed count.
    assert snap["market_cap"] == PRICE * SHARES
    assert snap["market_cap_source"] == (
        "derived:alphavantage.global_quote.price@2026-07-27"
        "xCommonStockSharesOutstanding@2026-03-31"
    )
    assert snap["source"]["market_data"] == "alphavantage:GLOBAL_QUOTE (keyed, end-of-day close)"
    assert snap["price_reference"] == {
        "source": "alphavantage:global_quote",
        "price": PRICE,
        "price_field": "05. price",
        "latest_trading_day": "2026-07-27",
        "shares": SHARES,
        "shares_source": "CommonStockSharesOutstanding@2026-03-31",
    }
    assert snap["market_cap_check"]["deviation_pct"] == 0.0
    assert snap["market_cap_check"]["reference_source"].startswith(
        "alphavantage:SHARES_OUTSTANDING.shares_outstanding_basic@2026-03-31"
    )
    # Two of the free key's 25 daily calls, paced past the 1/s burst limit.
    assert offline_seams == ["GLOBAL_QUOTE", "pause 2.0", "SHARES_OUTSTANDING"]

    assert snap["sic"] == "7372" and snap["sic_description"].startswith("Services")
    assert snap["annual_periods"] and snap["annual_periods"][0]["ttm"]["net_income"] == 40e6
    assert "restatement_402" in snap["validation"]["checks_run"]
    assert "insider_activity" not in snap and "filings_sidecar" not in snap


def test_too_few_ttm_windows_hard_fails_before_any_scoring(offline_seams, monkeypatch):
    company = FakeCompany(distinct_windows=4)
    monkeypatch.setattr(fetch, "_edgar_company", lambda ticker: company)

    with pytest.raises(FetchError, match=r"only 4 distinct TTM windows found on EDGAR \(need 10\)"):
        fetch_snapshot("YOUNG", today=TODAY)


def test_no_share_count_anywhere_hard_fails_the_market_cap(offline_seams, monkeypatch):
    company = FakeCompany(with_shares=False)
    monkeypatch.setattr(fetch, "_edgar_company", lambda ticker: company)

    with pytest.raises(FetchError, match="no share count on EDGAR under any known tag"):
        fetch_snapshot("BARE", today=TODAY)


def test_missing_alphavantage_key_hard_fails_before_any_network(offline_seams, monkeypatch):
    monkeypatch.delenv("ALPHAVANTAGE_API_KEY")

    def no_edgar(ticker):
        raise AssertionError("EDGAR must not be called without the Alpha Vantage key")

    monkeypatch.setattr(fetch, "_edgar_company", no_edgar)
    with pytest.raises(FetchError, match=r"ALPHAVANTAGE_API_KEY.*--market-cap"):
        fetch_snapshot("FAKE", today=TODAY)
    assert offline_seams == []


def test_manual_market_cap_needs_no_alphavantage_key(offline_seams, monkeypatch):
    monkeypatch.delenv("ALPHAVANTAGE_API_KEY")
    monkeypatch.setattr(fetch, "_edgar_company", lambda ticker: FakeCompany())

    snap = fetch_snapshot("FAKE", today=TODAY, market_cap_override=5e7)

    assert snap["market_cap"] == 5e7
    assert snap["market_cap_source"] == "manual:owner-supplied"
    assert "price_reference" not in snap and "market_cap_check" not in snap
    assert offline_seams == []  # no Alpha Vantage call at all


def test_stale_pre_split_share_count_hard_fails_against_av_witness(offline_seams, monkeypatch):
    """#77 regression: MA's stale pre-split filed count put the derived cap at
    ~$68.9B against ~$499B. Here the filed count (1M) is a tenth of Alpha
    Vantage's (10M): -90% is far past the 25% witness tolerance."""
    monkeypatch.setattr(fetch, "_edgar_company", lambda ticker: FakeCompany())
    monkeypatch.setattr(fetch, "_av_shares_json", lambda t, k: _av_shares(t, 10 * SHARES))

    with pytest.raises(FetchError, match=r"deviates -90\.0%.*SHARES_OUTSTANDING.*--market-cap"):
        fetch_snapshot("FAKE", today=TODAY)


class CashFlowFakeCompany(FakeCompany):
    """FakeCompany plus filed OCF durations (FY + 3/6/9-month YTDs per calendar
    year). Discrete quarters are Q1=10, Q2=20, Q3=-5, Q4=30, times 1 (2023),
    2 (2024), 3 (2025), 4 (2026) — so every TTM spans a negative quarter.
    No interest-expense tag is filed at all."""

    YTD = {3: 10.0, 6: 30.0, 9: 25.0, 12: 55.0}

    def _facts_frame(self):
        base = super()._facts_frame()
        rows = []
        for year, scale in [(2023, 1), (2024, 2), (2025, 3), (2026, 4)]:
            for months, ytd in self.YTD.items():
                month_end = date(year, months, 28) + timedelta(days=4)
                end = month_end.replace(day=1) - timedelta(days=1)
                if end > LATEST_WINDOW:
                    continue
                rows.append(
                    {
                        "concept": "us-gaap:NetCashProvidedByUsedInOperatingActivities",
                        "period_type": "duration",
                        "period_start": date(year, 1, 1),
                        "period_end": end,
                        "numeric_value": ytd * scale,
                        "filing_date": end + timedelta(days=40),
                    }
                )
        return pd.concat([base, pd.DataFrame(rows)], ignore_index=True)


def test_built_flows_land_on_both_arrays_never_through_get_ttm(offline_seams, monkeypatch):
    monkeypatch.setattr(fetch, "_edgar_company", lambda ticker: CashFlowFakeCompany())

    snap = fetch_snapshot("CASH", today=TODAY)

    by_end = {p["period_end"]: p for p in snap["periods"]}
    # 2025-09-30: Q4'24 60 + Q1'25 30 + Q2'25 60 + Q3'25 -15 = 135 (the fake's
    # get_ttm would have answered ~12M for this tag).
    q3 = by_end["2025-09-30"]
    assert q3["ttm"]["operating_cash_flow"] == 135.0
    assert q3["tags_used"]["operating_cash_flow"] == (
        "derived:NetCashProvidedByUsedInOperatingActivities@FY2024-01-01..2024-12-31"
        "+YTD2025-01-01..2025-09-30-YTD2024-01-01..2024-09-30"
    )
    # 2026-03-31: Q2'25 60 + Q3'25 -15 + Q4'25 90 + Q1'26 40 = 175.
    assert by_end["2026-03-31"]["ttm"]["operating_cash_flow"] == 175.0
    # Untagged interest: None on every period, the reason in tags_used, never 0.
    for p in snap["periods"] + snap["annual_periods"]:
        assert p["ttm"]["interest_expense"] is None
        assert p["tags_used"]["interest_expense_missing"].startswith("absent: ")

    # Annual path: the exact fiscal-year duration only.
    fy = {p["period_end"]: p for p in snap["annual_periods"]}
    assert fy["2025-12-31"]["ttm"]["operating_cash_flow"] == 165.0
    assert fy["2025-12-31"]["tags_used"]["operating_cash_flow"] == (
        "NetCashProvidedByUsedInOperatingActivities@2025-01-01..2025-12-31"
    )

    # No validation finding names either field (#109 default: none).
    for f in snap["validation"]["findings"]:
        assert "operating_cash_flow" not in str(f) and "interest_expense" not in str(f)
