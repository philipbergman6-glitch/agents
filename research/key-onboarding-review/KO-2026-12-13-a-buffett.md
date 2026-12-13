# (a) `/buffett KO`, key unset

Recorded 2026-12-13 from a fresh headless process in the #138 worktree (prompt versions: buffett/graham/lynch v2, greenblatt v3, portfolio v2, panel v4): `env -u ALPHAVANTAGE_API_KEY ZDOTDIR=<empty dir> claude -p "/buffett KO"`, `--output-format stream-json`. `ZDOTDIR` points zsh at an empty directory so it does not re-source `~/.zshenv`, which would otherwise put the key back into every Bash call; `EDGAR_IDENTITY` is inherited unchanged.

Turns: 2. Tool calls below are every call the session made, main loop and subagents; Bash output is clipped at 40 lines. Absolute paths are shortened to repo-relative.

## Tool calls

**main · Agent → `buffett`**: 'Diagnose KO.'

**subagent · Bash**

```
echo "WED=${WHALE_ENGINE_DIR:-} BED=${BUFFETT_ENGINE_DIR:-}"; ls -d whale_engine; ls whale_engine/snapshots/ | grep '^KO' ; date +%F; [ -n "$ALPHAVANTAGE_API_KEY" ] && echo set || echo missing; [ -n "$EDGAR_IDENTITY" ] && echo edgar_set || echo edgar_missing
```

Output:

```
WED= BED=
whale_engine
KO-2026-07-27.json
KO-2026-08-04-filings.md
KO-2026-08-04.json
KO-2026-10-13.json
2026-12-13
missing
edgar_set
```

## Final reply (verbatim)

````markdown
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
````
