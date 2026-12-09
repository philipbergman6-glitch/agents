# Market-cap price source after the Cboe block (#134) — research

Researched 2026-12-09 (single agent: live HTTP probes from 4 vantage classes, browser
network capture, ToS/primary-doc pulls, one live Alpha Vantage pilot). Docs only — no
engine change. Follows `research/market-cap-sourcing-2026.md` (#45/#50, the Cboe
decision) and `research/price-history-vendor-2026.md` (Alpha Vantage for weekly closes).

Labels: **OBSERVED** = I saw it in an HTTP response / file today; **INFERRED** = reasoned
from observed facts; **ASSUMED** = not checked. "Unknown" where I could not establish it.

## Summary

- **The block is global, not this network.** `cdn-api.cboe.com/api/global/delayed_quotes/…`
  answered **403** to every non-browser client from **21 vantages** — this machine (4 UA
  variants), Anthropic's WebFetch servers, and 18 check-host.net nodes in 15 countries
  including Los Angeles, Dallas and Atlanta. A real Chrome (Playwright) **on this same
  machine and IP** got **200** from the identical URL. So it is not IP reputation; it
  is a Cloudflare rule that tells browsers from scripts. (OBSERVED)
- **Cboe now says in writing that our use is prohibited.** Every Cboe quote page
  (OBSERVED live DOM and server HTML, 2026-12-09):
  > "It is strictly prohibited to download delayed quote table data from this web site
  > by using auto-extraction programs/queries and/or software. Cboe will block IP
  > addresses of all parties who attempt to do so. … Downloading this data in any other
  > way than by manual ticker symbol entry is strictly prohibited."

  Cboe's site terms also bar "forg[ing] headers or otherwise manipulat[ing] identifiers
  in order to disguise the origin". The header workarounds other projects use
  (`Referer: https://www.cboe.com/`, a full browser header set) are therefore
  **off the table** for a sold product. I did not test them, on purpose.
- **No keyless source is both technically reachable and permitted.** Stooq is behind a
  proof-of-work wall (OBSERVED again today). Nasdaq's API resets non-browser clients and
  its ToS forbids "any process, whether automated or manual, to capture data". Yahoo's
  ToS forbids automated collection. Neither NYSE nor the SEC offers a public price
  feed. IEX Cloud closed on 2024-08-31.
- **Recommendation: Alpha Vantage `GLOBAL_QUOTE`** (free tier, end-of-day close +
  `latest trading day`). Reasons:
  - It is already a dependency (`ALPHAVANTAGE_API_KEY`, `prices.py`).
  - Automated access is the product itself: it is an API, and its ToS has no
    anti-automation clause.
  - It returns a date for the 5-day staleness rule.
  - It costs 1 of the 25 free daily requests per fetch.
  - Pilot (OBSERVED): KO `05. price` **97.05** for 2026-12-08 is **identical** to the
    `close` 97.05 in Cboe's own JSON (captured via the browser) for the same session.

  Trade-off: `whale fetch` stops being keyless. Every client needs an Alpha Vantage key,
  and the 25/day budget is shared with `whale prices`.
- **Owner must sign:** this is a methodology change for every **new** snapshot's
  `market_cap`. Existing snapshots and goldens stay byte-identical. Each snapshot pins its
  own `market_cap_source` and `price_reference`. Goldens already span two sources today:
  the `*-2026-07-27` snapshots carry `yfinance:fast_info.market_cap`, and the `-08-04` and
  `-10-13` snapshots carry `derived:cboe.close@…`.

## Q1 — network-specific or global?

Hypothesis: a site-wide Cloudflare bot rule on the new API host. What would disprove
it: any non-browser vantage getting 200, or a browser on this IP getting 403.
Neither happened. Alternative explanation considered: datacenter-IP reputation. It is
refuted for this machine by the same-IP browser 200. It cannot be ruled out for the
check-host and WebFetch nodes alone, but those still agree with the conclusion.

| # | Vantage | URL | Result (OBSERVED, 2026-12-09 ~12:24–12:35 UTC) |
|---|---|---|---|
| 1 | This machine, curl, engine UA `whale-engine snapshot fetch` | `https://cdn.cboe.com/api/global/delayed_quotes/quotes/KO.json` | **307** → `https://cdn-api.cboe.com/api/global/delayed_quotes/quotes/KO.json`, `server: cloudflare`, `cf-ray: a673fcf6ba420c79-<colo>` |
| 2 | same | `https://cdn-api.cboe.com/…/quotes/KO.json` | **403**, `<title>Attention Required! \| Cloudflare</title>`, "Sorry, you have been blocked", `cf-ray: a673fcf89abee1f9-<colo>` |
| 3 | same | `cdn.cboe.com/…/quotes/AAPL.json` → `cdn-api…/AAPL.json` | 307 (`cf-ray a673fcfa1ac8f31b-<colo>`) → **403** same Cloudflare block page (`cf-ray a673fcfb8ccadf81-<colo>`) |
| 4 | This machine, curl, Chrome 131 UA | `cdn-api…/quotes/KO.json`, `…/options/KO.json`, `cdn-api.cboe.com/` | **403** ×3 (`cf-ray a673fd230a741a5e-<colo>`, `a673fd248ed9e6f0-<colo>`, `a673fd260cbee21d-<colo>`); `cdn-api.cboe.com/robots.txt` also 403 |
| 5 | This machine, curl, Chrome UA | `https://www.cboe.com/` | **200** "Cboe Global Markets" (`cf-ray a673fd2a3feafb98-<colo>`) |
| 6 | This machine, curl | `https://cdn.cboe.com/resources/membership/Subscriber_Agreement.pdf` | **200** — the old host still serves static files; only `/api/` is redirected |
| 7 | This machine, curl | `cdn.cboe.com/api/global/us_indices/daily_prices/SPX_History.csv` | 307 → cdn-api (so every `/api/global/*` path moved, not just quotes) |
| 8 | This machine, curl | `www.cboe.com/delayed_quotes/ko` | 307 → `/data/quotes/ko` → `/data/quotes/ko/dashboard` (200) — site reorganised |
| 9 | **Playwright Chrome, same machine/IP** | page `www.cboe.com/data/quotes/ko/dashboard`; XHR `https://cdn-api.cboe.com/api/global/delayed_quotes/quotes/KO.json` | **200** `application/json`. Request headers seen: `referer: https://www.cboe.com/`, Chrome UA, `sec-ch-ua*`. Response: `access-control-allow-origin: https://www.cboe.com`, `cf-ray a673fe300abfe280-<colo>`, CloudFront origin. Body schema **unchanged** from the July probe (`data.close` 97.05, `prev_day_close` 96.34, `last_trade_time` "2026-12-08T15:59:59"). Page also called `quotes/_SPX.json`, `historical_data/KO.json`, `charts/intraday/KO.json`, `www-api.cboe.com/delayed_quote/api/v2/chart/KO/intraday` — all 200. |
| 10 | **WebFetch (Anthropic servers)** | `cdn.cboe.com/…/quotes/KO.json` | 307 → `cdn-api.cboe.com/…/KO.json` |
| 11 | same | `cdn-api…/quotes/KO.json`, `cdn-api…/quotes/AAPL.json` | **403** ×2 (the tool does not return the body, so the Cloudflare title is unverified here) |
| 12 | **check-host.net**, 12 nodes (DE, ES, HU, IL, IN, IR, PL, TR, UA×2, UK, US-Dallas) — report `check-host.net/check-report/5df5382bk8ab` | `cdn-api…/quotes/KO.json` | **403 "Forbidden" on 12/12** (Cloudflare IPs 104.19.183/184.30) |
| 13 | check-host.net, 6 nodes (US-Los Angeles, US-Dallas, US-Atlanta, CH, FR, JP) — `5df53b45k939` | `cdn-api…/quotes/AAPL.json` | **403 on 6/6** |
| 14 | check-host.net control, 6 nodes (BR, DE, ID, IT, SE, TR) — `5df5383fk5d3` | `https://www.cboe.com/` | 200 on 5/6 (ID connect timeout) |

Egress note: Cloudflare's trace (`/cdn-cgi/trace`) for this machine reads `colo=<redacted>`,
`warp=off`, with a non-US `loc`. Every row above, plus the US check-host nodes, says
geography is not the discriminator.

**Did Cboe announce it?** I found no Cboe notice of the US API move or block
(WebSearch on cboe.com, 2026). The one 2026 Cboe release note found is Europe-only
(Cboe Europe delayed transparency feed). Third-party evidence:

- davdunc/tradekit #55 (opened 2026-11-22) — I read it. It dates the 307 to
  "about 2026-09-23". It reports "Several open-source projects started getting the same
  403 from `cdn-api.cboe.com` around 2026-11-19/20". It also says "The block is
  Cloudflare's firewall *block* page, not a browser challenge". Its maintainer chose
  licensed sources and "records why it isn't worked around".
- Other GitHub repos (mango-landing #6, gex #3, spx-0dte-tracker #1; titles and
  excerpts seen through search only) report the same date and the Referer and
  browser-header workarounds.

Our own data agrees with that timeline. The engine's `urllib` follows a 307, and the
last Cboe-sourced snapshots are dated 2026-10-13 (`derived:cboe.close@2026-10-12T…`).
That means the redirect alone did not break us; the 403 did. (INFERRED)

**Was `cdn.cboe.com/api/global/delayed_quotes` ever official or public?** No
documentation found. The July research already called it "an *undocumented* endpoint
backing Cboe's own quote pages". The CORS header `access-control-allow-origin:
https://www.cboe.com` (OBSERVED, row 9) says it is meant for Cboe's own front end.

**Cboe terms (primary):**

- Quote-page notice — OBSERVED in the live DOM and server HTML of
  `www.cboe.com/data/quotes/ko/dashboard`, quoted in the Summary.
  - When was it added? **Unknown.** The string is *absent* from the Wayback server
    HTML of `/delayed_quotes/spy/quote_table/` captured 2024-12-31 and 2026-04-22.
    Those pages render client-side, so absence there is inconclusive. Weak signal
    that the notice is new with the `/data/quotes/` redesign. (INFERRED, single source:
    Wayback.)
- Terms and Conditions for Use of Cboe Websites (`https://www.cboe.com/terms`, "Last
  Updated: November 16, 2022"; WebFetch returns ≤125-char fragments):
  - "You may view, print and download one copy of the Materials for your personal
    non-commercial use"
  - "You may not otherwise copy, reproduce, alter, store either in hard copy or in an
    electronic retrieval system"
  - "forge headers or otherwise manipulate identifiers in order to disguise the origin"
    (prohibited conduct)
  - "Access to and use of a Website may be restricted to authorized users."
- Use of Cboe Content (`https://www.cboe.com/use-of-content`): "You are not approved to
  use Cboe Content until a license agreement has been signed by both you and Cboe."
- Disclaimers (`https://www.cboe.com/us_disclaimers/`, re-confirmed): "No data, values, or
  other content … may be … reproduced, or distributed in any form or by any means, or
  stored in a database or retrieval system, without the prior written permission of Cboe."
- Advisory C2026013000 ("Advisory Notice Regarding Use of Cboe Data in Artificial
  Intelligence", PDF dated 2026-01-30): "All Data Recipients and Data Users are
  responsible for procuring the required licenses to facilitate the use of and access
  to Cboe Data."
  - It is addressed to GDA licensees. tradekit #55 links it to the block; I treat that
    link as **speculation**. Its relevance is only that this engine is an AI-agent
    product consuming Cboe data. (INFERRED)

**Q1 verdict:** global, deliberate, and now explicitly prohibited. Cboe is gone as an
automated source. No retry, header or host change is legitimate. The licensed route is
Cboe DataShop or market-data sales; per-client cost is unknown.

## Q2 — replacement options for one recent delayed close

Need: one recent close per ticker, a trade date for `QUOTE_STALENESS_DAYS = 5`, fetched
from the **client's** machine, permitted under the provider's terms for automated use,
pinnable in a snapshot.

| Source | Key? | ToS (URL + quoted line) | Limit | Timestamp field | Automated / commercial OK? | Client cost | Verdict |
|---|---|---|---|---|---|---|---|
| **Alpha Vantage `GLOBAL_QUOTE`** | yes, free, email-only (already `ALPHAVANTAGE_API_KEY`) | alphavantage.co/terms_of_service §2a: "for personal, non-commercial use, unless you and Alpha Vantage have agreed otherwise in writing"; commercial = "beyond investment analysis, research, testing, monitoring, and any other activities that are private and individual in nature", or "on behalf of a corporation, firm…", or affiliated with "investment advisor … money manager…". No anti-automation, storage or redistribution clause (full PDF read). | 25/day + ~1 req/s burst (OBSERVED in `Information` body today) | `07. latest trading day` (date) | Automation: yes (it is an API). Commercial: individual clients yes; firms and advisers need an AV commercial plan | $0 individual; premium from $49.99/mo | **RECOMMEND** |
| Alpha Vantage `TIME_SERIES_DAILY` (compact) | same key | same ToS; docs: "raw (as-traded) daily time series"; "full" outputsize premium-only | same | `3. Last Refreshed` + bar date | same | $0 | Usable fallback; `4. close` = 97.05 for KO 2026-12-08 (OBSERVED). 100 bars for 1 number — GLOBAL_QUOTE is simpler |
| Alpha Vantage `TIME_SERIES_WEEKLY_ADJUSTED` (existing price snapshots) | same | same | same | weekly bar date | — | $0 | **Reject reuse.** `prices.py` stores only *completed* weeks (up to ~9 days old Mon–Fri), which fails the 5-day rule. Adjusted ≠ as-traded for history. Couples two methodologies. |
| Cboe `cdn-api` (status quo) | no | quote-page notice: "Downloading this data in any other way than by manual ticker symbol entry is strictly prohibited"; terms: no "forg[ing] headers" | 403 to all scripts | `last_trade_time` | **No** (blocked + prohibited) | — | **Retire** (keep code path out) |
| Cboe licensed (DataShop / GDA) | contract | "You are not approved to use Cboe Content until a license agreement has been signed" | n/a | n/a | yes, under licence | unknown; per-client exchange licensing | Not practical for a per-client CLI |
| Nasdaq `api.nasdaq.com/api/quote/{T}/info` | no | nasdaq.com/legal ("Last Updated: May 11, 2026"): "Not access or use the Service, or any process, whether automated or manual, to capture data or content from the Service or circumvent any mechanisms…"; licence "solely for your personal, non-commercial use" | engine/curl UA: HTTP/2 `INTERNAL_ERROR` reset (OBSERVED); Chrome UA: 200 | `secondaryData.lastTradeTimestamp` "Closed at Dec 8, 2026 4:00 PM ET" (prose) | **No** | — | Reject. Also its close 97.03 is a Nasdaq last sale, not the consolidated 97.05 (OBSERVED) |
| NYSE | — | No public quote API found; NYSE Online Tools Terms (PDF) not read (UNVERIFIED); NYSE vendor guide requires licensing for quote redistribution | — | — | No (no API) | — | Reject |
| IEX Cloud | — | Shut down 2024-08-31 (Tiingo blog, Massive blog — secondary, no IEX primary found) | — | — | — | — | Gone |
| Stooq | no | stooq.com/terms.html §5.3 "Redistribution … not allowed without the consent of Stooq" (July doc) | JS SHA-256 proof-of-work wall on `/q/d/l/` (OBSERVED again today); `/q/l/` 404 | CSV date | No (actively blocked) | — | Reject (unchanged since July) |
| SEC EDGAR | yes (UA identity) | EDGAR APIs list submissions and XBRL facts only — no prices (sec.gov EDGAR API page) | 10 req/s | n/a | n/a | $0 | **No price exists.** `dei:EntityPublicFloat` = "aggregate market value … held by non-affiliates … as of the last business day of the registrant's most recently completed second fiscal quarter": annual, up to ~18 months stale, excludes affiliates. Not a market cap. |
| Tiingo (IEX/EOD) | yes, free | app.tiingo.com/tos §1.6(a), free plans: "you may not write, save, archive, back up, or otherwise retain Tiingo Data in any persistent or durable storage" (price-history doc) | 1,000/day | `date` | Snapshot pinning violates free ToS | $0 / $30+ | Reject |
| Massive (ex-Polygon) prev-close | yes | market-data terms: "strictly for display use only"; individuals "personal, non-business use" (price-history doc) | free 5/min (July); Dec 2026 pricing page server HTML shows only paid plans — free tier UNVERIFIED | `t` (ms epoch) | Pinning ≠ display; doubtful | $0? / $199/mo Stocks Advanced "Individual use only" (OBSERVED) | Reject |
| FMP | yes | "may not copy or download any content… except with the prior written approval of FMP"; bars "software products, or applications designed for utilization by multiple individuals" (price-history doc) | 250/day | `timestamp` | No | $0 | Reject |
| Finnhub `/quote` | yes | finnhub.io/terms-of-service: "All plan listed on Finnhub website is strictly for personal use unless explicitly stated otherwise"; "not redistribute or share access to data or derived results"; "All data must be deleted should your subscription to that data ends" | free limit UNVERIFIED (pricing page did not render) | `t` (epoch) | Personal only; delete-on-end conflicts with pinned snapshots | $0 | Reject |
| yfinance (Yahoo) | no | legal.yahoo.com otos §2(d)(9) (cited as §2.4(ix) in July): "access or collect data … from our Services using any automated means"; §2(e) "may not access or reuse the Services … for any commercial purpose" | unofficial | `regularMarketTime` | **No** | — | Reject as primary. Note: today's optional *witness* is itself a per-se ToS breach — flag for a follow-up decision |

### Per-option notes

**Alpha Vantage `GLOBAL_QUOTE` (OBSERVED, 2026-12-09 12:27 UTC; key read from env,
never printed):**

- KO: `05. price` "97.0500", `07. latest trading day` "2026-12-08", `08. previous close`
  "96.3400". This **exactly matches** Cboe's browser JSON: `close` 97.05,
  `prev_day_close` 96.34, `last_trade_time` 2026-12-08T15:59:59. That is two independent
  sources for the same consolidated close.
- AAPL: price "354.0500", latest trading day "2026-12-08".
- Docs: "by default, the quote endpoint is updated at the end of each trading day for all
  users"; realtime or 15-min delayed needs `entitlement=` plus premium. That suits us:
  we want a close, not a live print. Doc-only, single source; consistent with the
  observed previous-session date.
- Failure mode reconfirmed: a second call within ~1 s returned HTTP 200 with
  `{"Information": "… spread out your free API requests more sparingly (1 request per
  second) … free key rate limit (25 requests per day) …"}`. `prices.py` already handles
  this: `_MESSAGE_KEYS`, `BURST_PAUSE_SECONDS`, and key never echoed. The quote stage
  must reuse that code, not re-implement it.
- Budget: 1 call per `whale fetch`. A `/panel` uses one snapshot, so 1 call. A
  15-ticker `/portfolio` refresh uses 15. Fetching ten new names and refreshing a basket
  on the same day can exceed 25. It hard-fails with a vendor message; it never
  degrades silently. (INFERRED from code + limits)
- Licence posture equals the Cboe posture we already accepted in July ("personal,
  non-commercial use by a Non-Professional Subscriber"), with one improvement: automated
  access is the sanctioned channel. Firms and advisers are "commercial" under §2a(ii)/(iv)
  and need their own AV arrangement. The price-history doc's distro guidance already
  says this. This is a ToS reading, not legal advice.

**Nasdaq** is the closest keyless analogue to old Cboe, and it fails the same two ways
now. It is technically gated (connection reset unless browser-like) and its ToS
explicitly prohibits automated capture.

## Q3 — recommendation, code-ticket scope, owner decision

**Recommendation.** Replace the Cboe stage with Alpha Vantage `GLOBAL_QUOTE` as the sole
automated price source. Keep `--market-cap` as the manual escape hatch. No keyless
fallback, and no Cboe workaround.

Alternatives weighed:

- **(a) Manual-only** (`--market-cap` required on every fetch). Zero ToS risk, but every
  snapshot becomes `manual:owner-supplied` and triggers `market_cap_manual_unverified`
  WARN, so the derived-cap ±10% `price_reference` check never runs. Bad UX for clients;
  keep it as the escape hatch only.
- **(b) Add a `--price VALUE` override** (price × EDGAR shares, provenance
  `manual-price:owner-supplied@<date>`). It keeps the derived-cap validation and is much
  easier for a human to supply than a market cap. Worth considering as an addition to the
  recommendation, not a replacement; the owner decides.
- **(c) Paid feed** (EODHD $19.99/mo, AV premium). Only needed if AV free breaks.

**Code-ticket scope** (for a separate ticket; nothing changed here):

- `whale_engine/src/whale_engine/fetch.py`
  - Retire `CBOE_QUOTE_URL` (l.192), `_cboe_get_json` (l.420), `_fetch_cboe_close`
    (l.431).
  - Add an AV quote seam plus parser: hard-fail on missing key, on `Information`/`Note`/
    `Error Message`, on non-positive `05. price`, on unparseable `07. latest trading day`,
    and on age > `QUOTE_STALENESS_DAYS` (keep 5; the rule already works at date
    granularity — `str(last_trade)[:10]`, l.466).
  - Every error still names `--market-cap`.
  - Update the module docstring (l.1–19) and the comments at l.189–191.
- `_derive_market_cap` (l.1365–1413) changes:
  - `market_cap_source`, e.g. `derived:alphavantage.global_quote.price@2026-12-08x<shares_source>`.
    It drops the time-of-day the Cboe string carried, because AV gives a date only.
  - `market_data_source`, e.g. `alphavantage:GLOBAL_QUOTE (keyed, end-of-day close)`.
  - `price_reference.source` becomes `alphavantage:global_quote`, and
    `price_field` becomes `05. price`.
  - Decide whether to keep the key name `last_trade_time` (holding a date) or add
    `latest_trading_day`. Validation reads only `price` and `shares`
    (`validation.py` ~l.402–420), so either is safe for old snapshots.
- Reuse `prices.py` helpers (`_require_api_key`, `_vendor_message`, never-echo error
  path). `_require_api_key` must not run on the `--market-cap` path or on
  `--sector-only`.
- Tests:
  - `tests/test_market_cap.py`: 7 Cboe unit tests (l.32–90) re-pointed to the AV seam,
    with the payload shape pinned from today's KO response.
  - `tests/test_fetch_snapshot_e2e.py` l.146 seam patch and l.184
    `startswith("derived:cboe.close@")`.
  - `conftest.py` `_no_network` docstring.
  - New cases: missing key, `Information` body, rate-limit body, stale date.
  - Tests that read pinned snapshots must **not** change (`test_narration_contract.py`
    l.108/291 assert the 2026-10-12 Cboe string from a pinned snapshot; leave it).
- Comment-only mentions of Cboe: `validation.py` l.36, 49, 65; `__init__.py` l.3;
  `cli.py` l.3 and l.254 (`--market-cap` help "skips the Cboe quote").
- Docs:
  - `README.md` l.107 and l.123.
  - `AGENTS.md`: `whale fetch` now "needs `EDGAR_IDENTITY` and `ALPHAVANTAGE_API_KEY`".
  - `agensi/whale-panel/SKILL.md` l.16. Already wrong today: it says "Cboe, falling back
    to yfinance"; there is no fallback.
  - Distro key-signup docs.
  - Add a one-line "why Cboe is not worked around" note in `fetch.py`, the way tradekit
    did.

**Determinism and provenance (OBSERVED in code and snapshots):**

- `market_cap`, `market_cap_source`, `source.market_data`, `price_reference` and
  `market_cap_check` are written into each snapshot JSON at fetch (`_assemble_snapshot`).
  Diagnose and validation read only the stored values, so a source change cannot alter
  any existing snapshot.
- Precedent: the July switch (commit `01b8c84`, #50) left 19 tracked snapshots on
  `yfinance:fast_info.market_cap`. Goldens still read them
  (`conftest.SNAPSHOT_DATE = "2026-07-27"`; `KO-2026-07-27.json` →
  `yfinance:fast_info.market_cap`), next to Cboe-sourced `-08-04`/`-10-13` goldens.
- That commit bumped no `rubric_version`, because scoring was unchanged. The same holds
  here: **no rubric bump is needed. The owner's signed decision on this doc/issue is the
  versioning record.** (INFERRED from precedent; the owner may choose otherwise.)
- Success check for the ticket: `uv run pytest` passes with **zero** diffs under
  `tests/golden/` and `snapshots/`.

**Decisions needed from the owner:**

1. Approve Alpha Vantage `GLOBAL_QUOTE` (end-of-day close) as the market-cap price source
   for new snapshots. This is a methodology change: new caps are priced at the prior
   session's close by AV instead of Cboe's close.
2. Accept that `whale fetch` now **requires** `ALPHAVANTAGE_API_KEY` per client, and
   shares the 25/day free budget with `whale prices`.
3. Confirm the policy: **no** Cboe header or Referer workaround. Cboe's terms bar header
   forgery, and its quote pages bar non-manual download.
4. Optional: add `--price VALUE` (alternative b).
5. Follow-up, out of scope here: the yfinance *witness* is itself a Yahoo §2(d)(9)
   automated-access breach. Decide whether to keep it, or to cross-check the AV close
   against nothing (WARN-only, like today's witness-absent path).

## Facts single-sourced or unverified

- Block start ~2026-11-19/20 and the 307 since ~2026-09-23: third-party GitHub reports
  only (read tradekit #55 directly; others via search excerpts). No Cboe announcement
  found.
- When Cboe added the "auto-extraction" notice: unknown (Wayback only, inconclusive).
- Whether Cloudflare keys on Referer, header set, or TLS/JS fingerprint: unknown. I did
  not test spoofing, on purpose.
- AV free `GLOBAL_QUOTE` = end-of-day: AV docs only, consistent with the observed date.
- IEX Cloud shutdown date: vendor blogs (Tiingo, Massive), no IEX primary.
- Massive free-tier status in Dec 2026, Finnhub free limits, NYSE site terms text:
  UNVERIFIED.
- The Cboe AI advisory as the *cause* of the block: speculation (tradekit's), not
  established.

## Sources (accessed 2026-12-09)

- Live probes: `https://cdn.cboe.com/api/global/delayed_quotes/quotes/{KO,AAPL}.json`,
  `https://cdn-api.cboe.com/api/global/delayed_quotes/{quotes,options}/KO.json`,
  `https://www.cboe.com/`, `https://www.cboe.com/data/quotes/ko/dashboard` (curl, WebFetch,
  Playwright network capture)
- check-host.net reports: https://check-host.net/check-report/5df5382bk8ab ,
  https://check-host.net/check-report/5df53b45k939 , https://check-host.net/check-report/5df5383fk5d3
- Cboe Terms and Conditions for Use of Cboe Websites — https://www.cboe.com/terms
- Use of Cboe Content — https://www.cboe.com/use-of-content
- Cboe disclaimers — https://www.cboe.com/us_disclaimers/
- Cboe Advisory C2026013000 — https://cdn.cboe.com/resources/market_data/2026/Guidance-Regarding-Use-of-Cboe-Data-in-AI-Solutions.pdf
- Cboe Europe delayed-feed release note — https://cdn.cboe.com/resources/release_notes/2026/CBOE-Europe-Announces-New-Delayed-Data-Feed.pdf
- Wayback: https://web.archive.org/web/20241231175040/https://www.cboe.com/delayed_quotes/spy/quote_table/ ,
  https://web.archive.org/web/20260422202213/https://www.cboe.com/delayed_quotes/SPY/quote_table/
- davdunc/tradekit #55 — https://github.com/davdunc/tradekit/issues/55 (also, via search
  only: jbrz0/mango-landing #6, mikeli008008/gex #3, stocastico1993/spx-0dte-tracker #1)
- Alpha Vantage ToS — https://www.alphavantage.co/terms_of_service/ ; docs —
  https://www.alphavantage.co/documentation/ ; live `GLOBAL_QUOTE`/`TIME_SERIES_DAILY`
  responses
- Nasdaq legal — https://www.nasdaq.com/legal ; live `https://api.nasdaq.com/api/quote/KO/info?assetclass=stocks`
- Yahoo ToS — https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html
- Finnhub ToS — https://finnhub.io/terms-of-service
- Massive pricing — https://massive.com/pricing
- SEC EDGAR APIs — https://www.sec.gov/search-filings/edgar-application-programming-interfaces ;
  `dei:EntityPublicFloat` definition — https://www.calcbench.com/element/EntityPublicFloat ;
  17 CFR 240.12b-2 — https://www.law.cornell.edu/cfr/text/17/240.12b-2
- IEX Cloud shutdown — https://www.tiingo.com/blog/iex-cloud-alternatives/ ,
  https://massive.com/blog/iex-cloud-migration-guide
- NYSE vendor guide (licensing) — https://www.nyse.com/publicdocs/ctaplan/notifications/trader-update/NYSE%20Market%20Data%20Vendor%20Guide.pdf
- Stooq — live `https://stooq.com/q/d/l/?s=ko.us&i=d`; terms per research/market-cap-sourcing-2026.md
- Tiingo, FMP, Massive terms — per research/price-history-vendor-2026.md (July 2026 pulls)
- Repo: `whale_engine/src/whale_engine/{fetch,validation,prices,cli}.py`,
  `whale_engine/tests/{conftest,test_market_cap,test_fetch_snapshot_e2e,test_narration_contract}.py`,
  `whale_engine/snapshots/*.json`, commit `01b8c84`
