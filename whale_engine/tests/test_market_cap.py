"""Unit tests for the Alpha Vantage-derived market cap (#134). Offline: the
two Alpha Vantage network seams (_av_quote_json for GLOBAL_QUOTE,
_av_shares_json for SHARES_OUTSTANDING) are monkeypatched with the response
shapes observed live (KO GLOBAL_QUOTE 2026-12-09, KO SHARES_OUTSTANDING
2026-12-11).
"""

from datetime import date

import pandas as pd
import pytest

import whale_engine.fetch as fetch
from whale_engine.fetch import FetchError

TODAY = date(2026, 12, 10)
FAKE_KEY = "TESTKEY123"


def _quote(price="97.0500", latest_trading_day="2026-12-08", symbol="KO"):
    # Real shape from GLOBAL_QUOTE (KO, observed 2026-12-09): string values
    # under numbered keys; the date carries no time of day.
    return {
        "Global Quote": {
            "01. symbol": symbol,
            "05. price": price,
            "07. latest trading day": latest_trading_day,
            "08. previous close": "96.3400",
        }
    }


# --- _fetch_av_close --------------------------------------------------------


def test_close_happy_path(monkeypatch):
    monkeypatch.setattr(fetch, "_av_quote_json", lambda t, k: _quote())
    price, latest_trading_day = fetch._fetch_av_close("KO", TODAY, FAKE_KEY)
    assert price == 97.05
    assert latest_trading_day == "2026-12-08"


RATE_LIMIT = (
    "We have detected your API key as TESTKEY123 and our standard API rate "
    "limit is 25 requests per day. Please subscribe to any of the premium plans "
    "at https://www.alphavantage.co/premium/ to instantly remove all daily rate limits."
)


@pytest.mark.parametrize("vendor_key", ["Information", "Note", "Error Message"])
def test_vendor_message_hard_fails_verbatim_with_key_redacted(monkeypatch, vendor_key):
    monkeypatch.setattr(fetch, "_av_quote_json", lambda t, k: {vendor_key: RATE_LIMIT})
    with pytest.raises(FetchError) as exc:
        fetch._fetch_av_close("KO", TODAY, FAKE_KEY)
    msg = str(exc.value)
    assert FAKE_KEY not in msg
    assert f"{vendor_key}: We have detected your API key as <redacted> and our standard" in msg
    assert "25 requests per day" in msg
    assert "--market-cap" in msg


@pytest.mark.parametrize("price", ["0.0000", "-3.2", "abc", None])
def test_non_positive_or_missing_price_hard_fails(monkeypatch, price):
    monkeypatch.setattr(fetch, "_av_quote_json", lambda t, k: _quote(price=price))
    with pytest.raises(FetchError, match=r"05\. price.*--market-cap"):
        fetch._fetch_av_close("KO", TODAY, FAKE_KEY)


def test_unknown_ticker_empty_quote_hard_fails(monkeypatch):
    # GLOBAL_QUOTE answers an unknown symbol with an empty quote object.
    monkeypatch.setattr(fetch, "_av_quote_json", lambda t, k: {"Global Quote": {}})
    with pytest.raises(FetchError, match=r"--market-cap"):
        fetch._fetch_av_close("ZZZZQQ", TODAY, FAKE_KEY)


@pytest.mark.parametrize("day", [None, "", "12/08/2026", "2026-13-01"])
def test_unparseable_latest_trading_day_hard_fails(monkeypatch, day):
    monkeypatch.setattr(fetch, "_av_quote_json", lambda t, k: _quote(latest_trading_day=day))
    with pytest.raises(FetchError, match=r"07\. latest trading day.*--market-cap"):
        fetch._fetch_av_close("KO", TODAY, FAKE_KEY)


def test_stale_quote_hard_fails(monkeypatch):
    monkeypatch.setattr(
        fetch, "_av_quote_json", lambda t, k: _quote(latest_trading_day="2026-12-04")
    )
    with pytest.raises(FetchError, match=r"6 calendar days old.*--market-cap"):
        fetch._fetch_av_close("KO", TODAY, FAKE_KEY)


def test_staleness_boundary_five_days_ok(monkeypatch):
    monkeypatch.setattr(
        fetch, "_av_quote_json", lambda t, k: _quote(latest_trading_day="2026-12-05")
    )
    price, day = fetch._fetch_av_close("KO", TODAY, FAKE_KEY)
    assert (price, day) == (97.05, "2026-12-05")


def test_quote_for_another_symbol_hard_fails(monkeypatch):
    monkeypatch.setattr(fetch, "_av_quote_json", lambda t, k: _quote(symbol="KOF"))
    with pytest.raises(FetchError, match=r"'KOF'.*--market-cap"):
        fetch._fetch_av_close("KO", TODAY, FAKE_KEY)


def test_network_failure_hard_fails_without_echoing_the_url(monkeypatch):
    def boom(t, k):
        raise OSError(f"HTTP Error 503 for https://x/query?apikey={k}")

    monkeypatch.setattr(fetch, "_av_quote_json", boom)
    with pytest.raises(FetchError) as exc:
        fetch._fetch_av_close("KO", TODAY, FAKE_KEY)
    assert FAKE_KEY not in str(exc.value)
    assert exc.value.__cause__ is None and exc.value.__suppress_context__
    assert "OSError" in str(exc.value) and "--market-cap" in str(exc.value)


# --- manual override --------------------------------------------------------


def test_manual_override_valid():
    cap, source = fetch._manual_market_cap(5e9)
    assert cap == 5e9
    assert source == "manual:owner-supplied"


@pytest.mark.parametrize("bad", [0, -1.0, "abc", None])
def test_manual_override_invalid_hard_fails(bad):
    with pytest.raises(FetchError):
        fetch._manual_market_cap(bad)


def test_cli_passes_override_through(monkeypatch, tmp_path, capsys):
    """`fetch T --market-cap X` must reach fetch_snapshot as the override."""
    from whale_engine import cli

    captured = {}

    def fake_fetch_snapshot(ticker, market_cap_override=None):
        captured["ticker"] = ticker
        captured["override"] = market_cap_override
        return {
            "ticker": ticker.upper(),
            "fetched_at": "2026-07-28",
            "market_cap": market_cap_override,
        }

    monkeypatch.setattr(fetch, "fetch_snapshot", fake_fetch_snapshot)
    rc = cli.main(
        ["fetch", "KO", "--market-cap", "5e9", "--snapshots-dir", str(tmp_path)]
    )
    assert rc == 0
    assert captured == {"ticker": "KO", "override": 5e9}
    assert (tmp_path / "KO-2026-07-28.json").exists()


# --- freshest share count ---------------------------------------------------


def _history(rows):
    """rows: [(period_end, value, filing_date)] as instants."""
    return pd.DataFrame(
        {
            "period_type": "instant",
            "period_end": [r[0] for r in rows],
            "numeric_value": [r[1] for r in rows],
            "filing_date": [r[2] for r in rows],
        }
    )


def test_freshest_instant_picks_latest_filed():
    hist = _history(
        [
            ("2026-01-25", 24_304_000_000.0, "2026-02-26"),  # FY-end, stale
            ("2026-06-30", 24_100_000_000.0, "2026-07-15"),  # freshest cover page
        ]
    )
    value, end = fetch._freshest_instant(hist)
    assert value == 24_100_000_000.0
    assert end == "2026-06-30"


def test_freshest_share_count_prefers_dei_on_date_tie():
    dei = _history([("2026-06-30", 1_000.0, "2026-07-15")])
    gaap = _history([("2026-06-30", 999.0, "2026-07-20")])
    shares, source = fetch._freshest_share_count(
        "TST",
        [("CommonStockSharesOutstanding", gaap), (fetch.COVER_SHARES_TAG, dei)],
        cover_rows=[],
        shares_proxy_history=None,
        latest_window_end=date(2026, 6, 30),
    )
    assert shares == 1_000.0
    assert source == "dei:EntityCommonStockSharesOutstanding@2026-06-30"


def test_freshest_share_count_fresher_gaap_beats_dei():
    dei = _history([("2026-06-30", 1_000.0, "2026-07-15")])
    gaap = _history([("2026-07-10", 999.0, "2026-07-20")])
    shares, source = fetch._freshest_share_count(
        "TST",
        [("CommonStockSharesOutstanding", gaap), (fetch.COVER_SHARES_TAG, dei)],
        cover_rows=[],
        shares_proxy_history=None,
        latest_window_end=date(2026, 6, 30),
    )
    assert shares == 999.0
    assert source == "CommonStockSharesOutstanding@2026-07-10"


def test_freshest_share_count_stale_dei_loses_to_current_proxy():
    # The MA witness-gate shape: MA's dei companyfacts history topped out at a 2010
    # pre-split fact while the weighted-average proxy was current.
    dei = _history([("2010-10-27", 122_530_193.0, "2010-11-02")])
    proxy = _history([])
    proxy = pd.DataFrame(
        {
            "period_type": "duration",
            "period_end": ["2026-03-31"],
            "numeric_value": [891_000_000.0],
            "filing_date": ["2026-04-29"],
        }
    )
    shares, source = fetch._freshest_share_count(
        "MA",
        [(fetch.COVER_SHARES_TAG, dei)],
        cover_rows=[],
        shares_proxy_history=proxy,
        latest_window_end=date(2026, 3, 31),
    )
    assert shares == 891_000_000.0
    assert source == f"proxy:{fetch.SHARES_PROXY_TAG}@2026-03-31"


def test_freshest_share_count_uses_cover_rows_for_multiclass():
    cover_rows = [
        (date(2026, 1, 22), 1_815_172_471.0, 4, "2026-01-30"),
        (date(2025, 10, 20), 1_820_000_000.0, 4, "2025-11-15"),
    ]
    shares, source = fetch._freshest_share_count(
        "V",
        [(fetch.COVER_SHARES_TAG, None)],
        cover_rows=cover_rows,
        shares_proxy_history=None,
        latest_window_end=date(2026, 3, 31),
    )
    assert shares == 1_815_172_471.0
    assert "sum of 4 classes" in source


def test_freshest_share_count_no_source_hard_fails():
    with pytest.raises(FetchError, match=r"--market-cap"):
        fetch._freshest_share_count(
            "TST", [(fetch.COVER_SHARES_TAG, None)], [], None, date(2026, 6, 30)
        )


# --- Alpha Vantage SHARES_OUTSTANDING witness --------------------------------


def _shares(rows=None, symbol="KO", status="success"):
    # Real shape from SHARES_OUTSTANDING (KO, observed 2026-12-11): rows newest
    # first, counts as strings, basic and diluted per quarter-end date.
    if rows is None:
        rows = [
            ("2026-09-30", "4314000000", "4314000000"),
            ("2026-06-30", "4313000000", "4313000000"),
            ("2025-03-28", "4313000000", "4302000000"),
        ]
    return {
        "symbol": symbol,
        "status": status,
        "data": [
            {"date": d, "shares_outstanding_diluted": dil, "shares_outstanding_basic": basic}
            for d, dil, basic in rows
        ],
    }


def test_witness_records_av_share_count_priced_at_the_same_close(monkeypatch):
    monkeypatch.setattr(fetch, "_av_shares_json", lambda t, k: _shares())
    check = fetch._av_shares_witness("KO", 97.05, 4.2e11, FAKE_KEY)
    assert set(check) == {"derived", "reference", "reference_source", "deviation_pct"}
    assert check["derived"] == 4.2e11
    # 97.05 x 4,314,000,000 basic shares (latest row, 2026-09-30).
    assert check["reference"] == pytest.approx(418_673_700_000.0)
    assert check["deviation_pct"] == pytest.approx(0.31679, rel=1e-3)
    assert "SHARES_OUTSTANDING" in check["reference_source"]
    assert "2026-09-30" in check["reference_source"]


BASIC = r"shares_outstanding_basic"


def _boom(t, k):
    raise OSError(f"HTTP Error 500 for https://x/query?apikey={k}")


@pytest.mark.parametrize(
    "seam, match",
    [
        (lambda t, k: {"Information": RATE_LIMIT}, r"25 requests per day"),
        (lambda t, k: {}, r"no share count"),
        (lambda t, k: _shares(rows=[]), r"no share count"),
        (lambda t, k: _shares(status="error"), r"no share count"),
        (lambda t, k: _shares(rows=[("2026-09-30", "4314000000", "None")]), BASIC),
        (lambda t, k: _shares(rows=[("2026-09-30", "4314000000", "0")]), BASIC),
        (lambda t, k: _shares(rows=[("Q3", "4314000000", "4314000000")]), r"date"),
        (lambda t, k: _shares(symbol="KOF"), r"'KOF'"),
        (_boom, r"OSError"),
    ],
    ids=["rate-limit", "empty-body", "no-rows", "status", "basic-none", "basic-zero",
         "bad-date", "symbol", "http-error"],
)
def test_witness_unavailable_hard_fails_and_names_override(monkeypatch, seam, match):
    # #134: the key is required anyway, so an unreachable witness is no longer
    # a WARN — the derived cap never stands uncorroborated.
    monkeypatch.setattr(fetch, "_av_shares_json", seam)
    with pytest.raises(FetchError, match=match) as exc:
        fetch._av_shares_witness("KO", 97.05, 4.2e11, FAKE_KEY)
    assert "--market-cap" in str(exc.value)
    assert FAKE_KEY not in str(exc.value)


# --- witness gate -----------------------------------------------------


def test_witness_gate_hard_fails_past_tolerance():
    check = {
        "derived": 6.891e10,
        "reference": 4.986e11,
        "reference_source": "alphavantage:SHARES_OUTSTANDING.shares_outstanding_basic@...",
        "deviation_pct": -86.2,
    }
    with pytest.raises(FetchError, match=r"-86\.2%.*--market-cap"):
        fetch._gate_market_cap_witness("MA", 6.891e10, "derived:alphavantage...", check)


def test_witness_gate_passes_within_tolerance():
    check = {
        "derived": 3.6e11,
        "reference": 3.5e11,
        "reference_source": "alphavantage:SHARES_OUTSTANDING.shares_outstanding_basic@...",
        "deviation_pct": 2.9,
    }
    fetch._gate_market_cap_witness("KO", 3.6e11, "derived:alphavantage...", check)
