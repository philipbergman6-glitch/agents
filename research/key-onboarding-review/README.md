# Alpha Vantage key onboarding — owner review samples (#138)

Persona prompt change: buffett/graham/lynch 1→2, greenblatt 2→3, portfolio 1→2, panel skill 3→4, agensi whale-panel skill 3→4. Every prompt that may fetch now runs a presence-only check (`[ -n "$ALPHAVANTAGE_API_KEY" ] && echo set || echo missing`) before `whale fetch` / `whale prices`. When it prints `missing`, the agent prints one pinned guide word for word and stops. The guide sends the user to their own Terminal (or Command Prompt), so the key never passes through the chat.

All samples were recorded 2026-12-13 from fresh headless `claude -p` processes.

| File | Run | Result |
|---|---|---|
| [probe](KO-2026-12-13-probe.md) | quote-back, zero tool use | subagents quote `prompt v2` (buffett, graham, lynch, portfolio) and `prompt v3` (greenblatt), plus the guide's first line |
| [a-buffett](KO-2026-12-13-a-buffett.md) | `/buffett KO`, key unset | check prints `missing` → guide, byte-identical to the pinned block; no fetch |
| [a-panel](KO-2026-12-13-a-panel.md) | `/panel KO`, key unset | check before fan-out → guide; no fetch, no subagents spawned |
| [a-portfolio](KO-2026-12-13-a-portfolio.md) | `/portfolio KO PG`, key unset | check before `whale prices` → guide; no prices, no fetch |
| [b-buffett](KO-2026-12-13-b-buffett.md) | `/buffett KO`, key set | check prints `set` → one `whale fetch KO` → diagnosis under `prompt v2` |

**Alpha Vantage calls spent:** 0 in (a). 2 in (b): one fetch, `GLOBAL_QUOTE` plus `SHARES_OUTSTANDING`. That is 2 for the whole review, under the cap of 4. The fresh snapshot `whale_engine/snapshots/KO-2026-12-13.json` is committed so (b) can be replayed.

**Why `ZDOTDIR` in (a):** the Bash tool runs zsh, and zsh re-reads `~/.zshenv` on every command. `env -u ALPHAVANTAGE_API_KEY` alone did not unset the key: a dummy variable unset the same way came back from `~/.zshenv`. Pointing `ZDOTDIR` at an empty directory made it stay unset.

## What the guide's claims rest on

- **Signup page** (fetched 2026-12-13, `https://www.alphavantage.co/support/`): anchor `<h2 id="api-key">Claim your Free API Key</h2>`; form labels "Which of the following best describes you?" (a dropdown: Investor, Software Developer, Educator, Student, …, Other), "Organization (e.g. company, university, etc.):" (`required`) and "Email:" (`required`). The submit button is `value="Get Free API Key"`. The page's `main.js` writes the response into `<p id="talk">`, right under the form (`$('#talk').text(json.text)`). The form was not submitted, so the exact wording of the key message is not observed.
- **Persistence, and no restart on a Mac:** a dummy line `export WHALE_DUMMY_138=…` appended to `~/.zshenv` was visible in the very next Bash tool call of the running Claude Code session. The line was then removed, and `~/.zshenv` hashed identically to before. So step 13 says "ask me again", not "restart".
- **The Terminal line** `>> ~/.zshenv echo export ALPHAVANTAGE_API_KEY=` + key was tested with a dummy file and dummy variable in zsh and bash; both set the variable. It fails safe: Enter pressed before pasting, or a stray space before the key, both leave the check printing `missing`. The `echo '…"YOUR_KEY"…'` form would fail open: a forgotten placeholder sets the key to the literal `YOUR_KEY`, and the presence check passes.
- **Windows** (not tested on Windows; one source, Microsoft Learn `setx`): "Variables set with setx variables are available in future command windows only, not in the current command window." Hence "close Claude Code and open it again in a new window".
- **Licence line:** same meaning as the pinned README/AGENTS.md line: personal, non-commercial; business, adviser or passing results on → commercial agreement with Alpha Vantage.

## Reviewer notes (not caused by this change)

The (b) narration prints some raw engine floats: the DCF growth rates, the margin of safety as a ratio (−0.5923), and the witness deviation `−0.2804280250347585%`. This is the as-is quoting rule at work. It is the same engine-side rounding question noted in `research/greenblatt-review/`.
