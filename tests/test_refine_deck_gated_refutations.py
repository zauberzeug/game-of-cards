"""Regression guard: refine-deck never prescribes a `disproved` flip the engine refuses.

Card: refine-deck-unverified-decay-prescribes-a-disproved-flip-the-engine-refuses-on-gated-cards.

Two Step 2 categories of the shipped refine-deck skill end at a `disproved`
flip: § Stale unverified parks, for a park its recipe refutes or three rounds
fail to reproduce, and § Stale-open cards, for a card whose evidence rotted.
The engine refuses every terminal flip on a card whose `human_gate` is not
`none`, and the refusal names `goc decide`, the human's gate-lowering verb.
`goc new` files at `decision` by default, so the flip met the refusal on most
cards the two categories cover, and neither category said what to do then. A
pass that followed them either cleared a human gate on its own say-so or
improvised a disposition.

This guard pins the gated-card branch where an agent reads it:

- every Step 2 category that prescribes `disproved` names `human_gate`,
  prescribes the `Staleness re-check` entry for a gated card, and never names
  `goc decide`, the verb a pass must not run. The check runs over every
  category, so a new one that prescribes the flip is held to the same rule;
- the reference sibling's § Gated refutations, which the categories route to,
  carries the four-part disposition;
- the engine still refuses the flip on a gated card and still performs it at
  `human_gate: none`. That pair is what makes the branch necessary and the
  plain flip right, so if either changes this guard says so instead of
  pinning prose about behaviour that moved.

A fixture of the pre-fix category text pins that the predicate fires on the
defect it was written for, so a green run is not a vacuous one.
"""

from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SKILL_DIR = ROOT / "goc" / "templates" / "skills" / "refine-deck"
SKILL = SKILL_DIR / "SKILL.md"
REFERENCE = SKILL_DIR / "reference.md"
LAUNCHER = ROOT / "goc" / "_launch.py"

STEP_2 = "Step 2 — survey by category"
LONG_FORM = "Gated refutations"
KNOWN_FLIP_CATEGORIES = {"Stale unverified parks", "Stale-open cards (no log activity)"}

# The two categories as the shipped skill carried them before the fix, minus
# their `!` survey fences. Both prescribe the flip and neither names the gate.
PRE_FIX = {
    "Stale unverified parks": """\
For each entry: check `created` against today's date. Cards parked
> 90 days that nobody has reproduced or refuted are decay
candidates. Options:

- **Retry the falsifying recipe.** If the body's
  "what-evidence-would-falsify-it" recipe is now feasible (infra
  exists, sweep budget available), run it. On evidence: drop the
  `unverified` tag (promote) or flip to `disproved`.
- **Demote to disproved.** If three independent rounds have failed
  to reproduce, the lead is dead. `Skill(advance-card) <title>
  disproved` with a one-line "Three rounds attempted; no
  reproduction" rebuttal.
- **Keep parked.** Add a one-line note in `log.md` explaining why
  this round didn't have the budget; the 90-day clock resets.
""",
    "Stale-open cards (no log activity)": """\
Cards with `status: open` whose `log.md` has no entries in 60+
days are at risk of being forgotten. For each: read the body,
decide if the lead is still real, and either:

- Re-prioritize via `Skill(next-card)` (recommend it on the next
  loop iteration).
- Escalate the gate from `none` to `decision` if blocking on a
  framing question.
- Flip to `disproved` if the original evidence has rotted away.
""",
}

# A plausible wrong fix: it names the gate and the entry, then follows the
# engine's refusal text and lowers the gate itself.
FOLLOWS_THE_REFUSAL = """\
- Flip to `disproved` if the original evidence has rotted away. On a
  card whose `human_gate` is not `none`, append the `Staleness re-check`
  entry, then run `goc decide` to lower the gate and flip it.
"""


def _flat(text: str) -> str:
    """Collapse hard-wrapped prose so a phrase split by a line break still matches."""
    return re.sub(r"\s+", " ", text).lower()


def _sections(text: str, level: str) -> dict[str, str]:
    """Each heading of exactly `level` -> its text, up to the next heading at
    that level or above. Fence-aware: a `#` comment in a code block is not a
    heading."""
    out: dict[str, list[str]] = {}
    current: str | None = None
    fence = False
    for line in text.split("\n"):
        if line.startswith("```"):
            fence = not fence
        heading = None if fence else re.match(r"(#{1,6}) (\S.*)$", line)
        if heading and len(heading.group(1)) <= len(level):
            current = heading.group(2) if heading.group(1) == level else None
            if current is not None:
                out[current] = []
            continue
        if current is not None:
            out[current].append(line)
    return {name: "\n".join(lines) for name, lines in out.items()}


def step_2_categories() -> dict[str, str]:
    steps = _sections(SKILL.read_text(encoding="utf-8"), "##")
    if STEP_2 not in steps:
        raise AssertionError(f"refine-deck SKILL.md lost its '## {STEP_2}' section")
    return _sections(steps[STEP_2], "###")


def long_form() -> str:
    sections = _sections(REFERENCE.read_text(encoding="utf-8"), "##")
    if LONG_FORM not in sections:
        raise AssertionError(f"refine-deck reference.md has no '## {LONG_FORM}' section")
    return sections[LONG_FORM]


def prescribes_disproved(section: str) -> bool:
    return re.search(r"\bdisproved\b", section, re.I) is not None


def branch_problems(section: str) -> list[str]:
    """What a category that prescribes `disproved` lacks for a gated card."""
    flat = _flat(section)
    problems = []
    if "human_gate" not in flat:
        problems.append("does not name `human_gate`, so a gated card meets the refusal")
    if "staleness re-check" not in flat:
        problems.append("prescribes no `Staleness re-check` entry for a gated card")
    if "goc decide" in flat:
        problems.append("names `goc decide`, the human's verb, where a pass reads it")
    return problems


class CategoryBranchTest(unittest.TestCase):
    def test_every_category_that_prescribes_disproved_carries_the_gated_branch(self) -> None:
        categories = step_2_categories()
        flipping = {name for name, text in categories.items() if prescribes_disproved(text)}
        self.assertLessEqual(
            KNOWN_FLIP_CATEGORIES, flipping,
            "the plain `disproved` flip stays for `human_gate: none` cards; a known "
            f"category stopped prescribing it or was renamed (found: {sorted(flipping)})",
        )
        failures = [
            f"### {name}: {problem}"
            for name in sorted(flipping)
            for problem in branch_problems(categories[name])
        ]
        self.assertFalse(
            failures,
            "a refine-deck category prescribes `disproved` with no gated-card branch:\n"
            + "\n".join(failures),
        )

    def test_the_categories_route_to_a_long_form_that_exists(self) -> None:
        step_2 = _flat("\n".join(step_2_categories().values()))
        pointer = f"`reference.md` § {LONG_FORM}"
        self.assertTrue(
            pointer.lower() in step_2,
            f"refine-deck SKILL.md Step 2 no longer routes to {pointer}",
        )
        long_form()


class PreFixTextFiresTest(unittest.TestCase):
    """The predicate catches the defect it was written for."""

    def test_pre_fix_categories_both_lack_the_branch(self) -> None:
        for name, text in PRE_FIX.items():
            with self.subTest(category=name):
                self.assertTrue(prescribes_disproved(text))
                problems = branch_problems(text)
                self.assertIn("does not name `human_gate`, so a gated card meets the refusal", problems)
                self.assertIn("prescribes no `Staleness re-check` entry for a gated card", problems)

    def test_a_fix_that_follows_the_refusal_text_is_caught(self) -> None:
        self.assertEqual(
            ["names `goc decide`, the human's verb, where a pass reads it"],
            branch_problems(FOLLOWS_THE_REFUSAL),
        )


class LongFormTest(unittest.TestCase):
    def test_reference_states_the_four_part_disposition(self) -> None:
        flat = _flat(long_form())
        for phrase in (
            "the flip is for `human_gate: none` cards only",
            "## <ts> — staleness re-check",
            "left at its gate for a human to retire",
            "rewrite in place every claim the evidence falsifies",
            "leave the gate and the tags",
            "dropping `unverified` reads as promotion",
            "name the card in the step 4 output for a human to retire",
            "that verb is the human's",
        ):
            self.assertIn(phrase, flat, f"§ {LONG_FORM} no longer states: {phrase!r}")

    def test_reference_sits_beside_the_branch_it_mirrors(self) -> None:
        long_form()
        headings = list(_sections(REFERENCE.read_text(encoding="utf-8"), "##"))
        self.assertEqual(
            headings.index("Stale-parks scan") + 1, headings.index(LONG_FORM),
            "§ Gated refutations borrows § Stale-parks scan's re-check entry and "
            "should follow it",
        )


class EngineGateTest(unittest.TestCase):
    """The behaviour the branch exists for: gated refused, ungated flipped."""

    CARD = """---
title: {title}
summary: "A scratch unverified park."
status: open
stage: null
contribution: low
created: "2026-11-30T00:00:00Z"
closed_at: null
human_gate: {gate}
advances: []
advanced_by: []
tags: [bug, unverified]
definition_of_done: |
  - [ ] EMPIRICAL: confirm or refute the hypothesis
---

# {title}

Refuted on re-check: the hypothesis does not hold.
"""

    def flip(self, gate: str) -> tuple[subprocess.CompletedProcess, str, str]:
        title = f"scratch-park-at-{gate}"
        before = self.CARD.format(title=title, gate=gate)
        with tempfile.TemporaryDirectory() as tmp:
            card = Path(tmp) / ".game-of-cards" / "deck" / title
            card.mkdir(parents=True)
            (card / "README.md").write_text(before, encoding="utf-8")
            (card / "log.md").write_text("", encoding="utf-8")
            env = {k: v for k, v in os.environ.items() if not k.startswith("GOC_")}
            res = subprocess.run(
                [sys.executable, str(LAUNCHER), "status", title, "disproved"],
                cwd=tmp, capture_output=True, text=True, env=env, timeout=120,
            )
            after = (card / "README.md").read_text(encoding="utf-8")
        return res, before, after

    def test_gated_flip_is_refused_and_points_at_goc_decide(self) -> None:
        res, before, after = self.flip("decision")
        self.assertEqual(2, res.returncode, res.stderr)
        self.assertEqual(before, after, "a refused flip must write nothing")
        self.assertIn("goc decide", res.stderr)

    def test_ungated_flip_still_succeeds(self) -> None:
        res, _, after = self.flip("none")
        self.assertEqual(0, res.returncode, res.stderr)
        self.assertIn("status: disproved", after)


if __name__ == "__main__":
    unittest.main()
