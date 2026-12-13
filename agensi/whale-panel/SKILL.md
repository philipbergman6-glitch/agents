---
name: whale-panel
description: Ask "what would Buffett, Graham, Lynch and Greenblatt say about this stock?" and get four independent, deterministic verdicts scored from SEC filings — never an averaged score. Installs the open-source Whale Panel engine (Python, uv) from GitHub, pulls the company's EDGAR filings, scores them under versioned per-investor rubrics, and reports where the models agree and disagree. Use when a user asks for a Buffett-, Graham-, Lynch- or Greenblatt-style (magic formula) read on a ticker, a value-investing diagnosis, or a "whale panel" on a stock.
version: 4
---

# Whale Panel — install and run

Whale Panel is an MIT-licensed engine (https://github.com/philipbergman6-glitch/agents).
The design rule: **the engine computes, you narrate.** Every number you show the
user comes from the engine's JSON. You never compute, estimate, round beyond
presentation, or average the whales into one verdict.

This skill installs the engine once, then runs it. Tell the user up front:
"This clones a public GitHub repo and installs a Python package with uv. It
fetches SEC EDGAR filings and an end-of-day market quote from Alpha Vantage
over the network; the quote needs your own free Alpha Vantage key. Alpha Vantage's free key is licensed for personal, non-commercial use; firms, advisers, and anyone who passes the output on to others need a commercial agreement with Alpha Vantage.
Continue?" Stop if they say no.

Shell state does not survive between your commands. Every block below that
needs the install location re-reads it the same way:

```bash
WHALE_HOME="${WHALE_HOME:-$HOME/whale-panel}"
```

## 1. Prerequisites (check, don't assume)

Run each and report what is missing. Install nothing silently.

```bash
git --version
uv --version          # https://docs.astral.sh/uv/getting-started/installation/
python3 --version     # uv fetches 3.11+ itself if the system lacks it
```

If `uv` is missing, show the user the one-line installer from the uv docs and
ask them to run it, or ask permission to run it. Do not pip-install the engine;
it is a uv-managed package with a lockfile.

## 2. Install (first run only)

```bash
WHALE_HOME="${WHALE_HOME:-$HOME/whale-panel}"
if [ ! -d "$WHALE_HOME/.git" ]; then
  git clone --depth 1 https://github.com/philipbergman6-glitch/agents "$WHALE_HOME"
fi
cd "$WHALE_HOME/whale_engine" && uv sync --frozen
uv run whale --help | head -5
```

If `uv sync` fails, print the error verbatim and stop. Do not patch the repo.
The clone ships pinned snapshots under `snapshots/`; they are months old and
exist for reproducibility, not as a substitute for a fresh fetch.

## 3. EDGAR identity (required by the SEC, not by us)

The SEC requires a name and email on every EDGAR request. If `EDGAR_IDENTITY`
is not already set in the environment, **ask the user** for their name and email
and pass it inline on the fetch command in step 4, as
`EDGAR_IDENTITY="Jane Doe jane@example.com"`. Never invent one, never reuse one
from another user, never write it to a file unless the user asks you to.

## 3b. Alpha Vantage key (required for a fresh fetch)

`whale fetch` prices the market cap from Alpha Vantage, so it needs
`ALPHAVANTAGE_API_KEY` set in the environment you run in. Before every fetch,
check it with exactly this command, which prints only `set` or `missing`,
never the key:

```bash
[ -n "$ALPHAVANTAGE_API_KEY" ] && echo set || echo missing
```

If it prints `missing`: do not fetch, and do not run the panel on an older
snapshot instead. Output the guide below word for word, without the marker
lines, and stop. If `EDGAR_IDENTITY` is also unset, put the step 3
name-and-email request first and the guide after it, in the same reply.

The key is the user's to set, on their own computer, outside this chat.
Never ask for the key, never offer to set it for them, and never echo, print,
repeat, or write it anywhere. If the user gives you something as their Alpha
Vantage key, do not use it in any command and do not repeat it: start your
reply with exactly `Please don't paste your key into this chat. I won't use it or repeat it. Save it on your computer with the steps below instead.`
Then output the guide and stop.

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

Each fetch uses 2 of the free key's 25 requests a day. If Alpha Vantage
refuses (rate limit), the fetch fails with the vendor's message: report it and
fall back to the stale-snapshot path below.

## 4. Run the panel

```bash
WHALE_HOME="${WHALE_HOME:-$HOME/whale-panel}"
cd "$WHALE_HOME/whale_engine"
ls "snapshots/TICKER-$(date +%F).json" 2>/dev/null \
  || EDGAR_IDENTITY="<name and email from step 3>" uv run whale fetch TICKER   # network
```

Substitute the name and email the user gave you in step 3; never run the line
with the placeholder. If `EDGAR_IDENTITY` is already set in the environment,
drop the inline prefix.

If that block exits non-zero, `fetch` failed: report the error and the newest
snapshot date present in `snapshots/` for that ticker, and proceed only if the
user accepts a stale snapshot, passing that file explicitly as `--snapshot` to
both commands below. One snapshot file feeds every whale.

Only after the block above exits 0, or the user has accepted a stale snapshot:

```bash
WHALE_HOME="${WHALE_HOME:-$HOME/whale-panel}"
cd "$WHALE_HOME/whale_engine"
uv run whale panel TICKER            # offline, newest snapshot
```

`whale panel` prints JSON. Keep it: it is the source of the Panel section, the
engine count, the unanimity flag and the caveats. Then, for each whale in
`provenance.whales` whose row has `walked_away: false`, diagnose from the same
file, `provenance.snapshot`:

```bash
WHALE_HOME="${WHALE_HOME:-$HOME/whale-panel}"
cd "$WHALE_HOME/whale_engine"
uv run whale diagnose TICKER --whale buffett --snapshot <provenance.snapshot>   # also: graham, lynch, greenblatt
```

A walked-away whale gets no diagnose run: its panel row already carries its
`reason`. Each scored diagnose's `signal`, `confidence` and `score.total` match
its panel row. Its `dimensions.<dimension>.details` lines are the engine's
formatted figures, the only lines you quote outside the Panel section.

## 5. Report (what you may and may not say)

The panel JSON and the diagnose JSON are your only sources of figures. Print,
in this order:

0. **Header** — one line: `whale-panel skill v4 · panel_version <panel_version>`.
1. **Panel** — one line per whale, in `provenance.whales` order (buffett,
   graham, lynch, greenblatt), each opening with the bolded name, a space, an
   em dash and a space:
   - scored: `**Buffett** — <signal>, <confidence>/100 confidence, <score.total>/<score.max>: <one details line from that whale's diagnose, verbatim>.`
     When `score.max` is below `score.max_possible`, append before the full
     stop ` (<dimension> excluded: out of <score.max>, not <score.max_possible>)`,
     naming the diagnose dimension marked `excluded: true`.
   - walked away: `**Greenblatt** — walks away: <reason>.` A walk-away is a
     position, not an error; the panel proceeds over the whales that scored.

   Then the `engine_count` string, verbatim, on its own line
   (`Engine count: bullish N, neutral N, bearish N, walked away N`). When
   `unanimity_suspect` is `true`, this sentence on the next line, with the
   `data_quality_warnings[].code` values deduplicated in JSON order:
   `Unanimity flag: the engine marks this agreement suspect because the snapshot carries data-quality warnings (<codes>) — every rubric that scored read the same flagged input, and agreement on a flagged input is not independent confirmation; see the shared caveats.`
2. **Synthesis** — labelled slots, in this order, each opening with its label:
   - `Where the models agree:` the facts the scoring whales read the same way,
     attributed by naming the whales (`Buffett and Lynch read debt/equity 1.30`).
   - `Where they diverge:` every difference attributed to the *model* — the
     DCF, the Graham Number, the PEG, the earnings-yield hurdle — quoting
     details lines. When every scoring whale shares a signal, write this one
     sentence, naming the scoring whales' instruments:
     `The <instrument>, the <instrument> and the <instrument> each reach <signal> by a different route.`
     If a whale walked away, name why.
   - `The thread to pull:` the single input a reader would check first, named
     by the whale whose details line surfaced it. One or two sentences.
3. **Shared caveats** — opening with
   `Snapshot <provenance.snapshot>, fetched <provenance.snapshot_fetched_at>; fundamentals from <provenance.source.fundamentals>, market cap from <provenance.market_cap_source>.`
   Then one plain-English line per distinct warning code, quoting that
   warning's `message` for its figure (the staleness lag comes from the
   `fundamentals_stale_vs_price` message; the snapshot's age is its date).
   The last line is pinned:
   `These are mechanical rubrics plus narration, not investment advice.`
   That line is the last line of your output.

Narration rules:

- The `Engine count:` line is the only tally. Everywhere else, name the members:
  write `Buffett, Graham, Lynch and Greenblatt` where a count of whales would
  go, and the instruments by name where a count of models would go.
- Disagreement is the product: report each verdict as rendered, side by side.
- Write in plain English; the only engine identifiers that appear are the
  warning codes in the unanimity flag and caveats.
- A threshold is a figure only when a details line carries it; quote that line
  (`Margin of safety -73.6% vs Graham Number ✗ (+0)`).
- Dollar figures may be rounded to human scale ($12,679,000,000 → $12.68B).
  Ratios, scores and percentages stay exactly as printed.
- If `panel`, or a diagnose of a whale that scored, exits non-zero, print its
  stderr and stop. No partial panel. (A failed `fetch` is handled in step 4.)

## 6. Going further

Users who run Claude Code can open a session in `$WHALE_HOME`: the repo ships
`/buffett`, `/graham`, `/lynch`, `/greenblatt`, `/panel` and `/portfolio`
skills with full persona narration and a narration-contract test suite. Same
engine; the repo adds the voices.

Source, rubrics, tests and design records: https://github.com/philipbergman6-glitch/agents
