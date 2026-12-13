"""Offline phase: pure function of one snapshot -> full-diagnostic dict.

Terry Smith (Fundsmith) rubric v1, owner-signed 2026-12-13 (#147
resolution). Source pin: the Fundsmith Owner's Manual (June 2025) and the
2025 annual letter (January 2026). Fundsmith publishes no thresholds:
every number in this module is INVENTED — owner judgment, not Smith's.

Four scored parts, 3 points each (max 12):
1. ROCE now = TTM operating income / capital employed (FT2013 form),
   capital employed = equity + total liabilities - current liabilities.
2. ROCE consistency: fiscal years (of `annual_periods[:10]`) with ROCE
   >= 15%, integer tiers on passes x 10 vs years.
3. Cash conversion = (OCF - |capex|) / net income, TTM.
4. Interest cover = TTM operating income / interest expense, TTM only.

Signal: bullish >= 70% of the effective max, bearish <= 30%; two gates cap
bullish at neutral and never push a signal down: the FCF-yield gate
(FCF / market cap >= 3.00%, an engine constant) and the loss gate (an
operating loss in any of the last 10 fiscal years).

Order of checks (§A): SIC walk -> pre-field -> validation ERROR ->
operating income unusable -> mandatory inputs -> floor. Every stop raises
MissingDataError (a panel walk-away row); anything else is an engine bug.

Rounding (§B): each value is rounded once with Python `round` and the
rounded value is compared — percentages as the ratio to 4 dp (shown as a
two-decimal percent), cash conversion and interest cover to 2 dp.

Determinism contract: same snapshot dict -> identical output dict. No I/O,
no clocks, no randomness in this module.
"""

from __future__ import annotations

from .. import validation
from ..errors import MissingDataError

# Bumping this needs a signed judgment review, like the other rubrics.
RUBRIC_VERSION = 1

PART_MAX = 3
PARTS = ("roce_now", "roce_consistency", "cash_conversion", "interest_cover")
MAX_SCORE = PART_MAX * len(PARTS)

# Signal bars as shares of the effective max; confidence saturates at 0.30.
BULLISH_SCORE = 0.70
BEARISH_SCORE = 0.30
MAX_BOUNDARY_DIST = 0.30

# Tiers: (bar, points), highest first. All INVENTED (owner judgment).
ROCE_TIERS = ((0.25, 3), (0.15, 2), (0.10, 1))
CASH_CONVERSION_TIERS = ((0.90, 3), (0.70, 2), (0.50, 1))
INTEREST_COVER_TIERS = ((8.0, 3), (4.0, 2), (2.0, 1))


def _tier(value: float, tiers) -> int:
    for bar, points in tiers:
        if value >= bar:
            return points
    return 0


def _capital_employed(balance: dict) -> float:
    return (
        balance["shareholders_equity"]
        + balance["total_liabilities"]
        - balance["current_liabilities"]
    )


ROCE_PINNED = (
    "ROCE: pre-tax, includes cash and goodwill; will not match Fundsmith's "
    "Bloomberg-defined figures; uses reported operating income, not Smith's "
    "'cash operating profit'"
)


def _pct(x: float) -> str:
    return f"{x:.2%}"


def analyze_roce_now(operating_income: float, capital_employed: float, equity: float) -> dict:
    """FT2013 ROCE on the latest TTM. Equity <= 0 is scored as computed
    (capital employed, not equity, is the base) and flagged."""
    details: list[str] = []
    roce = None
    negative_equity = equity <= 0
    if capital_employed <= 0:
        score = 0
        details.append(
            f"Capital employed {capital_employed:,.0f} <= 0: no ROCE (+0)"
        )
    else:
        roce = round(operating_income / capital_employed, 4)
        if operating_income <= 0:
            score = 0
            details.append(
                f"Operating income {operating_income:,.0f} <= 0: ROCE {_pct(roce)} (+0)"
            )
        else:
            score = _tier(roce, ROCE_TIERS)
            details.append(_tier_line("ROCE", _pct(roce), roce, ROCE_TIERS, _pct, score))
    details.append(ROCE_PINNED)
    return {
        "score": score,
        "max": PART_MAX,
        "details": details,
        "roce": roce,
        "negative_equity": negative_equity,
    }


def _part(d: dict) -> dict:
    """The dimension block: score, max, details, plus `excluded` when set."""
    keys = ("score", "max", "excluded", "details")
    return {k: d[k] for k in keys if k in d}


def _tier_line(label: str, shown: str, value: float, tiers, fmt, score: int) -> str:
    for bar, points in tiers:
        if value >= bar:
            return f"{label} {shown} >= {fmt(bar)} ✓ (+{points})"
    return f"{label} {shown} < {fmt(tiers[-1][0])} ✗ (+0)"


CONSISTENCY_BAR = 0.15  # INVENTED
CONSISTENCY_YEARS = 10
CONSISTENCY_MIN_YEARS = 5
# passes x 10 >= tenths x years -> points (integer tiers, INVENTED)
CONSISTENCY_TIERS = ((8, 3), (6, 2), (4, 1))
_ROCE_INPUTS = (
    ("ttm", "operating_income"),
    ("balance", "shareholders_equity"),
    ("balance", "total_liabilities"),
    ("balance", "current_liabilities"),
)


def analyze_roce_consistency(annual10: list, excluded_years: set[str]) -> dict:
    """Fiscal years of `annual_periods[:10]` (before any exclusion) with
    ROCE >= 15%. A year with operating income <= 0 or capital employed <= 0
    counts as a failed year; a negative-equity year counts by its ROCE.
    Years with a blank input, or excluded by restatement, drop out."""
    on_file = len(annual10)
    if on_file < CONSISTENCY_MIN_YEARS:
        return {
            "score": 0,
            "max": PART_MAX,
            "details": [
                f"ROCE consistency: record too short — {on_file} fiscal year(s) on "
                f"file, fewer than {CONSISTENCY_MIN_YEARS}; scored 0 (+0)"
            ],
        }
    years = passes = 0
    dropped: list[str] = []
    for p in annual10:
        end = p["period_end"]
        if end in excluded_years:
            dropped.append(f"{end} (restatement)")
            continue
        blank = [f for sec, f in _ROCE_INPUTS if (p.get(sec) or {}).get(f) is None]
        if blank:
            dropped.append(f"{end} (no {', '.join(blank)})")
            continue
        years += 1
        oi = p["ttm"]["operating_income"]
        ce = _capital_employed(p["balance"])
        if oi > 0 and ce > 0 and round(oi / ce, 4) >= CONSISTENCY_BAR:
            passes += 1
    dropped_line = (
        f"; dropped: {', '.join(dropped)}" if dropped else ""
    )
    if years < CONSISTENCY_MIN_YEARS:
        return {
            "score": 0,
            "max": PART_MAX,
            "excluded": True,
            "details": [
                f"ROCE consistency excluded: {years} countable fiscal year(s) of "
                f"{on_file} on file, fewer than {CONSISTENCY_MIN_YEARS}{dropped_line}"
            ],
        }
    score = 0
    for tenths, points in CONSISTENCY_TIERS:
        if passes * 10 >= tenths * years:
            score = points
            break
    mark = "✓" if score else "✗"
    return {
        "score": score,
        "max": PART_MAX,
        "details": [
            f"ROCE >= {CONSISTENCY_BAR:.0%} in {passes} of {years} countable fiscal "
            f"years {mark} (+{score}){dropped_line}"
        ],
    }


SMALL_PROFIT_BASE_RATIO = 2.0  # INVENTED: above it, a tiny net income inflates the ratio
SMALL_PROFIT_BASE_POINTS = 2
CASH_PINNED = "Cash conversion: free cash counts all capex — no growth-capex add-back"


def _cc(x: float) -> str:
    return f"{x:.2f}"


def free_cash_flow(
    ttm: dict, stale: dict, tags_used: dict
) -> tuple[float | None, str | None]:
    """OCF - |capex| for the FCF-yield gate, or (None, reason) when OCF or
    capex is None or capex is stale."""
    for field in ("operating_cash_flow", "capital_expenditure"):
        if ttm.get(field) is None:
            return None, _missing_reason(field, tags_used)
    if "capital_expenditure" in stale:
        return None, _stale_reason("capital_expenditure", stale)
    return ttm["operating_cash_flow"] - abs(ttm["capital_expenditure"]), None


def analyze_cash_conversion(ttm: dict, stale: dict, tags_used: dict) -> dict:
    """(OCF - |capex|) / net income, TTM. A usable (present, not stale) net
    income <= 0 scores 0 whatever the cash inputs' state (owner Q2).
    Otherwise excluded when OCF, capex or net income is None, or when net
    income or capex is stale."""
    ni = ttm.get("net_income")
    if ni is not None and "net_income" not in stale and ni <= 0:
        # Owner clarification (Q2, 2026-12-13): a usable non-positive profit
        # fails the part whatever the state of the cash inputs — 0, never excluded.
        unusable = [
            f for f in ("operating_cash_flow", "capital_expenditure") if ttm.get(f) is None
        ] + (["capital_expenditure (stale)"] if ttm.get("capital_expenditure") is not None
             and "capital_expenditure" in stale else [])
        tail = f" (missing or stale: {', '.join(unusable)})" if unusable else ""
        return {
            "score": 0,
            "max": PART_MAX,
            "details": [
                f"Net income {ni:,.0f} <= 0: cash conversion fails (+0){tail}",
                CASH_PINNED,
            ],
            "cash_conversion": None,
            "small_profit_base": False,
        }
    reasons = []
    for field in ("operating_cash_flow", "capital_expenditure", "net_income"):
        if ttm.get(field) is None:
            reasons.append(_missing_reason(field, tags_used))
    for field in ("capital_expenditure", "net_income"):
        if ttm.get(field) is not None and field in stale:
            reasons.append(_stale_reason(field, stale))
    if reasons:
        return {
            "score": 0,
            "max": PART_MAX,
            "excluded": True,
            "details": [f"Cash conversion excluded: {'; '.join(reasons)}", CASH_PINNED],
            "cash_conversion": None,
            "small_profit_base": False,
        }
    ni = ttm["net_income"]
    fcf = ttm["operating_cash_flow"] - abs(ttm["capital_expenditure"])
    ratio = round(fcf / ni, 2)
    small = ratio > SMALL_PROFIT_BASE_RATIO
    if small:
        score = SMALL_PROFIT_BASE_POINTS
        line = (
            f"Cash conversion {_cc(ratio)} > {_cc(SMALL_PROFIT_BASE_RATIO)}: small "
            f"profit base, scored below full marks (+{score})"
        )
    else:
        score = _tier(ratio, CASH_CONVERSION_TIERS)
        line = _tier_line("Cash conversion", _cc(ratio), ratio, CASH_CONVERSION_TIERS, _cc, score)
    return {
        "score": score,
        "max": PART_MAX,
        "details": [line, CASH_PINNED],
        "cash_conversion": ratio,
        "small_profit_base": small,
    }


def _missing_reason(field: str, tags_used: dict) -> str:
    why = tags_used.get(f"{field}_missing")
    return f"{field} missing" + (f" ({why})" if why else "")


def _stale_reason(field: str, stale: dict) -> str:
    return (
        f"{field} TTM window ends {stale[field]} days before the period end "
        f"(stale, threshold {validation.STALE_WINDOW_DAYS})"
    )


NONOPERATING_INTEREST_TAG = "InterestExpenseNonoperating"


def _concept(provenance: str | None) -> str | None:
    """XBRL concept behind a tags_used provenance string
    ('Tag@start..end' or 'derived:Tag@FY...')."""
    if provenance is None:
        return None
    return provenance.removeprefix("derived:").split("@", 1)[0]


def analyze_interest_cover(
    operating_income: float, interest: float | None, tags_used: dict
) -> dict:
    """TTM operating income / interest expense. Operating income <= 0
    scores 0 whatever interest's state (owner Q2). Otherwise excluded when
    interest is None (with its `_missing` reason) or <= 0 (flagged either
    way). "No debt" is never inferred from the debt fields."""
    tag = tags_used.get("interest_expense")
    details: list[str] = []
    cover: float | None = None
    score = 0
    nonpositive = interest is not None and interest <= 0
    if interest is not None and interest > 0:
        cover = round(operating_income / interest, 2)
    if operating_income <= 0:
        # Owner clarification (Q2, 2026-12-13): a real operating loss fails
        # the part whatever the state of interest expense — 0, never excluded.
        excluded = False
        if cover is not None:
            state = f"interest cover {cover:.2f}x"
        elif interest is None:
            state = "regardless of the " + _missing_reason("interest_expense", tags_used)
        else:
            state = f"regardless of interest expense {interest:,.0f} <= 0 on file"
        details.append(
            f"Operating income {operating_income:,.0f} <= 0: interest cover fails "
            f"(+0) — {state}"
        )
    elif interest is None:
        excluded = True
        details.append(
            "Interest cover excluded: " + _missing_reason("interest_expense", tags_used)
        )
    elif nonpositive:
        excluded = True
        details.append(
            f"Interest cover excluded: interest expense {interest:,.0f} <= 0 on file"
        )
    else:
        assert cover is not None
        excluded = False
        score = _tier(cover, INTEREST_COVER_TIERS)
        details.append(
            _tier_line("Interest cover", f"{cover:.2f}x", cover,
                       INTEREST_COVER_TIERS, lambda x: f"{x:.2f}x", score)
        )
    if _concept(tag) == NONOPERATING_INTEREST_TAG:
        details.append(
            f"Interest expense is filed under {NONOPERATING_INTEREST_TAG}: interest "
            "of a financing arm may sit outside it, so interest cover can overstate "
            "how well operating profit covers all of the group's interest."
        )
    out = {
        "score": score,
        "max": PART_MAX,
        "details": details,
        "interest_cover": cover,
        "interest_expense_tag": tag,
        "interest_expense_nonpositive": nonpositive,
    }
    if excluded:
        out["excluded"] = True
    return out


# ---------------------------------------------------------------------------
# context lines (§E, unscored)


def context_lines(ttm: dict, stale: dict) -> dict:
    """Gross margin (when filed) and operating margin, context only. A
    stale revenue or gross profit suppresses its line, with the reason."""
    revenue = ttm.get("revenue")
    revenue_reason = None
    if "revenue" in stale:
        revenue_reason = _stale_reason("revenue", stale)
    elif revenue is None:
        revenue_reason = "revenue not on file"
    elif revenue <= 0:
        revenue_reason = f"revenue {revenue:,.0f} <= 0"

    details: list[str] = []
    gross_margin = None
    gp = ttm.get("gross_profit")
    if gp is not None:  # the line exists only when gross profit is filed
        reason = _stale_reason("gross_profit", stale) if "gross_profit" in stale else revenue_reason
        if reason is None and revenue is not None:
            gross_margin = round(gp / revenue, 4)
            details.append(f"Gross margin {_pct(gross_margin)} (context only, unscored)")
        else:
            details.append(f"Gross margin not shown: {reason}")
    operating_margin = None
    if revenue_reason is None:
        operating_margin = round(ttm["operating_income"] / revenue, 4)
        details.append(f"Operating margin {_pct(operating_margin)} (context only, unscored)")
    else:
        details.append(f"Operating margin not shown: {revenue_reason}")
    return {"gross_margin": gross_margin, "operating_margin": operating_margin, "details": details}


# ---------------------------------------------------------------------------
# gates (§C)

FCF_YIELD_BAR = 0.03  # INVENTED, owner-confirmed; an engine constant, not a live bond rate
CYCLICAL_LINE = (
    "Smith also avoids highly cyclical and fast-changing-technology industries; "
    "this engine does not test that beyond the operating-loss gate."
)


def loss_gate(annual10: list, excluded_years: set[str]) -> tuple[list[str], list[str]]:
    """(loss years, blank years) over `annual_periods[:10]`: operating
    income < 0 is a loss; None or restatement-excluded is blank."""
    losses, blanks = [], []
    for p in annual10:
        end = p["period_end"]
        oi = (p.get("ttm") or {}).get("operating_income")
        if end in excluded_years or oi is None:
            blanks.append(end)
        elif oi < 0:
            losses.append(end)
    return losses, blanks


def compute_signal(score_pct: float, fcf_gate_tripped: bool, loss_gate_tripped: bool) -> str:
    """Bullish >= 70% of the effective max, bearish <= 30%. Either gate caps
    bullish at neutral; neither ever pushes a signal down to bearish."""
    if score_pct >= BULLISH_SCORE:
        return "neutral" if (fcf_gate_tripped or loss_gate_tripped) else "bullish"
    if score_pct <= BEARISH_SCORE:
        return "bearish"
    return "neutral"


# ---------------------------------------------------------------------------
# confidence and data quality (§D, §E)

DATA_QUALITY_PENALTY = 5  # per distinct affected item
PENALTY_EXEMPT_CODES = frozenset({"ttm_stitched"})  # Greenblatt v2 precedent

GATES = ("fcf_yield_gate", "loss_gate")
ITEMS = PARTS + GATES

# Table E: which items each snapshot field / WARN code feeds.
_FIELD_ITEMS = {
    "operating_income": ["roce_now", "roce_consistency", "interest_cover", "loss_gate"],
    "shareholders_equity": ["roce_now", "roce_consistency"],
    "total_liabilities": ["roce_now", "roce_consistency"],
    "current_liabilities": ["roce_now", "roce_consistency"],
    "operating_cash_flow": ["cash_conversion", "fcf_yield_gate"],
    "capital_expenditure": ["cash_conversion", "fcf_yield_gate"],
    "net_income": ["cash_conversion"],
    "interest_expense": ["interest_cover"],
    "market_cap": ["fcf_yield_gate"],
    "revenue": [],
    "gross_profit": [],
}
_CODE_ITEMS = {
    "fundamentals_stale_vs_price": ["fcf_yield_gate"],
    "market_cap_manual_unverified": ["fcf_yield_gate"],
    "restatement_402": list(ITEMS),
}


def _link_data_quality(dq: dict) -> dict:
    def items(f: dict) -> list[str]:
        field = (f.get("context") or {}).get("field")
        if field is not None:
            return _FIELD_ITEMS.get(field, [])
        return _CODE_ITEMS.get(f.get("code") or "", [])

    return {
        **dq,
        "warnings": [{**f, "dimensions_affected": items(f)} for f in dq["warnings"]],
    }


def affected_items(
    warnings: list[dict], dimensions: dict, negative_equity: bool, loss_blank_years: int
) -> list[str]:
    """Distinct items that cost confidence (§D), each counted once: named
    by a non-exempt WARN, an excluded part, negative equity (roce_now), or
    loss-gate blank years (loss_gate). Sorted for determinism."""
    affected: set[str] = set()
    for w in warnings:
        if w.get("code") in PENALTY_EXEMPT_CODES:
            continue
        affected |= set(w.get("dimensions_affected", []))
    affected |= {k for k, d in dimensions.items() if d.get("excluded")}
    if negative_equity:
        affected.add("roce_now")
    if loss_blank_years:
        affected.add("loss_gate")
    return sorted(affected)


def compute_confidence(score_pct: float, affected: list[str]) -> int:
    dist = min(abs(score_pct - BULLISH_SCORE), abs(score_pct - BEARISH_SCORE))
    conf = round(50 + 50 * min(1.0, dist / MAX_BOUNDARY_DIST))
    return max(50, conf - DATA_QUALITY_PENALTY * len(affected))


# ---------------------------------------------------------------------------
# diagnosis


WALK_AWAY_SIC = (6000, 6799)  # financial and real-estate classifications
BUILT_FIELDS = ("operating_cash_flow", "interest_expense")
MANDATORY_BALANCE = ("shareholders_equity", "total_liabilities", "current_liabilities")
MIN_SCORABLE_PARTS = 3


def walk_away_reason(sic) -> str | None:
    """§A.1: the whole SIC 6000–6799 range walks (miners in 6199 included)."""
    if sic is None:
        return None
    code = int(sic)
    lo, hi = WALK_AWAY_SIC
    if lo <= code <= hi:
        return (
            f"SIC {code} is in {lo}–{hi} (financial and real-estate classifications): "
            "outside this rubric. Smith names banks, lenders and real estate as "
            "businesses that need leverage; the SIC range is the engine's proxy for that."
        )
    return None


def diagnose(snapshot: dict) -> dict:
    ticker = snapshot.get("ticker")
    flags: list[str] = []

    # A.1 SIC walk away.
    sic = snapshot.get("sic")
    reason = walk_away_reason(sic)
    if reason is not None:
        raise MissingDataError(f"{ticker}: {reason}")
    if sic is None:
        flags.append(
            "sic_unavailable: no SIC code on the snapshot, so the financial and "
            "real-estate walk-away (SIC 6000–6799) could not be checked; scored anyway"
        )

    # A.2 pre-field: the keys are additive (#145); absent = fetched before them.
    periods = snapshot.get("periods") or []
    if not periods:
        raise MissingDataError(f"{ticker}: no quarterly periods to score")
    if any(f not in periods[0]["ttm"] for f in BUILT_FIELDS):
        raise MissingDataError(
            f"{ticker}: snapshot predates the operating_cash_flow/interest_expense "
            "fields; refetch before diagnosing"
        )

    # A.3 validation ERROR; restatement exclusions as Greenblatt.
    findings, checks_run = validation.run_checks(snapshot)
    errors = [f for f in findings if f["severity"] == validation.ERROR]
    if errors:
        raise MissingDataError(
            f"{ticker}: validation failed -- " + "; ".join(f["message"] for f in errors)
        )
    annual10 = (snapshot.get("annual_periods") or [])[:CONSISTENCY_YEARS]
    excluded_years = validation.restatement_excluded_years(findings)
    if excluded_years:
        cutoff = max(excluded_years)
        periods = [p for p in periods if p["period_end"] > cutoff]
        flags.append(
            "restatement: fiscal years "
            + ", ".join(excluded_years)
            + " and quarterly windows ending on or before "
            f"{cutoff} excluded (8-K Item 4.02 non-reliance)"
        )
        if not periods:
            raise MissingDataError(
                f"{ticker}: no quarterly periods left after restatement exclusions"
            )
    latest = periods[0]
    ttm, bal = latest["ttm"], latest["balance"]
    stale = validation.stale_ttm_fields(latest)
    tags_used = latest.get("tags_used") or {}

    # A.4 operating income unusable.
    oi = ttm.get("operating_income")
    if oi is None:
        raise MissingDataError(
            f"{ticker}: latest quarterly period {latest['period_end']} has no TTM "
            "operating_income; every scored part and the loss gate read it"
        )
    if "operating_income" in stale:
        raise MissingDataError(
            f"{ticker}: TTM operating_income at {latest['period_end']} is stale — "
            + _stale_reason("operating_income", stale)
        )

    # A.5 mandatory inputs.
    missing = [f for f in MANDATORY_BALANCE if bal.get(f) is None]
    if snapshot.get("market_cap") is None:
        missing.append("market_cap")
    if missing:
        raise MissingDataError(
            f"{ticker}: latest quarterly period {latest['period_end']} is missing "
            "rubric inputs -- " + ", ".join(missing)
        )

    capital_employed = _capital_employed(bal)
    cash = analyze_cash_conversion(ttm, stale, tags_used)
    fcf, fcf_reason = free_cash_flow(ttm, stale, tags_used)
    if cash["small_profit_base"]:
        flags.append(
            f"small_profit_base: cash conversion {_cc(cash['cash_conversion'])} is "
            f"above {_cc(SMALL_PROFIT_BASE_RATIO)} — a small net income inflates the "
            f"ratio; scored {SMALL_PROFIT_BASE_POINTS} of {PART_MAX}, not full marks"
        )
    interest = analyze_interest_cover(oi, ttm.get("interest_expense"), tags_used)
    if interest["interest_expense_nonpositive"]:
        flags.append(
            f"interest_expense_nonpositive: interest expense "
            f"{ttm['interest_expense']:,.0f} <= 0 on file; interest cover excluded, "
            "not scored as debt-free"
        )
    roce_now = analyze_roce_now(oi, capital_employed, bal["shareholders_equity"])
    if roce_now["negative_equity"]:
        flags.append(
            f"negative_equity: shareholders' equity {bal['shareholders_equity']:,.0f} "
            "<= 0; ROCE is scored as computed on capital employed "
            "(equity + total liabilities - current liabilities), which stays the base"
        )
    dimensions = {
        "roce_now": {k: roce_now[k] for k in ("score", "max", "details")},
        "roce_consistency": analyze_roce_consistency(annual10, set(excluded_years)),
        "cash_conversion": _part(cash),
        "interest_cover": _part(interest),
    }
    losses, blanks = loss_gate(annual10, set(excluded_years))
    market_cap = snapshot["market_cap"]
    fcf_yield = None if fcf is None else round(fcf / market_cap, 4)

    # A.6 floor.
    excluded = [k for k, d in dimensions.items() if d.get("excluded")]
    if len(PARTS) - len(excluded) < MIN_SCORABLE_PARTS:
        raise MissingDataError(
            f"{ticker}: only {len(PARTS) - len(excluded)} of {len(PARTS)} parts "
            f"scorable (fewer than {MIN_SCORABLE_PARTS}); excluded: "
            + "; ".join(f"{k} — {dimensions[k]['details'][0]}" for k in excluded)
        )

    total = sum(d["score"] for d in dimensions.values())
    max_effective = sum(d["max"] for d in dimensions.values() if not d.get("excluded"))
    pct = total / max_effective
    fcf_tripped = fcf_yield is None or fcf_yield < FCF_YIELD_BAR
    loss_tripped = bool(losses)
    signal = compute_signal(pct, fcf_tripped, loss_tripped)
    qualifies = pct >= BULLISH_SCORE
    gate_details: list[str] = []
    # Pinned cap lines, fixed order: FCF first.
    if qualifies and fcf_tripped:
        if fcf_yield is None:
            gate_details.append(
                f"Capped at neutral: free-cash-flow yield could not be computed ({fcf_reason})."
            )
        else:
            gate_details.append(
                f"Capped at neutral: free-cash-flow yield {_pct(fcf_yield)} is below the "
                f"{_pct(FCF_YIELD_BAR)} bar (an engine constant, not Smith's number)."
            )
    if qualifies and loss_tripped:
        gate_details.append(
            f"Capped at neutral: operating loss in fiscal year(s) {', '.join(losses)} "
            "within the last 10."
        )
    if blanks:
        gate_details.append(
            f"{len(blanks)} of the last 10 fiscal years have no operating income on "
            "file; the loss gate could not check them"
        )
    gate_details.append(CYCLICAL_LINE)
    gates = {
        "fcf_yield": fcf_yield,
        "fcf_yield_bar": FCF_YIELD_BAR,
        "fcf_yield_reason": fcf_reason,
        "loss_years": losses,
        "blank_years": blanks,
        "fcf_yield_gate": {"tripped": fcf_tripped, "binding": qualifies and fcf_tripped},
        "loss_gate": {"tripped": loss_tripped, "binding": qualifies and loss_tripped},
        "details": gate_details,
    }

    data_quality = _link_data_quality(validation.data_quality(findings, checks_run))
    affected = affected_items(
        data_quality["warnings"], dimensions, roce_now["negative_equity"], len(blanks)
    )
    result = {
        "ticker": ticker,
        "rubric_version": RUBRIC_VERSION,
        "signal": signal,
        "confidence": compute_confidence(pct, affected),
        "score": {"total": total, "max": max_effective, "max_possible": MAX_SCORE,
                  "pct": round(pct, 4)},
        "dimensions": dimensions,
        "metrics": {
            "capital_employed": capital_employed,
            "roce_now": roce_now["roce"],
            "negative_equity": roce_now["negative_equity"],
            "operating_cash_flow": ttm.get("operating_cash_flow"),
            "capital_expenditure": ttm.get("capital_expenditure"),
            "free_cash_flow": fcf,
            "cash_conversion": cash["cash_conversion"],
            "small_profit_base": cash["small_profit_base"],
            "interest_expense": ttm.get("interest_expense"),
            "interest_expense_tag": interest["interest_expense_tag"],
            "interest_cover": interest["interest_cover"],
            "market_cap": market_cap,
        },
        "gates": gates,
        "context": context_lines(ttm, stale),
        "flags": flags,
        "data_quality": {
            **data_quality,
            "dimensions_affected": affected,
            "confidence_penalty": DATA_QUALITY_PENALTY * len(affected),
        },
        "provenance": {
            "snapshot_fetched_at": snapshot["fetched_at"],
            "market_cap_source": snapshot["market_cap_source"],
            "source": snapshot["source"],
            "sic": sic,
            "quarterly_period": latest["period_end"],
        },
    }
    # Unscored, whale-agnostic pass-through (other whales' precedent).
    if "insider_activity" in snapshot:
        result["insider_activity"] = snapshot["insider_activity"]
    return result
