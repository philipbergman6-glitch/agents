"""Regenerate the Smith golden files from the committed snapshots.

Run only when a rubric change is *intended*: uv run python tests/make_golden_smith.py
Then review the diff before committing.

Each golden reads the dated snapshot named in conftest.SMITH_GOLDEN_SNAPSHOTS.
A stop (MissingDataError) is pinned as the panel's walk-away row shape, with
the exact reason.

`--check` compares instead of writing and exits 1 on any difference (CI).
"""

from conftest import GOLDEN_SMITH, SMITH_GOLDEN_SNAPSHOTS, smith_golden_payload
from golden_io import check_flag, emit, finish

if __name__ == "__main__":
    check = check_flag()
    GOLDEN_SMITH.mkdir(parents=True, exist_ok=True)
    results = [
        emit(GOLDEN_SMITH / f"{ticker}.json", smith_golden_payload(ticker), check)
        for ticker in SMITH_GOLDEN_SNAPSHOTS
    ]
    finish(results, check)
