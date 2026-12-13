"""Smith rubric v1 (owner-signed 2026-12-13, #147 resolution) on synthetic
snapshots: the §H fixtures plus every scored branch, tested through
`diagnose` — the scorer's only public seam.

Every number here is a worked example from the signed text, not recomputed
the way the code does it.
"""

import pytest

from whale_engine.errors import MissingDataError
from whale_engine.scorers import WHALES, get_diagnose
from whale_engine.scorers.smith import diagnose

CYCLICAL_LINE = (
    "Smith also avoids highly cyclical and fast-changing-technology industries; "
    "this engine does not test that beyond the operating-loss gate."
)

# ---------------------------------------------------------------------------
# synthetic snapshot (post-#145 shape: operating_cash_flow + interest_expense)


def _flows(*, operating_income=300.0, net_income=200.0, revenue=1000.0,
           gross_profit=600.0, capex=-50.0, ocf=250.0, interest=20.0):
    return {
        "operating_income": operating_income,
        "net_income": net_income,
        "revenue": revenue,
        "gross_profit": gross_profit,
        "capital_expenditure": capex,
        "operating_cash_flow": ocf,
        "interest_expense": interest,
        "depreciation_and_amortization": 10.0,
    }


def _balance(*, equity=600.0, total_liabilities=600.0, current_liabilities=200.0):
    return {
        "shareholders_equity": equity,
        "total_liabilities": total_liabilities,
        "current_liabilities": current_liabilities,
        "total_assets": (None if equity is None or total_liabilities is None
                         else equity + total_liabilities),
        "current_assets": 400.0,
        "cash_and_equivalents": 100.0,
        "outstanding_shares": 1000.0,
        "short_term_debt": 50.0,
        "long_term_debt": 150.0,
    }


def _tags(ttm: dict, balance: dict, start: str, end: str,
          interest_tag: str = "InterestExpense") -> dict:
    tags = {}
    for field, value in ttm.items():
        if value is None:
            if field in ("operating_cash_flow", "interest_expense"):
                tags[f"{field}_missing"] = "absent: no test duration filed"
            continue
        concept = {
            "operating_cash_flow": "NetCashProvidedByUsedInOperatingActivities",
            "interest_expense": interest_tag,
        }.get(field, "Test")
        tags[field] = f"{concept}@{start}..{end}"
    for field, value in balance.items():
        if value is not None:
            tags[field] = f"Test@{end}"
    return tags


def _period(end, start, flows=None, balance=None, interest_tag="InterestExpense"):
    ttm = _flows(**(flows or {}))
    bal = _balance(**(balance or {}))
    return {
        "as_of_quarter": end,
        "period_end": end,
        "ttm": ttm,
        "balance": bal,
        "tags_used": _tags(ttm, bal, start, end, interest_tag),
    }


def _snapshot(*, market_cap=4000.0, sic=2080, years=10, annual=None,
              interest_tag="InterestExpense", stale=(), **latest):
    """One quarterly TTM period + `years` fiscal years.

    Defaults: capital employed 600 + 600 - 200 = 1000; ROCE 300/1000 = 30%
    (+3); every year 30% (10/10, +3); cash conversion (250 - 50)/200 = 1.00
    (+3); interest cover 300/20 = 15.00x (+3) -> 12/12 bullish; FCF yield
    200/4000 = 5.00% clears the 3.00% bar; no operating loss on file.
    `annual` maps a year index (0 = latest) to `_period` kwargs.
    """
    flows = {k: latest.pop(k) for k in list(latest) if k in _flows.__kwdefaults__}
    balance = {k: latest.pop(k) for k in list(latest) if k in _balance.__kwdefaults__}
    assert not latest, f"unknown fixture kwargs {latest}"
    annual = annual or {}
    snap = {
        "schema_version": 2,
        "ticker": "SYN",
        "fetched_at": "2026-08-01",
        "market_cap": market_cap,
        "market_cap_source": "test",
        "source": {"fundamentals": "test", "market_data": "test"},
        "periods": [_period("2026-06-30", "2025-07-01", flows, balance, interest_tag)],
        "annual_periods": [
            _period(f"{2025 - i}-12-31", f"{2025 - i}-01-01",
                    **{"interest_tag": interest_tag, **annual.get(i, {})})
            for i in range(years)
        ],
    }
    for field in stale:  # TTM window 273 days before the 2026-06-30 period end
        snap["periods"][0]["tags_used"][f"{field}_warning"] = (
            "TTM window ends 2025-09-30, stitched from older quarters")
    if sic is not None:
        snap["sic"] = sic
        snap["sic_description"] = "test"
    return snap


# ---------------------------------------------------------------------------
# tracer: registry + a clean diagnosis


def test_smith_is_a_registered_scorer():
    assert "smith" in WHALES
    assert get_diagnose("smith") is diagnose


def test_clean_snapshot_scores_twelve_of_twelve_bullish():
    result = diagnose(_snapshot())
    assert result["ticker"] == "SYN"
    assert result["rubric_version"] == 1
    assert result["score"] == {"total": 12, "max": 12, "max_possible": 12, "pct": 1.0}
    assert result["signal"] == "bullish"
    assert result["confidence"] == 100
    assert {k: p["score"] for k, p in result["dimensions"].items()} == {
        "roce_now": 3, "roce_consistency": 3, "cash_conversion": 3, "interest_cover": 3,
    }


# ---------------------------------------------------------------------------
# B.1 ROCE now (FT2013 form): tiers >= 25% / 15% / 10%, rounded to 4 dp

ROCE_PINNED = (
    "pre-tax, includes cash and goodwill; will not match Fundsmith's "
    "Bloomberg-defined figures; uses reported operating income, not Smith's "
    "'cash operating profit'"
)


@pytest.mark.parametrize("oi,points", [
    (250.0, 3),     # 25.00%
    (249.9, 2),     # 24.99%
    (150.0, 2),
    (149.94, 1),    # 0.14994 -> 0.1499
    (100.0, 1),
    (99.9, 0),
])
def test_roce_now_tiers(oi, points):
    result = diagnose(_snapshot(operating_income=oi))
    assert result["dimensions"]["roce_now"]["score"] == points


def test_roce_now_is_compared_after_rounding_to_four_dp():
    """0.149996 rounds to 0.1500: the rounded value is what is compared."""
    result = diagnose(_snapshot(operating_income=149.996))
    assert result["metrics"]["roce_now"] == 0.15
    assert result["dimensions"]["roce_now"]["score"] == 2


def test_roce_now_carries_the_pinned_definition_line():
    result = diagnose(_snapshot())
    assert ROCE_PINNED in " ".join(result["dimensions"]["roce_now"]["details"])
    assert result["metrics"]["capital_employed"] == 1000.0
    assert "30.00%" in result["dimensions"]["roce_now"]["details"][0]


def test_roce_now_zero_operating_income_scores_zero_with_detail():
    result = diagnose(_snapshot(operating_income=0.0))
    part = result["dimensions"]["roce_now"]
    assert part["score"] == 0
    assert any("operating income" in d.lower() and "<= 0" in d for d in part["details"])


def test_roce_now_nonpositive_capital_employed_scores_zero_with_detail():
    """Equity -500 + liabilities 600 - current 200 = -100 <= 0."""
    result = diagnose(_snapshot(equity=-500.0, total_liabilities=600.0))
    part = result["dimensions"]["roce_now"]
    assert part["score"] == 0
    assert result["metrics"]["roce_now"] is None
    assert any("capital employed" in d.lower() and "<= 0" in d for d in part["details"])


def test_negative_equity_scores_roce_as_computed_and_flags_it():
    """Equity -100 + liabilities 1300 - current 200 = 1000: ROCE 30% (+3),
    flagged negative_equity, pinned line, roce_now marked affected."""
    result = diagnose(_snapshot(equity=-100.0, total_liabilities=1300.0))
    assert result["dimensions"]["roce_now"]["score"] == 3
    assert result["metrics"]["negative_equity"] is True
    assert any(f.startswith("negative_equity: ") for f in result["flags"])
    assert "roce_now" in result["data_quality"]["dimensions_affected"]


# ---------------------------------------------------------------------------
# B.2 ROCE consistency: countable years of annual_periods[:10] with ROCE >= 15%

FAIL = {"flows": {"operating_income": 100.0}}  # 10% on capital employed 1000


def _failing(*idx, how=FAIL):
    return {i: how for i in idx}


@pytest.mark.parametrize("failed_years,points", [
    ((), 3),
    ((0, 1), 3),             # 8/10: exactly on the 80% line (PG)
    ((0, 1, 2), 2),          # 7/10
    ((0, 1, 2, 3), 2),       # 6/10
    ((0, 1, 2, 3, 4), 1),    # 5/10 (KO)
    ((0, 1, 2, 3, 4, 5), 1), # 4/10
    ((0, 1, 2, 3, 4, 5, 6), 0),
])
def test_roce_consistency_integer_tiers(failed_years, points):
    result = diagnose(_snapshot(annual=_failing(*failed_years)))
    assert result["dimensions"]["roce_consistency"]["score"] == points


def test_loss_year_and_nonpositive_capital_year_count_as_failed_years():
    """Year 0 OI <= 0, year 1 capital employed <= 0 (equity -500 + 600 - 200):
    both counted and failed -> 8/10, still on the 3-point line."""
    annual = {
        0: {"flows": {"operating_income": 0.0}},
        1: {"balance": {"equity": -500.0}},
    }
    result = diagnose(_snapshot(annual=annual))
    part = result["dimensions"]["roce_consistency"]
    assert part["score"] == 3
    assert any("8 of 10" in d for d in part["details"])


def test_negative_equity_year_counts_by_its_roce():
    """Equity -100 + 1300 - 200 = 1000 -> 30%: a pass, not a failure."""
    annual = {i: {"balance": {"equity": -100.0, "total_liabilities": 1300.0}}
              for i in range(3)}
    result = diagnose(_snapshot(annual=annual))
    assert any("10 of 10" in d for d in result["dimensions"]["roce_consistency"]["details"])


def test_years_with_blank_inputs_drop_out_of_the_count():
    """One blank year, one failed: 8 passes of 9 countable -> 80 >= 72 -> 3."""
    annual = {0: {"balance": {"current_liabilities": None}}, 1: FAIL}
    result = diagnose(_snapshot(annual=annual))
    part = result["dimensions"]["roce_consistency"]
    assert part["score"] == 3
    assert any("8 of 9" in d for d in part["details"])


def test_only_the_latest_ten_fiscal_years_count():
    """An eleventh, failing year sits outside annual_periods[:10]."""
    result = diagnose(_snapshot(years=11, annual=_failing(10)))
    assert any("10 of 10" in d for d in result["dimensions"]["roce_consistency"]["details"])


def test_record_too_short_scores_zero():
    """§H: fewer than 5 fiscal years on the snapshot -> 0, not excluded."""
    result = diagnose(_snapshot(years=4))
    part = result["dimensions"]["roce_consistency"]
    assert part["score"] == 0
    assert not part.get("excluded")
    assert any("record too short" in d for d in part["details"])
    assert result["score"]["max"] == 12


def test_consistency_excluded_when_fewer_than_five_countable():
    """§H: 6 years on file, 2 blank -> 4 countable: excluded, effective max 9."""
    annual = {0: {"flows": {"operating_income": None}},
              1: {"balance": {"total_liabilities": None}}}
    result = diagnose(_snapshot(years=6, annual=annual))
    part = result["dimensions"]["roce_consistency"]
    assert part["excluded"] is True
    assert part["score"] == 0
    assert result["score"]["max"] == 9
    assert result["score"]["max_possible"] == 12
    assert result["score"]["total"] == 9
    assert "roce_consistency" in result["data_quality"]["dimensions_affected"]


# ---------------------------------------------------------------------------
# B.3 cash conversion = (OCF - |capex|) / net income, 2 dp

CASH_PINNED = "free cash counts all capex — no growth-capex add-back"


def _conversion(ratio):
    """OCF that lands (OCF - 50) / 200 on `ratio`."""
    return {"ocf": ratio * 200.0 + 50.0}


@pytest.mark.parametrize("ratio,points", [
    (0.90, 3), (0.8951, 3), (0.89, 2), (0.70, 2), (0.69, 1),
    (0.50, 1), (0.49, 0), (-0.25, 0), (2.00, 3), (2.004, 3),
])
def test_cash_conversion_tiers_after_rounding_to_two_dp(ratio, points):
    result = diagnose(_snapshot(**_conversion(ratio)))
    assert result["dimensions"]["cash_conversion"]["score"] == points


def test_cash_conversion_counts_all_capex_with_pinned_line():
    """capex is stored negative; its magnitude comes off OCF either way."""
    result = diagnose(_snapshot(ocf=250.0, capex=-50.0))
    assert result["metrics"]["free_cash_flow"] == 200.0
    assert result["metrics"]["cash_conversion"] == 1.0
    assert CASH_PINNED in " ".join(result["dimensions"]["cash_conversion"]["details"])


def test_small_profit_base_scores_two_with_flag():
    """GM shape: ratio > 2.00 is checked first -> 2 points, flagged."""
    result = diagnose(_snapshot(**_conversion(3.56)))
    assert result["dimensions"]["cash_conversion"]["score"] == 2
    assert result["metrics"]["cash_conversion"] == 3.56
    assert any(f.startswith("small_profit_base: ") for f in result["flags"])
    assert "cash_conversion" not in result["data_quality"]["dimensions_affected"]


def test_nonpositive_net_income_scores_zero_with_detail():
    result = diagnose(_snapshot(net_income=-10.0))
    part = result["dimensions"]["cash_conversion"]
    assert part["score"] == 0
    assert not part.get("excluded")
    assert any("Net income" in d and "<= 0" in d for d in part["details"])


@pytest.mark.parametrize("kw,why", [
    ({"ocf": None}, "operating_cash_flow"),
    ({"capex": None}, "capital_expenditure"),
    ({"net_income": None}, "net_income"),
    ({"stale": ("net_income",)}, "net_income"),
    ({"stale": ("capital_expenditure",)}, "capital_expenditure"),
])
def test_cash_conversion_excluded_on_missing_or_stale_input(kw, why):
    """§H cash conversion excluded: effective max 9, the part costs 5."""
    result = diagnose(_snapshot(**kw))
    part = result["dimensions"]["cash_conversion"]
    assert part["excluded"] is True
    assert part["score"] == 0
    assert result["score"]["max"] == 9
    assert any(why in d for d in part["details"])
    assert "cash_conversion" in result["data_quality"]["dimensions_affected"]


# ---------------------------------------------------------------------------
# B.4 interest cover = TTM operating income / interest expense, 2 dp


@pytest.mark.parametrize("interest,points", [
    (37.5, 3),    # 8.00x
    (37.6, 2),    # 7.98x
    (75.0, 2),    # 4.00x
    (75.1, 1),    # 3.99x
    (150.0, 1),   # 2.00x
    (151.0, 0),   # 1.99x
])
def test_interest_cover_tiers(interest, points):
    result = diagnose(_snapshot(interest=interest))
    assert result["dimensions"]["interest_cover"]["score"] == points


def test_interest_cover_nonpositive_operating_income_scores_zero():
    result = diagnose(_snapshot(operating_income=-10.0))
    part = result["dimensions"]["interest_cover"]
    assert part["score"] == 0
    assert not part.get("excluded")


def test_interest_cover_excluded_when_interest_is_none_with_its_reason():
    """AAPL/LULU/GM shape. Never 'no debt': the debt fields are not read."""
    result = diagnose(_snapshot(interest=None))
    part = result["dimensions"]["interest_cover"]
    assert part["excluded"] is True
    assert any("absent: no test duration filed" in d for d in part["details"])
    assert result["score"]["max"] == 9
    assert result["metrics"]["interest_expense_tag"] is None


@pytest.mark.parametrize("interest", [0.0, -5.0])
def test_interest_cover_excluded_and_flagged_when_interest_nonpositive(interest):
    """§H interest <= 0."""
    result = diagnose(_snapshot(interest=interest))
    assert result["dimensions"]["interest_cover"]["excluded"] is True
    assert any(f.startswith("interest_expense_nonpositive: ") for f in result["flags"])
    assert "interest_cover" in result["data_quality"]["dimensions_affected"]


def test_interest_expense_tag_is_emitted():
    result = diagnose(_snapshot())
    assert result["metrics"]["interest_expense_tag"] == "InterestExpense@2025-07-01..2026-06-30"
    assert not any("financing arm" in d for d in result["dimensions"]["interest_cover"]["details"])


def test_nonoperating_interest_tag_carries_the_financing_arm_line():
    """F shape: the newer tag can leave a financing arm's interest outside."""
    result = diagnose(_snapshot(interest_tag="InterestExpenseNonoperating"))
    details = result["dimensions"]["interest_cover"]["details"]
    assert any("InterestExpenseNonoperating" in d and "financing arm" in d for d in details)


def test_nonoperating_line_also_reads_a_stitched_provenance():
    snap = _snapshot()
    snap["periods"][0]["tags_used"]["interest_expense"] = (
        "derived:InterestExpenseNonoperating@FY2025-01-01..2025-12-31"
        "+YTD2026-01-01..2026-06-30-YTD2025-01-01..2025-06-30")
    details = diagnose(snap)["dimensions"]["interest_cover"]["details"]
    assert any("financing arm" in d for d in details)


# ---------------------------------------------------------------------------
# A. order of checks: every stop is a MissingDataError with its reason

SIC_REASON = (
    "SIC {code} is in 6000–6799 (financial and real-estate classifications): "
    "outside this rubric. Smith names banks, lenders and real estate as "
    "businesses that need leverage; the SIC range is the engine's proxy for that."
)
PRE_FIELD_REASON = (
    "snapshot predates the operating_cash_flow/interest_expense fields; "
    "refetch before diagnosing"
)


@pytest.mark.parametrize("sic", [6000, 6021, 6199, 6500, 6798, 6799])
def test_a1_financial_and_real_estate_sic_walks_away(sic):
    """Whole 6000–6799 range, miners in 6199 included (owner-confirmed)."""
    with pytest.raises(MissingDataError) as e:
        diagnose(_snapshot(sic=sic))
    assert str(e.value) == "SYN: " + SIC_REASON.format(code=sic)


@pytest.mark.parametrize("sic", [5999, 6800])
def test_a1_sic_outside_the_range_is_scored(sic):
    assert diagnose(_snapshot(sic=sic))["signal"] == "bullish"


def test_a1_missing_sic_is_a_pinned_line_at_no_confidence_cost():
    """§H missing SIC."""
    result = diagnose(_snapshot(sic=None))
    assert any(f.startswith("sic_unavailable: ") for f in result["flags"])
    assert result["confidence"] == 100
    assert result["data_quality"]["dimensions_affected"] == []


def _drop_key(snap, field):
    for p in snap["periods"]:
        del p["ttm"][field]
    return snap


@pytest.mark.parametrize("field", ["operating_cash_flow", "interest_expense"])
def test_a2_pre_field_snapshot_stops_with_refetch(field):
    with pytest.raises(MissingDataError) as e:
        diagnose(_drop_key(_snapshot(), field))
    assert str(e.value) == "SYN: " + PRE_FIELD_REASON


def test_a1_runs_before_a2():
    with pytest.raises(MissingDataError, match="6021"):
        diagnose(_drop_key(_snapshot(sic=6021), "interest_expense"))


def test_a2_key_present_with_none_is_not_a_stop():
    assert diagnose(_snapshot(interest=None))["score"]["max"] == 9


def test_a3_validation_error_stops():
    """§H validation ERROR: a negative revenue breaks the sign convention."""
    with pytest.raises(MissingDataError, match=r"^SYN: validation failed -- sign-convention"):
        diagnose(_snapshot(revenue=-1.0))


def test_a2_runs_before_a3():
    with pytest.raises(MissingDataError, match="refetch"):
        diagnose(_drop_key(_snapshot(revenue=-1.0), "operating_cash_flow"))


def test_a4_operating_income_none_stops():
    with pytest.raises(MissingDataError, match="operating_income"):
        diagnose(_snapshot(operating_income=None))


def test_a4_stale_operating_income_stops():
    """JNJ shape: a stale TTM operating income cannot be scored around."""
    with pytest.raises(MissingDataError, match="operating_income.*stale"):
        diagnose(_snapshot(stale=("operating_income",)))


def test_a3_runs_before_a4():
    with pytest.raises(MissingDataError, match="validation failed"):
        diagnose(_snapshot(revenue=-1.0, operating_income=None))


@pytest.mark.parametrize("kw,field", [
    ({"equity": None}, "shareholders_equity"),
    ({"total_liabilities": None}, "total_liabilities"),
    ({"current_liabilities": None}, "current_liabilities"),
    ({"market_cap": None}, "market_cap"),
])
def test_a5_mandatory_inputs_stop(kw, field):
    with pytest.raises(MissingDataError, match=field):
        diagnose(_snapshot(**kw))


def test_a4_runs_before_a5():
    with pytest.raises(MissingDataError) as e:
        diagnose(_snapshot(operating_income=None, current_liabilities=None))
    assert "current_liabilities" not in str(e.value)


def test_a6_floor_stops_naming_the_excluded_parts():
    """§H floor stop: cash conversion and interest cover both excluded ->
    2 of 4 scorable."""
    with pytest.raises(MissingDataError) as e:
        diagnose(_snapshot(ocf=None, interest=None))
    msg = str(e.value)
    assert "2 of 4" in msg
    assert "cash_conversion" in msg and "interest_cover" in msg
    assert "roce_now" not in msg


# ---------------------------------------------------------------------------
# C. signal and gates

FCF_CAP = ("Capped at neutral: free-cash-flow yield {y} is below the 3.00% bar "
           "(an engine constant, not Smith's number).")
FCF_NONE_CAP = "Capped at neutral: free-cash-flow yield could not be computed ({r})."
LOSS_CAP = "Capped at neutral: operating loss in fiscal year(s) {years} within the last 10."


def _signal(**kw):
    return diagnose(_snapshot(**kw))["signal"]


def test_signal_thresholds_on_the_effective_max():
    """3+3+3+0 = 9/12 = 75% bullish; 3+3+1+1 = 8/12 neutral; 1+0+1+2 = 4/12
    neutral (bearish case below)."""
    assert _signal(interest=151.0) == "bullish"
    r = diagnose(_snapshot(**_conversion(0.69), interest=75.1))
    assert r["score"]["total"] == 8 and r["signal"] == "neutral"
    r = diagnose(_snapshot(operating_income=100.0, **_conversion(0.69),
                           annual=_failing(*range(10))))
    assert r["score"]["total"] == 4 and r["signal"] == "neutral"


def test_bearish_at_or_below_thirty_percent():
    """ROCE 10%..: OI 100 -> ROCE 1, cover 100/20 = 5x -> 2; conversion 0;
    every year fails (0) -> 3/12 = 25% bearish."""
    r = diagnose(_snapshot(operating_income=100.0, **_conversion(0.49),
                           annual=_failing(*range(10))))
    assert r["score"]["total"] == 3
    assert r["signal"] == "bearish"


def test_fcf_yield_on_the_bar_passes():
    """NVDA shape: 200 / 6666.67 = 0.03 at 4 dp -> passes, bullish."""
    r = diagnose(_snapshot(market_cap=6666.67))
    assert r["gates"]["fcf_yield"] == 0.03
    assert r["signal"] == "bullish"
    assert r["gates"]["fcf_yield_gate"] == {"tripped": False, "binding": False}


def test_fcf_yield_below_the_bar_caps_bullish_with_pinned_line():
    """MSFT shape: 200 / 6690 = 0.0299 -> capped."""
    r = diagnose(_snapshot(market_cap=6690.0))
    assert r["signal"] == "neutral"
    assert r["gates"]["fcf_yield"] == 0.0299
    assert r["gates"]["fcf_yield_gate"] == {"tripped": True, "binding": True}
    assert FCF_CAP.format(y="2.99%") in r["gates"]["details"]


def test_yield_none_caps_with_its_reason():
    """§H yield-None cap: OCF None excludes cash conversion (9/9 bullish
    score) and leaves no yield -> capped, reason named."""
    r = diagnose(_snapshot(ocf=None))
    assert r["score"]["total"] == 9 and r["score"]["max"] == 9
    assert r["signal"] == "neutral"
    assert r["gates"]["fcf_yield"] is None
    assert FCF_NONE_CAP.format(
        r="operating_cash_flow missing (absent: no test duration filed)"
    ) in r["gates"]["details"]


def test_stale_capex_leaves_no_yield():
    r = diagnose(_snapshot(stale=("capital_expenditure",)))
    assert r["gates"]["fcf_yield"] is None
    assert r["gates"]["fcf_yield_gate"]["tripped"] is True


def test_loss_gate_binding_caps_bullish():
    """§H loss gate binding: one loss year of ten still passes 9/10
    consistency (12/12) but caps at neutral."""
    r = diagnose(_snapshot(annual={3: {"flows": {"operating_income": -10.0}}}))
    assert r["score"]["total"] == 12
    assert r["signal"] == "neutral"
    assert r["gates"]["loss_years"] == ["2022-12-31"]
    assert r["gates"]["loss_gate"] == {"tripped": True, "binding": True}
    assert LOSS_CAP.format(years="2022-12-31") in r["gates"]["details"]


def test_zero_operating_income_year_is_not_a_loss():
    r = diagnose(_snapshot(annual={3: {"flows": {"operating_income": 0.0}}}))
    assert r["gates"]["loss_years"] == []
    assert r["signal"] == "bullish"


def test_both_gates_binding_list_fcf_first():
    """§H both gates binding together, in order."""
    r = diagnose(_snapshot(market_cap=6690.0, annual={
        2: {"flows": {"operating_income": -1.0}},
        5: {"flows": {"operating_income": -2.0}},
    }))
    caps = [d for d in r["gates"]["details"] if d.startswith("Capped at neutral")]
    assert caps == [
        FCF_CAP.format(y="2.99%"),
        LOSS_CAP.format(years="2023-12-31, 2020-12-31"),
    ]


def test_gates_trip_without_binding_below_the_bullish_bar():
    """MU shape: the loss gate trips on a neutral score; no cap line."""
    r = diagnose(_snapshot(**_conversion(0.69), interest=75.1,
                           annual={1: {"flows": {"operating_income": -5.0}}}))
    assert r["signal"] == "neutral"
    assert r["gates"]["loss_gate"] == {"tripped": True, "binding": False}
    assert not any(d.startswith("Capped") for d in r["gates"]["details"])


def test_gates_never_push_to_bearish():
    r = diagnose(_snapshot(operating_income=100.0, **_conversion(0.49),
                           market_cap=1e6, annual=_failing(*range(10))))
    assert r["signal"] == "bearish"  # bearish by score, not by gate
    r = diagnose(_snapshot(**_conversion(0.69), interest=75.1, market_cap=1e6))
    assert r["signal"] == "neutral"


def test_loss_gate_blank_years_pinned_line_no_cap():
    """A blank year cannot be checked: pinned line, loss_gate affected, no cap."""
    r = diagnose(_snapshot(annual={4: {"flows": {"operating_income": None}}}))
    assert r["signal"] == "bullish"
    assert r["gates"]["blank_years"] == ["2021-12-31"]
    assert ("1 of the last 10 fiscal years have no operating income on file; "
            "the loss gate could not check them") in r["gates"]["details"]
    assert r["data_quality"]["dimensions_affected"] == ["loss_gate"]


def test_every_diagnosis_carries_the_cyclical_line_and_gates_block():
    r = diagnose(_snapshot())
    assert r["gates"]["details"] == [CYCLICAL_LINE]
    assert r["gates"]["fcf_yield_bar"] == 0.03
    assert r["gates"]["fcf_yield"] == 0.05
    assert r["gates"]["loss_years"] == [] and r["gates"]["blank_years"] == []
    assert r["gates"]["loss_gate"] == {"tripped": False, "binding": False}


# ---------------------------------------------------------------------------
# D/E. confidence: distance rule, -5 per distinct affected item, floor 50

STITCHED = "Some quarters were derived from YTD or annual facts."


def test_confidence_distance_rule_and_capped_signal_measure_the_same():
    """pct 1.0 -> 100; 9/12 = 0.75 -> round(50 + 50 x 0.05/0.30) = 58;
    a capped 12/12 measures like an uncapped one."""
    assert diagnose(_snapshot())["confidence"] == 100
    assert diagnose(_snapshot(interest=151.0))["confidence"] == 58
    assert diagnose(_snapshot(market_cap=6690.0))["confidence"] == 100


def test_ttm_stitched_is_exempt_but_keeps_its_items():
    snap = _snapshot()
    snap["periods"][0]["tags_used"]["net_income_warning"] = STITCHED
    r = diagnose(snap)
    stitched = [w for w in r["data_quality"]["warnings"] if w["code"] == "ttm_stitched"]
    assert stitched[0]["dimensions_affected"] == ["cash_conversion"]
    assert r["confidence"] == 100
    assert r["data_quality"]["confidence_penalty"] == 0


def test_an_item_is_counted_once():
    """Stale net income: a ttm_stale_window WARN on cash_conversion AND the
    part excluded -> one item, -5. 9/9 bullish base 100 -> 95."""
    r = diagnose(_snapshot(stale=("net_income",)))
    assert r["data_quality"]["dimensions_affected"] == ["cash_conversion"]
    assert r["data_quality"]["confidence_penalty"] == 5
    assert r["confidence"] == 95


def test_operating_income_warn_maps_to_four_items():
    """Table E row: an escalated WARN on operating_income outside the latest
    window (stale_leg_dropped) touches roce_now, roce_consistency,
    interest_cover and loss_gate."""
    snap = _snapshot()
    snap["annual_periods"][2]["tags_used"]["operating_income_dropped"] = "stale leg"
    r = diagnose(snap)
    assert r["data_quality"]["dimensions_affected"] == [
        "interest_cover", "loss_gate", "roce_consistency", "roce_now"]
    assert r["confidence"] == 80


@pytest.mark.parametrize("field", ["revenue", "gross_profit"])
def test_context_fields_cost_nothing(field):
    snap = _snapshot()
    snap["annual_periods"][2]["tags_used"][f"{field}_dropped"] = "stale leg"
    assert diagnose(snap)["confidence"] == 100


def test_unmapped_warn_costs_nothing():
    """debt_unresolved: Smith never reads the debt fields."""
    snap = _snapshot()
    for p in snap["periods"] + snap["annual_periods"]:
        p["balance"]["short_term_debt"] = p["balance"]["long_term_debt"] = None
        del p["tags_used"]["short_term_debt"], p["tags_used"]["long_term_debt"]
    r = diagnose(snap)
    assert "debt_unresolved" in [w["code"] for w in r["data_quality"]["warnings"]]
    assert r["confidence"] == 100


def test_fundamentals_stale_vs_price_affects_the_fcf_gate():
    snap = _snapshot()
    snap["fetched_at"] = "2026-12-01"  # 154 days after the 2026-06-30 period end
    r = diagnose(snap)
    assert r["data_quality"]["dimensions_affected"] == ["fcf_yield_gate"]
    assert r["confidence"] == 95


def test_penalty_floors_at_fifty():
    """9/12 base 58 - negative equity 5 = 53; add a stale net income (cash
    conversion excluded: 6/9, base 56) - 10 -> floor 50."""
    r = diagnose(_snapshot(interest=151.0, equity=-100.0, total_liabilities=1300.0))
    assert r["confidence"] == 53
    r = diagnose(_snapshot(interest=151.0, equity=-100.0, total_liabilities=1300.0,
                           stale=("net_income",)))
    assert r["confidence"] == 50


# ---------------------------------------------------------------------------
# restatement (8-K Item 4.02): Greenblatt's exclusions


def _restated(snap, *years):
    snap["validation"] = {
        "checks_run": ["restatement_402"],
        "findings": [{
            "severity": "WARN", "code": "restatement_402",
            "message": "8-K Item 4.02 non-reliance",
            "context": {"affected_period_ends": list(years)},
        }],
    }
    return snap


def test_restatement_years_drop_out_and_cost_all_six_items():
    """2024 and 2023 excluded: consistency 8 of 8 (3), both years blank for
    the loss gate; restatement_402 touches all six items -> 100 - 30 = 70."""
    r = diagnose(_restated(_snapshot(), "2024-12-31", "2023-12-31"))
    assert any("8 of 8" in d for d in r["dimensions"]["roce_consistency"]["details"])
    assert r["gates"]["blank_years"] == ["2024-12-31", "2023-12-31"]
    assert any(f.startswith("restatement: ") for f in r["flags"])
    assert len(r["data_quality"]["dimensions_affected"]) == 6
    assert r["confidence"] == 70


def test_restatement_loss_year_is_blank_not_a_loss():
    snap = _snapshot(annual={1: {"flows": {"operating_income": -10.0}}})
    r = diagnose(_restated(snap, "2024-12-31"))
    assert r["gates"]["loss_years"] == []
    assert r["signal"] == "bullish"


def test_restatement_drops_quarterly_windows_on_or_before_the_cutoff():
    """A restated fiscal year ending on the latest window leaves nothing to
    score: a stop, never a silent read of a non-reliance period."""
    with pytest.raises(MissingDataError, match="no quarterly periods left"):
        diagnose(_restated(_snapshot(), "2026-06-30"))


# ---------------------------------------------------------------------------
# E. context lines (unscored) and provenance


def test_context_lines_show_gross_and_operating_margin():
    r = diagnose(_snapshot())
    assert r["context"]["gross_margin"] == 0.6
    assert r["context"]["operating_margin"] == 0.3
    assert r["context"]["details"] == [
        "Gross margin 60.00% (context only, unscored)",
        "Operating margin 30.00% (context only, unscored)",
    ]


def test_gross_margin_line_only_when_filed():
    r = diagnose(_snapshot(gross_profit=None))
    assert r["context"]["gross_margin"] is None
    assert not any(d.startswith("Gross margin") for d in r["context"]["details"])


def test_stale_context_field_suppresses_its_line_with_the_reason():
    """§H suppressed stale context line."""
    r = diagnose(_snapshot(stale=("gross_profit",)))
    assert r["context"]["gross_margin"] is None
    assert r["context"]["details"][0].startswith("Gross margin not shown: gross_profit TTM")
    assert r["context"]["details"][1] == "Operating margin 30.00% (context only, unscored)"
    r = diagnose(_snapshot(stale=("revenue",)))
    assert r["context"]["gross_margin"] is None and r["context"]["operating_margin"] is None
    assert all("not shown: revenue TTM" in d for d in r["context"]["details"])


def test_provenance_and_insider_pass_through():
    snap = _snapshot()
    snap["insider_activity"] = {"window_days": 180}
    r = diagnose(snap)
    assert r["provenance"] == {
        "snapshot_fetched_at": "2026-08-01",
        "market_cap_source": "test",
        "source": {"fundamentals": "test", "market_data": "test"},
        "sic": 2080,
        "quarterly_period": "2026-06-30",
    }
    assert r["insider_activity"] == {"window_days": 180}
    assert r["metrics"]["market_cap"] == 4000.0


@pytest.mark.parametrize("cap", [0.0, -1.0])
def test_a5_nonpositive_market_cap_is_invalid_input(cap):
    """Shares absent -> validation cannot bound the cap; the scorer must
    still refuse rather than divide by it."""
    snap = _snapshot(market_cap=cap)
    for p in snap["periods"] + snap["annual_periods"]:
        p["balance"]["outstanding_shares"] = None
        del p["tags_used"]["outstanding_shares"]
    with pytest.raises(MissingDataError, match="market_cap"):
        diagnose(snap)


def test_cash_conversion_exclusion_names_every_missing_input():
    part = diagnose(_snapshot(ocf=None, net_income=None))["dimensions"]["cash_conversion"]
    assert "operating_cash_flow missing" in part["details"][0]
    assert "net_income missing" in part["details"][0]


def test_committed_synthetic_fixture_matches_the_builder():
    """tests/fixtures/smith_synthetic_SYN.json feeds the determinism roster
    until real post-#145 snapshots exist; it must not drift from _snapshot()."""
    import json
    from pathlib import Path

    path = Path(__file__).parent / "fixtures" / "smith_synthetic_SYN.json"
    assert json.loads(path.read_text()) == _snapshot()


# ---------------------------------------------------------------------------
# Owner clarification of the signed rubric (Q2, 2026-12-13): a real
# non-positive profit fails the part even when its ratio input is missing —
# score 0 with the detail line, not excluded.


@pytest.mark.parametrize("kw", [{"ocf": None}, {"capex": None}])
def test_nonpositive_net_income_scores_zero_even_with_a_missing_cash_input(kw):
    part = diagnose(_snapshot(net_income=-10.0, **kw))["dimensions"]["cash_conversion"]
    assert part["score"] == 0
    assert not part.get("excluded")
    assert any("Net income" in d and "<= 0" in d for d in part["details"])


def test_nonpositive_operating_income_scores_interest_cover_zero_when_interest_missing():
    r = diagnose(_snapshot(operating_income=-10.0, interest=None))
    part = r["dimensions"]["interest_cover"]
    assert part["score"] == 0
    assert not part.get("excluded")
    assert any("Operating income" in d and "<= 0" in d for d in part["details"])
    assert "interest_cover" not in r["data_quality"]["dimensions_affected"]


def test_nonpositive_net_income_scores_zero_even_with_stale_capex():
    part = diagnose(_snapshot(net_income=-10.0, stale=("capital_expenditure",)))[
        "dimensions"]["cash_conversion"]
    assert part["score"] == 0
    assert not part.get("excluded")


def test_stale_net_income_is_not_usable_so_still_excludes():
    """The rule needs a *usable* non-positive profit: a stale one excludes."""
    part = diagnose(_snapshot(net_income=-10.0, stale=("net_income",)))[
        "dimensions"]["cash_conversion"]
    assert part["excluded"] is True


@pytest.mark.parametrize("interest", [0.0, -5.0])
def test_nonpositive_operating_income_scores_zero_with_nonpositive_interest(interest):
    """The interest_expense_nonpositive flag stays, as information."""
    r = diagnose(_snapshot(operating_income=-10.0, interest=interest))
    part = r["dimensions"]["interest_cover"]
    assert part["score"] == 0
    assert not part.get("excluded")
    assert any(f.startswith("interest_expense_nonpositive: ") for f in r["flags"])
    assert "interest_cover" not in r["data_quality"]["dimensions_affected"]
