"""Every enumeration of the GoC-wide (layer-3) closure checks names the set goc implements.

`attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check`:
the card-schema and finish-card skills listed schema validity among the
layer-3 checks `goc attest` records, but no derived check by that name existed
and the shipped `config.yaml` listed only the other three, so a card
`goc validate` rejects attested clean and closed. The fix added
`schema-validates`; this guard keeps the engine, the shipped config and the
prose on one set.

Nothing here restates the set. It is `engine.DERIVED_CHECKS`, the mapping
`_run_derived_check` dispatches through, so a check the engine gains or loses
turns this red until the shipped config and every enumerating passage agree.
Each passage is found by an anchor phrase and read for its backticked check
names; an anchor that stops matching fails loudly instead of passing with
nothing to compare. The plugin and in-repo skill mirrors are held to these
templates by the sync and port drift guards, so only the templates are read.
This guards the project's own docs, not goc semantics, so it lives in `tests/`.
"""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from goc import engine  # noqa: E402
from goc._vendor import yaml_lite  # noqa: E402

SHIPPED_CONFIG = Path("goc/templates/game_of_cards/config.yaml")
SKILLS = Path("goc/templates/skills")

# Each passage that enumerates the layer-3 checks: the file, and a pattern
# whose group 1 is the enumeration itself.
PASSAGES = {
    "card-schema reference, DoD layers": (
        SKILLS / "card-schema" / "reference.md",
        re.compile(r"Layer 3 covers (.*?\.)(?=\s)", re.DOTALL),
    ),
    "finish-card reference, why attest exists": (
        SKILLS / "finish-card" / "reference.md",
        re.compile(r"GoC-wide rules\s*\((.*?)\)", re.DOTALL),
    ),
    "finish-card reference, derived checks bullet": (
        SKILLS / "finish-card" / "reference.md",
        re.compile(r"\*\*Derived checks\*\*(.*?)\n- ", re.DOTALL),
    ),
    "finish-card SKILL.md, Step 5": (
        SKILLS / "finish-card" / "SKILL.md",
        re.compile(r"derived card-state checks\s*\((.*?)\)", re.DOTALL),
    ),
}

# A check name as a config gives it: lowercase words joined by hyphens.
CHECK_NAME = re.compile(r"`([a-z0-9]+(?:-[a-z0-9]+)+)`")


def implemented() -> list[str]:
    return list(engine.DERIVED_CHECKS)


def layer_3_entries(config_text: str) -> list[dict]:
    config = yaml_lite.safe_load(config_text) or {}
    return list(config.get("layer_3_goc_dod") or [])


def named_checks(text: str, anchor: re.Pattern) -> set[str] | None:
    """The backticked check names in the passage `anchor` finds, or None when it finds none."""
    match = anchor.search(text)
    if match is None:
        return None
    return set(CHECK_NAME.findall(match.group(1)))


def passage_drift(text: str, anchor: re.Pattern, expected: list[str]) -> str | None:
    """What is wrong with one passage's enumeration, or None when it names exactly `expected`."""
    names = named_checks(text, anchor)
    if names is None:
        return f"anchor {anchor.pattern!r} matches nothing — the passage moved or was reworded"
    missing = sorted(set(expected) - names)
    extra = sorted(names - set(expected))
    if not missing and not extra:
        return None
    return f"missing {missing}, names checks goc does not implement {extra}"


def config_drift(config_text: str, expected: list[str]) -> str | None:
    """What is wrong with a config's `layer_3_goc_dod`, or None when it lists `expected` in order."""
    entries = layer_3_entries(config_text)
    names = [entry.get("name") for entry in entries]
    if names != expected:
        return f"layer_3_goc_dod lists {names}, goc implements {expected}"
    not_derived = [entry.get("name") for entry in entries if entry.get("kind") != "derived"]
    if not_derived:
        return f"layer_3_goc_dod entries not of kind derived: {not_derived}"
    return None


class Layer3CheckNamesTest(unittest.TestCase):
    def test_every_implemented_check_dispatches(self) -> None:
        card = engine.Card(
            title="probe", path=ROOT / "probe", frontmatter={"title": "probe"}, body="", dod_open=0, dod_done=0
        )
        for name in implemented():
            with self.subTest(check=name):
                _, summary = engine._run_derived_check({"name": name}, card, [card], "2026-12-07")
                self.assertNotIn("unknown derived check", summary)

    def test_a_name_goc_does_not_implement_is_still_refused(self) -> None:
        card = engine.Card(
            title="probe", path=ROOT / "probe", frontmatter={"title": "probe"}, body="", dod_open=0, dod_done=0
        )
        self.assertEqual(
            (False, "unknown derived check 'no-such-check'"),
            engine._run_derived_check({"name": "no-such-check"}, card, [card], "2026-12-07"),
        )

    def test_the_shipped_config_lists_every_implemented_check(self) -> None:
        self.assertIsNone(config_drift((ROOT / SHIPPED_CONFIG).read_text(), implemented()))

    def test_every_enumerating_passage_names_the_implemented_set(self) -> None:
        for label, (path, anchor) in PASSAGES.items():
            with self.subTest(passage=label):
                self.assertIsNone(passage_drift((ROOT / path).read_text(), anchor, implemented()), path)


class PreFixTextFiresTest(unittest.TestCase):
    """The guard turns red on the drift it was written for, and on its neighbours."""

    PRE_FIX_ENGINE = ["advanced-by-closed", "dod-100-percent", "log-md-closure-entry"]

    def assertNamesDrift(self, text: str, passage: str) -> None:
        """The passage's anchor still finds it, and what it names is wrong."""
        drift = passage_drift(text, PASSAGES[passage][1], implemented())
        self.assertIsNotNone(drift)
        self.assertNotIn("matches nothing", drift)
        self.assertIn("schema-validates", drift)

    def test_pre_fix_card_schema_sentence_fires(self) -> None:
        text = (
            "audits / no-debug / doc-consistency. Layer 3 covers schema-validates\n"
            "/ advanced_by-closed / log.md-has-closure-entry / DoD-100%.\n"
            "`Skill(finish-card)` Step 5 runs `goc attest <title>`, which appends\n"
        )
        self.assertNamesDrift(text, "card-schema reference, DoD layers")

    def test_pre_fix_finish_card_reference_rules_fire(self) -> None:
        text = (
            'Why attest (Step 5) exists: implicit DoD layers — project-wide rules\n'
            '("tests pass, ruff green, audit pass") and GoC-wide rules ("schema\n'
            'valid, advanced_by closed, log.md has closure entry, DoD 100%") — are\n'
        )
        self.assertNamesDrift(text, "finish-card reference, why attest exists")

    def test_pre_fix_derived_checks_bullet_fires(self) -> None:
        text = (
            "- **Derived checks** compute from card state (DoD %, advanced_by\n"
            "  closure, log.md grep for the closure section).\n"
            "- **Manual checks** (`audit`, `no-debug-code`) prompt the closer\n"
        )
        self.assertNamesDrift(text, "finish-card reference, derived checks bullet")

    def test_pre_fix_step_5_parenthetical_fires(self) -> None:
        text = (
            "(pytest, ruff, `goc validate`), derived card-state checks (DoD %,\n"
            "`advanced_by` closure, closure-entry grep), and interactive\n"
        )
        self.assertNamesDrift(text, "finish-card SKILL.md, Step 5")

    def test_pre_fix_shipped_config_fires(self) -> None:
        config = (
            "layer_2_project_dod: []\nlayer_3_goc_dod:\n"
            "  - name: advanced-by-closed\n    kind: derived\n"
            "  - name: dod-100-percent\n    kind: derived\n"
            "  - name: log-md-closure-entry\n    kind: derived\n"
        )
        self.assertIsNotNone(config_drift(config, implemented()))

    def test_a_passage_missing_one_implemented_name_fires(self) -> None:
        # Backticked and well-formed, but one check short: the shape the next
        # added check would leave behind in prose nobody updated.
        text = "derived card-state checks (`advanced-by-closed`, `dod-100-percent`, `log-md-closure-entry`)"
        self.assertNamesDrift(text, "finish-card SKILL.md, Step 5")

    def test_a_passage_naming_an_unimplemented_check_fires(self) -> None:
        # The original defect: prose promising a check the engine lacks. The
        # current docs measured against the pre-fix engine are that state.
        for label, (path, anchor) in PASSAGES.items():
            with self.subTest(passage=label):
                drift = passage_drift((ROOT / path).read_text(), anchor, self.PRE_FIX_ENGINE)
                self.assertIsNotNone(drift)
                self.assertIn("schema-validates", drift)

    def test_a_config_kind_other_than_derived_fires(self) -> None:
        config = "layer_3_goc_dod:\n" + "".join(
            f"  - name: {name}\n    kind: {'manual' if i == 0 else 'derived'}\n"
            for i, name in enumerate(implemented())
        )
        self.assertIsNotNone(config_drift(config, implemented()))

    def test_a_reworded_passage_fails_instead_of_passing_empty(self) -> None:
        text = "Layer three is the GoC-wide set; see the shipped config for its names"
        drift = passage_drift(text, PASSAGES["card-schema reference, DoD layers"][1], implemented())
        self.assertIsNotNone(drift)
        self.assertIn("matches nothing", drift)


if __name__ == "__main__":
    unittest.main()
