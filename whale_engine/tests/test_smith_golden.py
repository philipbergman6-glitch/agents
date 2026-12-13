"""Smith golden roster (#147 §H): pinned dated snapshots, exact output.

Two layers, as for the other whales:
- by-reason / semantic expectations from the signed roster, robust to wording;
- exact golden output: byte-for-byte against the committed JSON. Retuning
  the rubric means regenerating on purpose:
  uv run python tests/make_golden_smith.py
"""

import pytest

from conftest import SMITH_GOLDEN_SNAPSHOTS, load_golden_smith, smith_golden_payload

# ticker -> substring of the stop reason (the §H branch it pins)
STOPS = {
    "JPM": "SIC 6021 is in 6000–6799",   # A.1 bank
    "WULF": "SIC 6199 is in 6000–6799",  # A.1 miner filing as non-depository credit
    "V": "snapshot predates the operating_cash_flow/interest_expense fields; "
         "refetch before diagnosing",    # A.2 pre-field
}


@pytest.mark.parametrize("ticker", SMITH_GOLDEN_SNAPSHOTS)
def test_exact_golden_output(ticker):
    assert smith_golden_payload(ticker) == load_golden_smith(ticker)


@pytest.mark.parametrize("ticker", STOPS)
def test_stop_by_reason(ticker):
    payload = smith_golden_payload(ticker)
    assert payload["walked_away"] is True
    assert payload["error"] == "MissingDataError"
    assert STOPS[ticker] in payload["reason"]


def test_every_golden_has_an_expectation():
    assert set(SMITH_GOLDEN_SNAPSHOTS) == set(STOPS)
