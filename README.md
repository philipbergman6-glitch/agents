# Whale Panel — deterministic investor-persona diagnosis engine with LLM narration

[![CI](https://github.com/philipbergman6-glitch/agents/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/philipbergman6-glitch/agents/actions/workflows/ci.yml)

Ask "what would Buffett, Graham, Lynch or Greenblatt say about this stock?" without letting
a language model touch a number. A plain-Python engine pulls a company's SEC
filings, pins them to a snapshot, and scores that snapshot under a versioned
per-investor rubric — same file in, byte-identical JSON out. Claude Code
subagents then narrate the JSON in each investor's voice, and are contractually
forbidden from computing, estimating or rounding beyond presentation. The
`/panel` skill runs all four in parallel and reports where they agree and
disagree from an engine-counted summary; it never averages them, because four
philosophies with different models of value are not a vote. The engineering point is the seam: **the engine
computes, the LLM narrates, and the panel never averages** — and the test
suite checks the narrations against the numbers.

## What it looks like

A recorded `/panel KO` run against a pinned snapshot (recorded under panel v1,
before Greenblatt joined). Three rubrics, three routes to the same verdict,
and an engine flag saying why that agreement is weaker than it looks:

<img src="docs/panel-KO.png" width="900" alt="Terminal card of a recorded /panel KO narration: three bearish verdicts by three different models, the engine count line, and the unanimity flag">

<sub>Typeset from `research/panel-review/KO-2026-07-27-panel.md`, abridged:
per-whale gists, the agreement slot and the shared caveats are omitted; the
text shown is verbatim and the numbers are unchanged.</sub>

Under the narration is plain JSON. The Buffett row above comes from this
(committed snapshot, offline, deterministic; excerpt):

`uv run whale diagnose KO --whale buffett --snapshot snapshots/KO-2026-07-27.json`

```json
{
  "ticker": "KO",
  "rubric_version": 3,
  "signal": "bearish",
  "confidence": 50,
  "confidence_detail": {"base": 60, "data_quality_penalty": 15,
                        "affected_dimensions": ["fundamentals", "management", "valuation"]},
  "score": {"total": 18, "max": 27, "max_possible": 27, "pct": 0.6667},
  "dimensions": {
    "moat": {"score": 3, "max": 5, "details": [
      "ROE > 15% in 9/10 periods (avg 36.8%) ✓ (+2)",
      "Operating margins avg 25.0% (recent 3y 24.9% vs prior 3y 26.4%) ✗ (+0)",
      "Asset turnover never above 1.0 ✗ (+0)",
      "Performance stability 79.8% > 70% ✓ (+1)"]}
  },
  "valuation": {"owner_earnings": 14740350000.0, "intrinsic_value": 193960263457.88647,
                "market_cap": 353879178880.5, "margin_of_safety": -0.4519,
                "dcf_stages": {"raw_growth_cagr": 0.0761952516499298, "stage1_growth": 0.05333667615495086,
                               "growth_clamped": false, "discount_rate": 0.1}},
  "data_quality": {"warnings": [{"code": "ttm_stitched", "dimensions_affected": ["fundamentals", "valuation"]},
                                {"code": "fundamentals_stale_vs_price", "dimensions_affected": ["fundamentals", "management", "valuation"]}]}
}
```

A single whale's full voice, by contrast with the panel's compressed rows
(Buffett on CCL, from `research/panel-review/CCL-2026-07-29-panel.md`):

> **Buffett** — bearish, 53/100 confidence, 7/22 (pricing power excluded): moat 0/5 across the board; margin of safety −6.35%.
>
> The biggest ship in the harbor, but a big ship burns a lot of fuel: debt/equity 1.92, current ratio 0.33 — this company owes a great deal and keeps little in the till. The moat scored 0/5 (ROE above 15% in only 2 of 10 periods, average operating margins of −45.8% across the decade), and the 10-K's talk of a "powerful competitive advantage" earned no points — fine words, but the decade's numbers didn't back them. Intrinsic value of $35.9B against a $38.3B market cap is a near-miss on price, and a near-miss buys no cushion in a business this leveraged.

Every figure in that paragraph is in the engine's JSON; the eval harness below
checks exactly that.

## The whales

| Whale | Style, in one line | How it judges | Rubric |
|---|---|---|---|
| **Buffett** | Wonderful business at a fair price | Moats, owner earnings, a two-stage DCF with a growth clamp | v3, 27 points |
| **Graham** | Cheap and safe, by the numbers | Earnings stability, financial strength, net-net and the Graham Number | v1, 16 points |
| **Lynch** | Growth at a reasonable price | Classifies the company, then gates the signal on PEG | v2, 15 points |
| **Greenblatt** | Good company at a bargain price | Return on tangible capital and after-tax earnings yield against a fixed 6% bond hurdle; bullish needs the yield to clear it. Walks away from banks, insurers, funds and utilities | v2, 10 points |

Snapshots are whale-agnostic raw data: fetch once, and any whale scores from
the same file. A rubric change bumps `rubric_version` (every diagnosis carries
it) and regenerates golden files under review — never a silent edit. Missing or
degenerate inputs hard-fail: the whale "walks away", which the panel treats as
a first-class position rather than an error to hide.

Beside the whales sits a **portfolio layer** that renders no verdict at all: it
equal-weights a client-chosen basket and reports pairwise correlation (flag at
ρ ≥ 0.80) and sector concentration (flag above 40% of names) from pinned weekly
price history. Its narration is a fixed set of pinned sentences with slots.

## How to use it

All engine commands run from `whale_engine/`. Fetching needs `EDGAR_IDENTITY`
(your name + email — the SEC requires it) and a free `ALPHAVANTAGE_API_KEY`
(https://www.alphavantage.co/support/#api-key): the market cap is priced from Alpha
Vantage's end-of-day quote and cross-checked against its share count, 2 of the
free key's 25 requests a day. Price history uses the same key and budget.
`--market-cap VALUE` and `--sector-only` need no key. Nothing else is
networked.

Alpha Vantage's free key is licensed for personal, non-commercial use; firms, advisers, and anyone who passes the output on to others need a commercial agreement with Alpha Vantage.

**Getting the Alpha Vantage key.** When the key is missing, every agent that
would fetch stops before spending a request and shows this guide, word for
word. The key never goes through the chat: you save it on your own computer.

<!-- AV-KEY-GUIDE:BEGIN -->
To look up stock prices I need a free key from Alpha Vantage. Here is how to get it and save it on your computer. You do this yourself, outside this chat.

**Get the key**

1. Open this link: https://www.alphavantage.co/support/#api-key
2. In the box "Which of the following best describes you?", pick the one that fits you.
3. In the box "Organization", type where you work or study, or just your name.
4. In the box "Email", type your email address.
5. Click the button "Get Free API Key".
6. Your key shows up just under the button. It is a mix of letters and numbers. Leave that page open.

**Save the key (on a Mac)**

7. Press the Command key (⌘) and the Space bar at the same time.
8. Type Terminal and press Enter. A window opens.
9. Copy this line and paste it into that window. Do not press Enter yet.
   ```
   >> ~/.zshenv echo export ALPHAVANTAGE_API_KEY=
   ```
10. Copy your key from the Alpha Vantage page. Paste it right after the = sign, with no space.
11. Press Enter.
12. Close the Terminal window.
13. Come back here and ask me again.

**On Windows:** open the Command Prompt app, type `setx ALPHAVANTAGE_API_KEY` and a space, paste your key right after it, and press Enter. Then close Claude Code and open it again in a new window before you ask me again.

Never paste your key into this chat. It only goes into the Terminal or Command Prompt window.

The free key is for personal, non-commercial use. If you use this for a business, as an adviser, or to pass the results on to other people, you need a commercial agreement with Alpha Vantage.
<!-- AV-KEY-GUIDE:END -->

**In Claude Code:**

| Skill | What it does |
|---|---|
| `/buffett TICKER`, `/graham TICKER`, `/lynch TICKER`, `/greenblatt TICKER` | one whale's diagnosis, narrated in its voice |
| `/panel TICKER` | all four in parallel, narrating the engine's `whale panel` summary (pinned `Engine count:` line, unanimity flag) plus an agreement/disagreement synthesis — no combined verdict |
| `/portfolio T1 T2 …` | basket sanity check: equal weights, correlation and sector flags, pinned caveat |

**On the command line (numbers only):**

```bash
cd whale_engine
uv run whale fetch AAPL                       # EDGAR filings + Alpha Vantage close -> snapshots/AAPL-<date>.json
uv run whale fetch STUB --sector-only         # SIC code only, for names too young to score
uv run whale diagnose AAPL --whale buffett    # score a snapshot (offline, deterministic)
uv run whale diagnose AAPL --whale graham --snapshot snapshots/AAPL-2026-07-27.json
uv run whale panel AAPL                       # all four whales over one snapshot, engine-counted (offline, no verdict)
uv run whale prices V MA KO                   # pin weekly adjusted closes -> snapshots/prices/
uv run whale portfolio V MA KO                # equal-weight basket report (offline)
uv run whale fetch-13f                        # latest two 13F periods for the whale roster
uv run whale holdings AAPL                    # who on the roster holds it, and what they did last quarter
uv run buffett fetch|diagnose AAPL            # Buffett-pinned alias of the generic CLI
uv run pytest -q                              # the engine's tests (offline; sockets are blocked)
```

## What lives where

- `whale_engine/` — the Python engine (a `uv`-managed package)
  - `src/whale_engine/fetch.py` — EDGAR + Alpha Vantage fetch, TTM stitching, market-cap derivation
  - `src/whale_engine/validation.py` — snapshot checks: stitched windows, stale
    fundamentals, share-split renormalization, restatements, market-cap bounds
  - `src/whale_engine/scorers/` — one rubric per whale, each with `RUBRIC_VERSION`
  - `src/whale_engine/panel.py` — all four panel whales over one snapshot, engine-counted agreement summary (`PANEL_VERSION`, no verdict label)
  - `src/whale_engine/portfolio.py`, `prices.py` — the basket layer and its price pins
  - `src/whale_engine/thirteenf.py`, `holdings.py` — 13F roster and holdings scan
  - `snapshots/` — pinned filing data, one JSON per ticker per day, committed so
    every diagnosis in this repo is reproducible
  - `tests/` — unit, golden, end-to-end and narration-contract tests
- `.claude/agents/` — the personas: how each whale talks and what it may and may not say
- `.claude/skills/` — the `/buffett`, `/graham`, `/lynch`, `/greenblatt`, `/panel`, `/portfolio` commands
- `research/` — the decision records behind the design: data-source and
  vendor comparisons, market-cap sourcing, the first-run audit that produced the
  validation layer, and `panel-review/` — recorded panel narrations used as eval fixtures
- `portfolios/` — real 13F holdings (e.g. Berkshire's) for context

## Evals

`whale_engine/tests/test_narration_contract.py` replays every recorded panel
narration in `research/panel-review/` against the diagnoses the engine
produces today from the same pinned snapshot, and asserts:

1. every `data_quality` warning code the diagnoses carry is mentioned in the
   narration (via a small code → phrase vocabulary; an unknown code fails);
2. every number in the narration with two or more significant digits — years
   and dates excluded — appears among the diagnoses' numeric values, up to the
   narration's own rounding and its `%` / `$T` / `$B` / `$M` presentation;
3. the pinned verbatim strings in the portfolio persona are readable from the
   prompt and present in any recorded portfolio narration.

Narrations that cannot pass today are `xfail(strict=True)` with the leaked
tokens named in the reason, and a companion test asserts each reason still
matches exactly today's leaks. Currently: one panel recorded before the
market-cap witness gate (the engine now refuses that snapshot), and one
figurative number. Golden files for every scorer, the panel summary and the portfolio layer
are checked for drift in CI (`make_golden_*.py --check`).

## Provenance

The Buffett, Graham and Lynch scoring rubrics (which ratios, which
thresholds, how many points) are adapted from the analyst heuristics in the
open-source [ai-hedge-fund](https://github.com/virattt/ai-hedge-fund) project
(MIT). That project has no Greenblatt analyst: his rubric is built from Joel
Greenblatt's *The Little Book That Beats the Market*, with its unsourced
thresholds declared as such in `scorers/greenblatt.py`. Everything else — the deterministic engine, hard-fail missing-data semantics,
versioned rubrics, golden-file tests, and the panel orchestration — is original
to this repo. Comments that mention "the upstream ai-hedge-fund heuristics"
compare against those.

## Ground rules

- **The engine computes; Claude narrates.** No number in any diagnosis comes
  from the AI. If data is missing, the engine hard-fails and the whale
  "walks away" — it never guesses.
- **Scoring rules are versioned.** Every diagnosis records its `rubric_version`.
  Changing any whale's rules requires an owner-signed review — never a silent edit.
- **The panel never averages.** It reports each whale's verdict and attributes
  disagreements to their differing models.

## Built with

Built with [Claude Code](https://claude.com/claude-code) as pair-programmer:
the design was argued out in grilling sessions, the decisions are recorded in
`research/` and in the commit bodies (which is why commits carry a
`Co-Authored-By: Claude Code` trailer), and every persona is itself a Claude
Code subagent whose prompt is versioned (`PROMPT_VERSION`) like the rubrics.
Engine: Python 3.11, [edgartools](https://github.com/dgunning/edgartools),
pandas, `uv`, pytest, ruff, mypy. MIT licensed.
