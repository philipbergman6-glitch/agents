"""Two-phase CLI, one engine, many whales.

  <prog> fetch TICKER      networked: EDGAR + Alpha Vantage quote -> snapshots/
                           TICKER-DATE.json (needs EDGAR_IDENTITY and
                           ALPHAVANTAGE_API_KEY; 2 of the key's 25 calls/day)
    ... --sector-only      networked: EDGAR SIC code only -> snapshots/sectors/
                           TICKER-DATE.json (portfolio sector grouping; unscorable)
  <prog> diagnose TICKER   offline: latest (or --snapshot) snapshot -> diagnostic JSON
  <prog> prices TICKER...  networked: Alpha Vantage weekly adjusted closes ->
                           snapshots/prices/TICKER-DATE.json (weekly freshness gate)
  <prog> portfolio T...    offline: pinned price + EDGAR snapshots -> equal-weight
                           basket report (correlation + sector concentration)
  <prog> panel TICKER      offline: latest (or --snapshot) snapshot -> all panel
                           whales side by side + engine-counted agreement summary
                           (no verdict label)

Entry points:
  buffett ...              Buffett-only prog; behavior identical to the original CLI
  whale ... --whale NAME   generic prog; diagnose requires picking a whale scorer

Snapshots are whale-agnostic (raw filings data, no opinions): fetch once, then
any whale diagnoses from the same file. Snapshots directory: --snapshots-dir,
else $BUFFETT_SNAPSHOTS, else ./snapshots. Diagnose is a pure function of the
snapshot file; byte-identical output for the same snapshot. All errors exit
non-zero with a message on stderr — no silent fallbacks.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from .scorers import WHALES, get_diagnose


def _snapshots_dir(arg: str | None) -> Path:
    return Path(arg or os.environ.get("BUFFETT_SNAPSHOTS") or "snapshots")


def _prices_dir(arg: str | None) -> Path:
    """Price snapshots live beside the EDGAR ones, in their own subdirectory."""
    return _snapshots_dir(arg) / "prices"


def _sectors_dir(arg: str | None) -> Path:
    """Sector-only snapshots get their own subdirectory too — never the
    snapshots root, where a scorer would find them."""
    return _snapshots_dir(arg) / "sectors"


def _dump(payload: dict) -> str:
    return json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False)


def cmd_fetch(args) -> int:
    from .fetch import fetch_snapshot
    from .filings_text import sidecar_filename

    if args.sector_only:
        return _fetch_sector_only(args)

    snapshot = fetch_snapshot(args.ticker, market_cap_override=args.market_cap)
    out_dir = _snapshots_dir(args.snapshots_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # Filings-text sidecar: written next to the snapshot; the
    # snapshot records only the filename, resolved relative to its own
    # directory so the pair stays portable as a unit.
    sidecar = snapshot.get("filings_sidecar")
    if sidecar is not None:
        markdown = sidecar.pop("markdown")
        name = sidecar_filename(snapshot["ticker"], snapshot["fetched_at"])
        (out_dir / name).write_text(markdown, encoding="utf-8")
        sidecar["path"] = name

    path = out_dir / f"{snapshot['ticker']}-{snapshot['fetched_at']}.json"
    path.write_text(_dump(snapshot) + "\n", encoding="utf-8")
    print(str(path))
    return 0


def _fetch_sector_only(args) -> int:
    """`fetch TICKER --sector-only`: EDGAR's SIC code and nothing else.

    For a name the portfolio layer must place in a sector group but that has
    no fundamentals depth for a full snapshot — a recent IPO. Written to
    snapshots/sectors/, never the snapshots root: it is not a snapshot, no
    scorer may read it, and `diagnose` refuses one outright.
    """
    from .fetch import fetch_sector_snapshot

    if args.market_cap is not None:
        print(
            "error: --market-cap has no meaning with --sector-only "
            "(no market cap is fetched)",
            file=sys.stderr,
        )
        return 2

    snapshot = fetch_sector_snapshot(args.ticker)
    out_dir = _sectors_dir(args.snapshots_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{snapshot['ticker']}-{snapshot['fetched_at']}.json"
    path.write_text(_dump(snapshot) + "\n", encoding="utf-8")
    print(str(path))
    return 0


def _resolve_snapshot(args) -> Path | None:
    """The snapshot file a diagnose/panel run reads: `--snapshot` verbatim,
    else the latest pinned for the ticker. None (after a stderr message) when
    there is nothing to read or the file is a sector-only snapshot."""
    if args.snapshot:
        path = Path(args.snapshot)
        if not path.exists():
            print(f"error: snapshot not found: {path}", file=sys.stderr)
            return None
    else:
        ticker = args.ticker.upper()
        candidates = sorted(_snapshots_dir(args.snapshots_dir).glob(f"{ticker}-*.json"))
        if not candidates:
            print(
                f"error: no snapshot for {ticker} in {_snapshots_dir(args.snapshots_dir)}/ "
                f"— run `{args.prog} fetch {ticker}` first",
                file=sys.stderr,
            )
            return None
        path = candidates[-1]  # ISO dates in names sort chronologically

    # A sector-only file carries one EDGAR field and no fundamentals at
    # all. It can only reach here by being copied out of snapshots/sectors/,
    # and scoring it would be scoring nothing — refuse it by name.
    from .fetch import SECTOR_SNAPSHOT_KIND

    snapshot = json.loads(path.read_text(encoding="utf-8"))
    if snapshot.get("kind") == SECTOR_SNAPSHOT_KIND:
        print(
            f"error: {path} is a sector-only snapshot (SIC code only, for the "
            f"portfolio layer) — there is nothing here to score. Run "
            f"`{args.prog} fetch {snapshot.get('ticker', 'TICKER')}` for a full "
            f"snapshot.",
            file=sys.stderr,
        )
        return None
    return path


def cmd_diagnose(args) -> int:
    diagnose = get_diagnose(args.whale)
    path = _resolve_snapshot(args)
    if path is None:
        return 2
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    result = diagnose(snapshot)
    result["provenance"]["snapshot"] = str(path)
    print(_dump(result))
    return 0


def cmd_panel(args) -> int:
    """`panel TICKER`: every panel whale over one snapshot, engine-counted.

    Offline and clock-free like diagnose; the summary is a pure function of
    the snapshot file. Renders no verdict — see panel.py for the contract.
    """
    from .panel import build_panel

    path = _resolve_snapshot(args)
    if path is None:
        return 2
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    result = build_panel(snapshot)
    result["provenance"]["snapshot"] = str(path)
    print(_dump(result))
    return 0


def cmd_prices(args) -> int:
    """Pin weekly-adjusted price history for a basket.

    One vendor request per ticker that needs one: a snapshot already holding
    the most recently completed weekly bar is reused at zero request cost
    (weekly freshness gate). Fails fast on the first bad ticker — a
    rate-cap `Information` body means the rest would fail too.
    """
    from .prices import ensure_price_snapshot, format_snapshot_line

    out_dir = _prices_dir(args.snapshots_dir)
    for i, ticker in enumerate(args.tickers):
        path, snapshot, action = ensure_price_snapshot(
            ticker,
            out_dir,
            force=args.force,
            allow_stale=args.stale_ok,
            # The free tier caps burst rate as well as daily volume: pinning a
            # basket back-to-back trips an `Information` body and fails the
            # run. Only actual requests are paced (reuse costs nothing), and
            # never before the first one.
            pace=i > 0,
        )
        print(format_snapshot_line(snapshot, path, action))
    return 0


def cmd_portfolio(args) -> int:
    """Report on a client-chosen basket (report contract v1).

    Offline and deterministic like `diagnose`: it reads pinned snapshots and
    never fetches. Freshness belongs to `whale prices` (weekly gate, report contract v1 §7),
    so the report states the vintages it read and reproduces byte-for-byte
    from them on any later day.
    """
    from .portfolio import build_report, load_basket_snapshots, normalize_basket

    basket = normalize_basket(args.tickers)
    price_snapshots, edgar_snapshots = load_basket_snapshots(
        basket, _snapshots_dir(args.snapshots_dir)
    )
    print(_dump(build_report(basket, price_snapshots, edgar_snapshots)))
    return 0


def cmd_fetch_13f(args) -> int:
    from .holdings import fetch_roster

    out_dir = _snapshots_dir(args.snapshots_dir) / "13f"
    fetch_roster(out_dir, only=args.only)
    return 0


def cmd_holdings(args) -> int:
    from .holdings import format_holdings_markdown, scan_holdings

    snapshots_dir = _snapshots_dir(args.snapshots_dir) / "13f"
    holdings, absent, matched, label = scan_holdings(
        args.ticker, snapshots_dir, cusip=args.cusip
    )
    print(format_holdings_markdown(args.ticker, holdings, absent, matched, label))
    return 0


def main(argv: list[str] | None = None, *, prog: str = "whale", whale: str | None = None) -> int:
    parser = argparse.ArgumentParser(prog=prog, description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    p_fetch = sub.add_parser("fetch", help="fetch EDGAR + market data into a snapshot (networked)")
    p_fetch.add_argument("ticker")
    p_fetch.add_argument("--snapshots-dir")
    p_fetch.add_argument(
        "--market-cap",
        type=float,
        dest="market_cap",
        help="manual market-cap override in dollars (skips the Alpha Vantage "
        "quote and witness, and needs no ALPHAVANTAGE_API_KEY; "
        "provenance 'manual:owner-supplied')",
    )
    p_fetch.add_argument(
        "--sector-only",
        action="store_true",
        dest="sector_only",
        help="fetch only EDGAR's SIC code, into snapshots/sectors/ — for a name "
        "too young for the fundamentals depth a full snapshot needs but that "
        "the portfolio layer must still place in a sector group. Not a "
        "snapshot: no whale can be diagnosed from it",
    )
    p_fetch.set_defaults(func=cmd_fetch, prog=prog)

    p_diag = sub.add_parser("diagnose", help="score a snapshot (offline, deterministic)")
    p_diag.add_argument("ticker")
    p_diag.add_argument("--snapshot", help="explicit snapshot file (default: latest for ticker)")
    p_diag.add_argument("--snapshots-dir")
    if whale is None:
        p_diag.add_argument("--whale", required=True, choices=WHALES, help="scorer to apply")
    p_diag.set_defaults(func=cmd_diagnose, prog=prog, **({} if whale is None else {"whale": whale}))

    p_prices = sub.add_parser(
        "prices",
        help="pin weekly adjusted price history for one or more tickers "
        "(networked; needs ALPHAVANTAGE_API_KEY)",
    )
    p_prices.add_argument("tickers", nargs="+", metavar="TICKER")
    p_prices.add_argument("--snapshots-dir")
    p_prices.add_argument(
        "--force",
        action="store_true",
        help="refetch even when the pinned snapshot is still fresh",
    )
    p_prices.add_argument(
        "--stale-ok",
        action="store_true",
        dest="stale_ok",
        help="reuse a snapshot that predates the last weekly close instead of "
        "refetching (explicit staleness, as with EDGAR snapshots)",
    )
    p_prices.set_defaults(func=cmd_prices, prog=prog)

    p_port = sub.add_parser(
        "portfolio",
        help="equal-weight a client-chosen basket and sanity-check it "
        "(offline, deterministic; needs pinned `prices` + `fetch` snapshots)",
    )
    p_port.add_argument("tickers", nargs="+", metavar="TICKER")
    p_port.add_argument("--snapshots-dir")
    p_port.set_defaults(func=cmd_portfolio, prog=prog)

    if whale is None:
        p_panel = sub.add_parser(
            "panel",
            help="run every panel whale over one snapshot and emit the engine-counted "
            "agreement summary — no verdict label (offline, deterministic)",
        )
        p_panel.add_argument("ticker")
        p_panel.add_argument(
            "--snapshot", help="explicit snapshot file (default: latest for ticker)"
        )
        p_panel.add_argument("--snapshots-dir")
        p_panel.set_defaults(func=cmd_panel, prog=prog)

    p_f13 = sub.add_parser(
        "fetch-13f",
        help="fetch latest-two 13F periods for every roster whale (networked)",
    )
    p_f13.add_argument("--snapshots-dir")
    p_f13.add_argument("--only", help="fetch a single roster whale (exact name)")
    p_f13.set_defaults(func=cmd_fetch_13f, prog=prog)

    p_hold = sub.add_parser(
        "holdings",
        help="who on the whale roster holds a ticker, and what they did last quarter "
        "(offline, from fetch-13f snapshots)",
    )
    p_hold.add_argument("ticker", nargs="?", help="ticker (omit only with --cusip)")
    p_hold.add_argument("--cusip", help="match by CUSIP instead of ticker "
                        "(for positions EDGAR never resolved to a ticker)")
    p_hold.add_argument("--snapshots-dir")
    p_hold.set_defaults(func=cmd_holdings, prog=prog)

    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as e:
        print(f"error: {type(e).__name__}: {e}", file=sys.stderr)
        return 1


def buffett_main(argv: list[str] | None = None) -> int:
    return main(argv, prog="buffett", whale="buffett")


if __name__ == "__main__":
    sys.exit(main())
