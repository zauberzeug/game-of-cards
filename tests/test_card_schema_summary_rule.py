"""The card-schema skill states the `summary` rule `goc validate` applies.

`card-schema-says-summary-is-not-validator-enforced-but-validate-requires-it`:
the `### summary` field reference called the field optional and "Convention,
not validator-enforced" while `validate_card` rejected every published card
whose summary was missing, blank or not a string. The same skill's `### draft`
paragraph and `reference.md` § Draft contract stated the rule correctly, so one
skill taught both. Agents load card-schema for field semantics; one that
authors a card from the wrong paragraph leaves `summary` out and meets a rule
the reference said did not exist.

Nothing here restates the rule. The engine is probed for it:
`summary_problem` says which values fail, `validate_card` says whether a
published card and a draft may leave the field out, and `summary_release_error`
says whether releasing a draft refuses without one. Each outcome obliges the
prose — a failure mode the engine rejects must be named and one it accepts must
not be; a draft exemption must be mentioned exactly when it exists; an enforced
requirement forbids the words that call the field optional. Sections are found
by their headings; one that stops matching fails loudly instead of passing with
nothing to read. The plugin and in-repo skill mirrors are held to these
templates by the sync and port drift guards, so only the templates are read.
This guards the project's own docs, not goc semantics, so it lives in `tests/`.
"""

from __future__ import annotations

import re
import sys
import unittest
from dataclasses import dataclass, replace
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from goc import engine  # noqa: E402

SKILL_DIR = ROOT / "goc" / "templates" / "skills" / "card-schema"
SKILL_BODY = SKILL_DIR / "SKILL.md"
REFERENCE = SKILL_DIR / "reference.md"
SUMMARY_HEADING = "### `summary`"

# The failure modes `summary_problem` can report: the frontmatter that probes
# each one, and the words prose uses to name it. The probe asks the engine
# whether the mode fails; the words are how a reader recognises it in prose.
FAILURE_MODES = {
    "missing": ({}, re.compile(r"\bmissing\b|\babsent\b", re.IGNORECASE)),
    "blank": ({"summary": " \t"}, re.compile(r"\bblank\b|\bempty\b|\bwhitespace", re.IGNORECASE)),
    "not a string": ({"summary": ["a", "list"]}, re.compile(r"\bstring\b", re.IGNORECASE)),
}
# Words that tell a reader the field may be left out of a published card.
OPTIONAL_CLAIM = re.compile(
    r"\boptional\b|\bunenforced\b|\bnot\s+(?:validator[-\s]+)?enforced\b|\bnot\s+required\b",
    re.IGNORECASE,
)
REQUIRED = re.compile(r"\brequired\b", re.IGNORECASE)
DRAFT = re.compile(r"\bdraft\b", re.IGNORECASE)
REFUSES = re.compile(r"\brefuses?\b", re.IGNORECASE)

# Each passage that describes releasing a draft: the file, and its heading.
RELEASE_PASSAGES = {
    "card-schema SKILL.md, ### `draft`": (SKILL_BODY, "### `draft`"),
    "card-schema reference.md, ## Draft contract": (REFERENCE, "## Draft contract"),
}


@dataclass(frozen=True)
class SummaryRule:
    """The engine's `summary` contract, as the probes below observe it."""

    rejected: frozenset[str]
    published_requires: bool
    draft_may_omit: bool
    release_refuses: bool


def probe_card(**frontmatter: object) -> engine.Card:
    """A card valid in every field the probes do not set, and carrying no summary."""
    fm = {
        "title": "probe-card",
        "status": "open",
        "stage": None,
        "contribution": "low",
        "created": "2026-12-07T00:00:00Z",
        "closed_at": None,
        "human_gate": "none",
        "advances": [],
        "advanced_by": [],
        "tags": ["bug"],
        "definition_of_done": "- [ ] TDD: the probe's authored DoD item\n",
        **frontmatter,
    }
    return engine.Card(
        title="probe-card",
        path=ROOT / "probe-card",
        frontmatter=fm,
        body="The probe card's authored body.\n",
        dod_open=1,
        dod_done=0,
    )


def summary_errors(card: engine.Card) -> list[str]:
    errors = engine.validate_card(card, engine.load_schema(), {card.title})
    return [error for error in errors if error.startswith(f"{card.title}: summary:")]


def engine_rule() -> SummaryRule:
    return SummaryRule(
        rejected=frozenset(
            mode for mode, (fm, _) in FAILURE_MODES.items() if engine.summary_problem(fm) is not None
        ),
        published_requires=bool(summary_errors(probe_card())),
        draft_may_omit=not summary_errors(probe_card(draft=True)),
        release_refuses=engine.summary_release_error(probe_card(draft=True)) is not None,
    )


def section(text: str, heading: str) -> str | None:
    """The prose under the exact heading line `heading`, up to the next heading, or None."""
    match = re.search(
        rf"^{re.escape(heading)}\n(.*?)(?=^#{{1,4}} |\Z)", text, re.MULTILINE | re.DOTALL
    )
    return match.group(1).strip() if match else None


def summary_section_drift(text: str, rule: SummaryRule) -> list[str]:
    """What the `### summary` section gets wrong about `rule`; empty when it agrees."""
    prose = section(text, SUMMARY_HEADING)
    if prose is None:
        return [f"{SUMMARY_HEADING} matches nothing — the section moved or was renamed"]
    problems = []
    if rule.published_requires:
        claim = OPTIONAL_CLAIM.search(prose)
        if claim is not None:
            problems.append(
                f"says {claim.group(0)!r}, but goc validate rejects a published card without one"
            )
        if REQUIRED.search(prose) is None:
            problems.append("never says the field is required")
        if "goc validate" not in prose:
            problems.append("does not name `goc validate` as what enforces it")
    for mode, (_, words) in FAILURE_MODES.items():
        named = words.search(prose) is not None
        if mode in rule.rejected and not named:
            problems.append(f"does not name the {mode!r} failure goc validate rejects")
        if mode not in rule.rejected and named:
            problems.append(f"names a {mode!r} failure goc validate accepts")
    mentions_draft = DRAFT.search(prose) is not None
    if rule.draft_may_omit and not mentions_draft:
        problems.append("does not say a draft may leave the field out")
    if not rule.draft_may_omit and mentions_draft:
        problems.append("mentions a draft exemption goc validate does not grant")
    return problems


def release_passage_drift(text: str, heading: str, rule: SummaryRule) -> str | None:
    """What is wrong with a draft-release passage, or None when it agrees with `rule`."""
    prose = section(text, heading)
    if prose is None:
        return f"{heading} matches nothing — the section moved or was renamed"
    sentences = re.split(r"(?<=[.!?])\s+", prose)
    states_refusal = any(REFUSES.search(s) and "`summary`" in s for s in sentences)
    if rule.release_refuses and not states_refusal:
        return "does not say that releasing a draft refuses without a valid `summary`"
    if not rule.release_refuses and states_refusal:
        return "says releasing a draft refuses without a `summary`; the engine releases it"
    return None


class SummaryRuleProbeTest(unittest.TestCase):
    """The probes observe a rule, not an artefact of the probe card."""

    def test_a_valid_summary_passes_every_probe(self) -> None:
        self.assertIsNone(engine.summary_problem({"summary": "What broke, and why it matters."}))
        self.assertEqual([], summary_errors(probe_card(summary="What broke, and why it matters.")))
        self.assertIsNone(
            engine.summary_release_error(probe_card(draft=True, summary="What broke, and why."))
        )

    def test_the_probe_card_fails_on_its_summary_alone(self) -> None:
        card = probe_card()
        errors = engine.validate_card(card, engine.load_schema(), {card.title})
        self.assertEqual(summary_errors(card), errors)


class CardSchemaSummaryRuleTest(unittest.TestCase):
    def test_the_summary_field_reference_states_the_engine_rule(self) -> None:
        self.assertEqual([], summary_section_drift(SKILL_BODY.read_text(encoding="utf-8"), engine_rule()))

    def test_every_draft_release_passage_states_the_summary_refusal(self) -> None:
        rule = engine_rule()
        for label, (path, heading) in RELEASE_PASSAGES.items():
            with self.subTest(passage=label):
                self.assertIsNone(release_passage_drift(path.read_text(encoding="utf-8"), heading, rule))


class PreFixTextFiresTest(unittest.TestCase):
    """The guard turns red on the drift it was written for, and on its neighbours."""

    PRE_FIX_SECTION = (
        "### `summary`\n"
        "\n"
        "Optional free-form, ≤ 3 sentences, what + why (not the fix path), so\n"
        "triage views (`goc -v`) can prioritize without opening the body.\n"
        "Plain prose; renders inline. Convention, not validator-enforced.\n"
        "\n"
        "### `stage`\n"
    )

    def test_pre_fix_paragraph_fires(self) -> None:
        problems = summary_section_drift(self.PRE_FIX_SECTION, engine_rule())
        self.assertTrue(any("'Optional'" in p for p in problems), problems)
        self.assertIn("never says the field is required", problems)

    def test_an_unenforced_claim_beside_the_word_required_fires(self) -> None:
        text = self.PRE_FIX_SECTION.replace(
            "Optional free-form",
            "Required free-form; `goc validate` rejects one missing, blank or not a string",
        ).replace("Convention, not validator-enforced.", "Only a draft may omit it; not enforced.")
        problems = summary_section_drift(text, engine_rule())
        self.assertEqual(
            ["says 'not enforced', but goc validate rejects a published card without one"], problems
        )

    def test_dropping_a_failure_mode_fires(self) -> None:
        current = SKILL_BODY.read_text(encoding="utf-8")
        prose = section(current, SUMMARY_HEADING)
        self.assertIsNotNone(prose)
        for mode, (_, words) in FAILURE_MODES.items():
            with self.subTest(mode=mode):
                text = f"{SUMMARY_HEADING}\n\n{words.sub('X', prose)}\n"
                self.assertIn(
                    f"does not name the {mode!r} failure goc validate rejects",
                    summary_section_drift(text, engine_rule()),
                )

    def test_naming_a_failure_the_engine_accepts_fires(self) -> None:
        current = SKILL_BODY.read_text(encoding="utf-8")
        lenient = replace(engine_rule(), rejected=engine_rule().rejected - {"blank"})
        self.assertIn("names a 'blank' failure goc validate accepts", summary_section_drift(current, lenient))

    def test_a_draft_exemption_the_engine_does_not_grant_fires(self) -> None:
        current = SKILL_BODY.read_text(encoding="utf-8")
        strict = replace(engine_rule(), draft_may_omit=False)
        self.assertIn(
            "mentions a draft exemption goc validate does not grant", summary_section_drift(current, strict)
        )

    def test_a_renamed_section_fails_instead_of_passing_empty(self) -> None:
        text = self.PRE_FIX_SECTION.replace("### `summary`", "### `summary` — the triage line")
        problems = summary_section_drift(text, engine_rule())
        self.assertEqual(1, len(problems))
        self.assertIn("matches nothing", problems[0])

    def test_dropping_the_release_refusal_from_a_draft_passage_fires(self) -> None:
        rule = engine_rule()
        for label, (path, heading) in RELEASE_PASSAGES.items():
            with self.subTest(passage=label):
                prose = section(path.read_text(encoding="utf-8"), heading)
                self.assertIsNotNone(prose)
                text = f"{heading}\n\n{prose.replace('`summary`', 'triage line')}\n"
                self.assertIsNotNone(release_passage_drift(text, heading, rule))


if __name__ == "__main__":
    unittest.main()
