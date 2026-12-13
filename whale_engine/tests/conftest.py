import json
import socket
from pathlib import Path

import pytest

SNAPSHOT_DATE = "2026-07-27"
SNAPSHOTS = Path(__file__).parent.parent / "snapshots"
GOLDEN = Path(__file__).parent / "golden"
GOLDEN_GRAHAM = GOLDEN / "graham"
GOLDEN_LYNCH = GOLDEN / "lynch"
GOLDEN_GREENBLATT = GOLDEN / "greenblatt"
GOLDEN_PORTFOLIO = GOLDEN / "portfolio"
GOLDEN_SMITH = GOLDEN / "smith"
FIXTURES = Path(__file__).parent / "fixtures"

# The portfolio layer needs price snapshots and the SIC fields, so its
# goldens read a later, explicitly pinned snapshot date than the scorers'.
PORTFOLIO_SNAPSHOT_DATE = "2026-08-04"


# Greenblatt reads the additive net_fixed_assets field, which no snapshot
# before this date carries: his goldens and the shared per-whale tests pin a
# later fetch. Every other whale stays on SNAPSHOT_DATE.
GREENBLATT_SNAPSHOT_DATE = "2026-10-13"
WHALE_SNAPSHOT_DATE = {"greenblatt": GREENBLATT_SNAPSHOT_DATE}


# No pinned snapshot carries the #145 operating_cash_flow/interest_expense
# fields yet, so the shared per-whale tests (determinism, rubric version)
# give Smith a committed synthetic snapshot, ticker SYN, until the #148
# refetches land. Never a real ticker's name on synthetic data.
SYNTHETIC_SNAPSHOTS = {("smith", "SYN"): FIXTURES / "smith_synthetic_SYN.json"}
# A ticker every registered whale can score, for tests that need just one.
WHALE_SCORABLE_TICKER = {"smith": "SYN"}


def snapshot_path(ticker: str, whale: str | None = None) -> Path:
    synthetic = SYNTHETIC_SNAPSHOTS.get((whale or "", ticker))
    if synthetic is not None:
        return synthetic
    date = WHALE_SNAPSHOT_DATE.get(whale or "", SNAPSHOT_DATE)
    return SNAPSHOTS / f"{ticker}-{date}.json"


def load_snapshot(ticker: str, whale: str | None = None) -> dict:
    return json.loads(snapshot_path(ticker, whale).read_text())


def load_golden(ticker: str) -> dict:
    return json.loads((GOLDEN / f"{ticker}.json").read_text())


def load_golden_graham(ticker: str) -> dict:
    return json.loads((GOLDEN_GRAHAM / f"{ticker}.json").read_text())


def load_golden_lynch(ticker: str) -> dict:
    return json.loads((GOLDEN_LYNCH / f"{ticker}.json").read_text())


def load_golden_greenblatt(ticker: str) -> dict:
    return json.loads((GOLDEN_GREENBLATT / f"{ticker}.json").read_text())


# Smith goldens name their snapshot date per ticker (the #147 §H roster mixes
# existing files with later refetches): explicit, never latest-wins.
SMITH_GOLDEN_SNAPSHOTS = {
    "JPM": "JPM-2026-10-13",    # SIC 6021: stop A.1
    "WULF": "WULF-2026-08-12",  # SIC 6199: stop A.1
    "V": "V-2026-10-13",        # pre-field: stop A.2
}


def smith_golden_payload(ticker: str) -> dict:
    """What a Smith golden pins: the full diagnosis, or for a stop the
    panel's walk-away row shape (MissingDataError and its exact reason)."""
    from whale_engine.errors import MissingDataError
    from whale_engine.scorers.smith import RUBRIC_VERSION, diagnose

    name = SMITH_GOLDEN_SNAPSHOTS[ticker]
    snapshot = json.loads((SNAPSHOTS / f"{name}.json").read_text())
    try:
        return diagnose(snapshot)
    except MissingDataError as e:
        return {
            "ticker": ticker,
            "snapshot": name,
            "walked_away": True,
            "error": type(e).__name__,
            "reason": str(e),
            "rubric_version": RUBRIC_VERSION,
        }


def load_golden_smith(ticker: str) -> dict:
    return json.loads((GOLDEN_SMITH / f"{ticker}.json").read_text())


def load_portfolio_inputs(basket: list[str]) -> tuple[dict, dict]:
    """Pinned price + EDGAR snapshots for a golden basket.

    Dates are explicit rather than latest-wins: a golden must not change
    because someone refetched a ticker.
    """
    prices = {
        ticker: json.loads(
            (SNAPSHOTS / "prices" / f"{ticker}-{PORTFOLIO_SNAPSHOT_DATE}.json").read_text()
        )
        for ticker in basket
    }
    # Sector source per name, full snapshot first: a name too young for
    # the fundamentals depth a full fetch needs has only the sector-only file.
    edgar = {}
    for ticker in basket:
        full = SNAPSHOTS / f"{ticker}-{PORTFOLIO_SNAPSHOT_DATE}.json"
        sector = SNAPSHOTS / "sectors" / f"{ticker}-{PORTFOLIO_SNAPSHOT_DATE}.json"
        edgar[ticker] = json.loads((full if full.exists() else sector).read_text())
    return prices, edgar


def load_golden_portfolio(name: str) -> dict:
    return json.loads((GOLDEN_PORTFOLIO / f"{name}.json").read_text())


@pytest.fixture
def snapshot(request):
    return load_snapshot(request.param)


class NetworkAccessAttempted(RuntimeError):
    """A test tried to open a socket. The suite is offline by contract."""


@pytest.fixture(autouse=True)
def _no_network(monkeypatch):
    """Every test runs offline: the networked seams (EDGAR, Alpha
    Vantage) are monkeypatched at the function level, so a real socket means
    a seam was missed. Fail loudly rather than let a test pass on live data
    that will drift."""

    def refuse(*args, **kwargs):
        raise NetworkAccessAttempted(
            "test attempted a network connection; patch the fetch seam instead"
        )

    monkeypatch.setattr(socket, "socket", refuse)
    monkeypatch.setattr(socket, "create_connection", refuse)
GOLDEN_PANEL = GOLDEN / "panel"


def load_panel_snapshot(name: str) -> dict:
    """A pinned snapshot by its full `TICKER-DATE` name (panel goldens name
    their date explicitly: the walk-away and artifact cases are date-specific)."""
    return json.loads((SNAPSHOTS / f"{name}.json").read_text())


def load_golden_panel(name: str) -> dict:
    return json.loads((GOLDEN_PANEL / f"{name}.json").read_text())
