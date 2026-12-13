"""Static contract for the Alpha Vantage key guide (#138).

Every prompt that may run `whale fetch` or `whale prices` must check the key's
presence before fetching and, when it is missing, print one pinned guide word
for word. The guide is pinned, not paraphrased, so every copy must be
byte-identical: the six prompts, the agensi distribution skill, and README.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]

FETCHING_PROMPTS = [
    ".claude/agents/buffett.md",
    ".claude/agents/graham.md",
    ".claude/agents/lynch.md",
    ".claude/agents/greenblatt.md",
    ".claude/agents/portfolio.md",
    ".claude/skills/panel/SKILL.md",
    "agensi/whale-panel/SKILL.md",
]
GUIDE_CARRIERS = FETCHING_PROMPTS + ["README.md"]
WRAPPER_SKILLS = [
    f".claude/skills/{s}/SKILL.md"
    for s in ("buffett", "graham", "lynch", "greenblatt", "portfolio")
]

KEY_CHECK = '[ -n "$ALPHAVANTAGE_API_KEY" ] && echo set || echo missing'
PASTED_KEY_LINE = (
    "Please don't paste your key into this chat. I won't use it or repeat it. "
    "Save it on your computer with the steps below instead."
)
GUIDE_RE = re.compile(r"<!-- AV-KEY-GUIDE:BEGIN -->\n(.*?)\n<!-- AV-KEY-GUIDE:END -->", re.DOTALL)


def _guide(path: str) -> str:
    blocks = GUIDE_RE.findall((REPO / path).read_text())
    assert len(blocks) == 1, f"{path}: expected exactly one pinned guide block, found {len(blocks)}"
    return blocks[0]


def test_every_copy_of_the_guide_is_identical():
    guides = {path: _guide(path) for path in GUIDE_CARRIERS}
    reference = guides[GUIDE_CARRIERS[0]]
    drifted = [path for path, g in guides.items() if g != reference]
    assert not drifted, f"guide text drifted from {GUIDE_CARRIERS[0]} in {drifted}"


def test_guide_carries_the_link_the_licence_and_keeps_the_key_out_of_the_chat():
    guide = _guide(GUIDE_CARRIERS[0])
    assert "https://www.alphavantage.co/support/#api-key" in guide
    assert '"Get Free API Key"' in guide  # the signup button's own label
    assert ">> ~/.zshenv echo export ALPHAVANTAGE_API_KEY=" in guide
    assert "setx ALPHAVANTAGE_API_KEY" in guide
    assert "Never paste your key into this chat." in guide
    assert "personal, non-commercial use" in guide
    assert "commercial agreement with Alpha Vantage" in guide
    # The key is saved outside the AI: no Claude Code `!` shell-mode line.
    assert not re.search(r"^\s*!\s", guide, re.MULTILINE), (
        "guide must not route the key through `!`"
    )


@pytest.mark.parametrize("path", FETCHING_PROMPTS)
def test_key_is_checked_before_any_fetch_and_the_guide_follows(path):
    text = (REPO / path).read_text()
    assert KEY_CHECK in text, f"{path}: missing the pinned presence-only key check"
    assert text.index(KEY_CHECK) < text.index("<!-- AV-KEY-GUIDE:BEGIN -->")
    assert "ask the user for their key" not in text, f"{path}: still asks for the key"


@pytest.mark.parametrize("path", FETCHING_PROMPTS + WRAPPER_SKILLS)
def test_a_pasted_key_gets_the_pinned_refusal(path):
    text = (REPO / path).read_text()
    assert PASTED_KEY_LINE in text, f"{path}: missing the pinned pasted-key reply"
    assert "never offer to set it" in text.lower()


@pytest.mark.parametrize(
    "path, header",
    [
        (".claude/agents/buffett.md", "buffett narration · prompt v{}"),
        (".claude/agents/graham.md", "graham narration · prompt v{}"),
        (".claude/agents/lynch.md", "lynch narration · prompt v{}"),
        (".claude/agents/greenblatt.md", "greenblatt narration · prompt v{}"),
        (".claude/agents/portfolio.md", "portfolio narration · prompt v{}"),
        (".claude/skills/panel/SKILL.md", "panel narration · prompt v{}"),
    ],
)
def test_header_pins_the_frontmatter_prompt_version(path, header):
    text = (REPO / path).read_text()
    version = re.search(r"^PROMPT_VERSION: (\d+)$", text, re.MULTILINE)
    assert version, f"{path}: no PROMPT_VERSION"
    assert header.format(version.group(1)) in text, (
        f"{path}: header does not pin v{version.group(1)}"
    )


def test_portfolio_gates_a_step_3_fetch_when_step_2_was_skipped():
    """An offline/audit run skips step 2 (`whale prices`), but step 3 can still
    `whale fetch`; the key check must not live only in the skipped step."""
    text = (REPO / ".claude/agents/portfolio.md").read_text()
    step3 = text[
        text.index("3. **Ensure an EDGAR sector source") : text.index("4. **Build the report**")
    ]
    assert "If step 2 was skipped" in step3 and "key check before this fetch" in step3
