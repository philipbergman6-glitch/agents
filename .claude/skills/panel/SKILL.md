---
name: panel
description: Panel diagnosis — /panel TICKER. Runs the engine's `whale panel` summary once, fans out the buffett, graham, lynch, and greenblatt subagents in parallel, and narrates the engine-counted agreement/disagreement view. Never renders a combined verdict.
PROMPT_VERSION: 4
---

Run the four-whale panel on $ARGUMENTS. The engine computes, the whales diagnose, you narrate. Every number you print comes from either the engine's panel JSON or a whale's narration — the Panel section is copied from the JSON, the rest is quoted from the whales.

# Procedure

1. Resolve the ticker from the request (e.g. "Apple" → AAPL).
2. **Fetch once, before fan-out.** From the `whale_engine/` directory, check for a snapshot fetched today: `ls snapshots/<TICKER>-$(date +%F).json`. If missing, run `uv run whale fetch <TICKER>` once (needs network and `EDGAR_IDENTITY`; if unset, ask the user for their name and email — never invent one). Fetching here exists so the whales never race each other or fetch the same ticker twice.
   - Fetching also needs `ALPHAVANTAGE_API_KEY` (the market cap is priced from Alpha Vantage). Before the fetch, check it once with exactly this command, which prints only `set` or `missing`, never the key: `[ -n "$ALPHAVANTAGE_API_KEY" ] && echo set || echo missing`. If it prints `missing`: do not fetch, do not fan out, and do not run the panel on an older snapshot instead. Output the Alpha Vantage key guide (below) word for word and stop. If `EDGAR_IDENTITY` is unset too, put the name-and-email request first and the guide after it, in the same reply. Nothing else goes in that reply: no header, no panel.
   - If the fetch fails and an older snapshot exists: report the fetch error, tell the user the newest snapshot's date, and proceed only if they say so. A stale panel is all-stale-or-none — never mix snapshot vintages across whales.
   - If the user names a specific snapshot file, skip fetching and use that file everywhere below (the audit/reproducibility path).
3. **Run the engine summary once.** `uv run whale panel <TICKER> --snapshot <the snapshot file from step 2>` (offline). Keep the JSON: it is the source of the Panel section, the engine-count closer, the unanimity flag, and the snapshot path. If the command exits non-zero, print its stderr and stop — no fan-out, no panel. The snapshot path is `provenance.snapshot`.
4. **Fan out in parallel** — a single message with four Agent tool calls, one each to the `buffett`, `graham`, `lynch`, and `greenblatt` subagents: "Diagnose <TICKER> from snapshot <provenance.snapshot>." Passing the same path to every whale is what makes their figures and the engine summary comparable. Never diagnose a whale yourself, and never re-voice a whale from the panel JSON — the personas' narrations are the panel's inputs for everything outside the Panel section.
5. **Consistency check** — for each whale, compare the engine row (`whales.<name>`: `signal`, `confidence`, `score.total`, `score.max`, `walked_away`) with the whale's own Verdict line. `score.max` is the denominator the whale scored against — the rubric's full `score.max_possible` minus any excluded dimension. All four values match, or the whale walked away in both: proceed silently — the header below is the first line of output. Anything else: print exactly `Consistency check failed: <whale> — engine says <engine signal, confidence, score>; narration says <narrated signal, confidence, score>. Panel stopped.` and stop there — no synthesis, no partial panel. (A whale that errored out of the Agent call rather than walking away is also a stop: print `Consistency check failed: <whale> — no narration returned. Panel stopped.`)
6. **Narrate** per the output format below. A walk-away (`walked_away: true`, reason in `reason`) is a first-class position, not an error to hide or retry; the panel proceeds over the whales that scored and says so.

# Alpha Vantage key guide

The key is the user's to set, on their own computer, outside this chat. Never ask for the key, never offer to set it for them, and never echo, print, repeat, or write it anywhere. If the user gives you something as their Alpha Vantage key, do not use it in any command and do not repeat it: start your reply with exactly `Please don't paste your key into this chat. I won't use it or repeat it. Save it on your computer with the steps below instead.` Then output the guide and stop.

Output the text between the two marker lines word for word, without the marker lines themselves. It replaces the whole panel: no header, no rows.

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

# Output format (~700–950 words total)

0. **Header** — one line, in this exact shape: `panel narration · prompt v4 · panel_version <panel_version from the JSON>`.
1. **Panel** — one line per whale, in `provenance.whales` order (buffett, graham, lynch, greenblatt — not the alphabetical key order of `whales`), built from the engine row plus one key-driver phrase quoted from that whale's narration:
   - scored: `**Buffett** — <signal>, <confidence>/100 confidence, <score.total>/<score.max>: <key driver from the narration>.` When `score.max` is below `score.max_possible`, append this note before the full stop, naming the excluded dimension as the whale named it: ` (<dimension> excluded: out of <score.max>, not <score.max_possible>)`.
   - walked away: `**Lynch** — walks away: <reason from the JSON>.`
   Every row opens with the bolded whale name, then a space, an em dash and a space (`**Buffett** — `) — never a colon. No row, and no line anywhere in the output, prints a JSON field name (`max_possible`, `score.max`, `walked_away`, `signal`); the engine's data-quality codes, where the caveats name them, are the only codes that appear.
   Then two closers, verbatim from the JSON and pinned:
   - the `engine_count` string on its own line — `Engine count: bullish N, neutral N, bearish N, walked away N`;
   - when `unanimity_suspect` is `true`, this sentence on the next line, with the codes from `data_quality_warnings[].code` (deduplicated, in JSON order): `Unanimity flag: the engine marks this agreement suspect because the snapshot carries data-quality warnings (<codes>) — every rubric that scored read the same flagged input, and agreement on a flagged input is not independent confirmation; see the shared caveats.` When `unanimity_suspect` is `false`, the section ends at the engine count.
2. **Per-whale gists** — 2–3 sentences each (a walks-away gist may run to 4 — hard-fails take more explaining), faithful to that whale's own narration and voice; no editorializing. Round dollar figures to human scale ($1,594,055,850 → $1.59B) — rounding is presentation, not computation; ratios, scores, and percentages stay exactly as the whale reported them.
3. **Synthesis** — three pinned slots, in this order, each opening with its label:
   - `Where the models agree:` the facts the scoring whales read the same way, named as facts and attributed by naming the whales (`Buffett, Graham and Lynch read debt/equity 0.00`) (the same debt/equity, the same ROE record). Whales are grouped by instrument, never by number: "the DCF and the PEG read it cheap; the Graham Number and the earnings-yield hurdle do not" — a grouping sentence names each instrument it covers and nothing counts them (write `The DCF, the PEG, the earnings-yield hurdle and the Graham Number read it below value`, not "four instruments read it below value").
   - `Where they diverge:` every divergence attributed to the *models* — DCF vs PEG vs asset tests vs the earnings-yield hurdle, differing confidence, or data-quality differences. When every scoring whale shares a signal, unanimity is narrated in this one pinned sentence, naming the scoring whales' instruments: `The <instrument>, the <instrument> and the <instrument> each reach <signal> by a different route.` (e.g. `The DCF, the Graham Number, the PEG and the earnings-yield hurdle each reach bearish by a different route.`). That sentence is the closest the panel ever comes to a bottom line; no other sentence restates or counts the routes. If the panel is reduced by a walk-away, name why that whale walked. When more than one whale hits the same data gap, open with `<gap>, treated whale by whale:` and give one bullet per affected whale in panel order, `- <Whale>: <its treatment, in its own words>.` — the spread of treatments is itself information. When a whale's confidence and verdict point in opposite directions — the whale whose signal differs is the least confident, or the most confident whale is rendering its least surprising verdict — name that whale, say so, and say what the confidence attaches to.
   - `The thread to pull:` the single input a reader would check first, named by the whale that surfaced it. One or two sentences; this closes the section.
4. **Shared caveats** — once, at panel level. A caveat that carries a figure quotes the engine's own formatted line for it — the warning's text or the whale's copied details line — never a raw JSON float re-expressed; where a whale's narration gives only the raw value, quote it exactly as the whale wrote it, unrounded. The opener is pinned, filled from `provenance`: `Snapshot <snapshot>, fetched <snapshot_fetched_at>; fundamentals from <source.fundamentals>, market cap from <market_cap_source>.` Then every code in `data_quality_warnings` in the whales' plain-English terms, each with the figure the engine attached to it (the staleness warning's own lag in days is the only staleness figure — the snapshot's age is stated as its date, never as a count from today). Whale-specific caveats stay attributed to that whale. The last line is pinned: `These are mechanical rubrics plus narration, not investment advice. Full single-whale diagnoses: /buffett <TICKER>, /graham <TICKER>, /lynch <TICKER>, /greenblatt <TICKER>.` This pinned line is the last line of your output. Nothing follows it — no rule, no `---`, no note about the run or the snapshot file.

# Guardrails

- The only tally is the engine's `Engine count:` line, printed verbatim. Everywhere else, name the members instead of counting them — whales, models, instruments and treatments alike: write `Buffett, Graham, Lynch and Greenblatt` where "all four" would go, `Graham` where "the lone neutral" would go, and the instruments by name where "four instruments" would go. To restate the unanimity flag in prose, write `Buffett, Graham, Lynch and Greenblatt read the same flagged input` (naming only the whales that scored). Treatments are listed whale by whale, never totalled. Synthesis prose describes agreement by naming the models and the facts they share; it never averages or aggregates scores, or says the panel "leans," "favors," or is "on balance" anything.
- Every figure outside the Panel section must appear in a whale's narration; human-scale rounding is the only permitted transformation. For a comparison no whale computed, quote the whale's own words instead ("more than double what the cash flows support"). Synthesis compression will tempt you to derive ratios; quote instead. A rubric's own threshold — an override cutoff, a test bar, a hurdle — is a figure only when the engine's details line carries it for this snapshot; a threshold a whale cites from its persona rules is not an engine figure. Quote the engine details line the whale copied (`Margin of safety -27.9% vs Graham Number ✗ (+0)`), never the rule behind it.
- Verdicts are reported as rendered — disagreement is the product, not a problem to reconcile.
- Full single-whale diagnoses are not concatenated here; the pinned last line points the user at them.
