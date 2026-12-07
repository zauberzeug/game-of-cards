"""`goc attest`'s `schema-validates` check fails a card `goc validate` rejects.

`attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check`:
the skills list schema validity among the GoC-wide (layer-3) closure checks
attest records, but no derived check by that name existed and the shipped
`config.yaml` listed only the other three. A card carrying a tag the schema
does not know attested `Attestation OK.` (exit 0) beside `goc validate` exit 1,
and `goc done` closed it.

`schema-validates` runs `validate_card` — the per-card rules `goc validate`
applies — on the closing card. These tests hold the check itself and the
shipped path: the real CLI, under a copy of the shipped config.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from goc import engine  # noqa: E402

CHECK = {"name": "schema-validates", "kind": "derived"}
BAD_TAG = "not-a-canonical-tag"
CLOSURE_ENTRY = "## 2026-12-07T00:00:00Z — Closure\n\n- **What changed**: the fix landed.\n"


def _readme(title: str, *, tags: str = "[bug]", advances: str = "[]", advanced_by: str = "[]") -> str:
    return f"""\
---
title: {title}
summary: "A card about to close."
status: active
stage: null
contribution: low
created: "2026-12-01T00:00:00Z"
closed_at: null
human_gate: none
advances: {advances}
advanced_by: {advanced_by}
tags: {tags}
definition_of_done: |
  - [x] TDD: the work is done
---

# {title}

The authored body.
"""


class SchemaValidatesCheckTest(unittest.TestCase):
    """The derived check on a loaded card, without the CLI around it."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.deck = Path(tmp.name)

    def _card(self, title: str, readme: str) -> engine.Card:
        card_dir = self.deck / title
        card_dir.mkdir()
        (card_dir / "README.md").write_text(readme)
        card = engine.load_card(card_dir)
        assert card is not None
        return card

    def _check(self, card: engine.Card, others: tuple[engine.Card, ...] = ()) -> tuple[bool, str]:
        return engine._run_derived_check(CHECK, card, [card, *others], "2026-12-07")

    def test_a_schema_valid_card_passes(self) -> None:
        card = self._card("valid-card", _readme("valid-card"))

        self.assertEqual((True, "passes goc validate's per-card rules"), self._check(card))

    def test_an_unknown_tag_fails_and_names_the_error(self) -> None:
        card = self._card("tagged-card", _readme("tagged-card", tags=f"[{BAD_TAG}]"))

        ok, summary = self._check(card)

        self.assertFalse(ok)
        self.assertTrue(
            summary.startswith(f"1 schema error: tags: unknown tag '{BAD_TAG}'"), summary
        )

    def test_the_failure_names_what_validate_card_reports(self) -> None:
        # Same rule set as `goc validate`, minus the card-title prefix the log
        # block's own line makes redundant.
        card = self._card("tagged-card", _readme("tagged-card", tags=f"[{BAD_TAG}]"))
        [error] = engine.validate_card(card, engine.load_schema(), {card.title})

        ok, summary = self._check(card)

        self.assertFalse(ok)
        self.assertEqual(f"1 schema error: {error.removeprefix('tagged-card: ')}", summary)

    def test_an_advanced_by_title_no_card_has_fails(self) -> None:
        card = self._card(
            "downstream-card", _readme("downstream-card", advanced_by="\n  - no-such-upstream")
        )

        ok, summary = self._check(card)

        self.assertFalse(ok)
        self.assertIn("advanced_by: references unknown title 'no-such-upstream'", summary)

    def test_an_upstream_that_exists_in_the_deck_is_not_an_error(self) -> None:
        upstream = self._card("upstream-card", _readme("upstream-card", advances="\n  - downstream-card"))
        card = self._card(
            "downstream-card", _readme("downstream-card", advanced_by="\n  - upstream-card")
        )

        self.assertEqual((True, "passes goc validate's per-card rules"), self._check(card, (upstream,)))

    def test_a_crash_inside_validate_card_is_a_failed_check(self) -> None:
        # Patched rather than provoked: the shapes that crash `validate_card`
        # today are open defects of their own, and fixing one must not turn
        # this test into a test of its typed error.
        card = self._card("crashing-card", _readme("crashing-card"))
        with mock.patch.object(engine, "validate_card", side_effect=TypeError("unhashable type: 'list'")):
            ok, summary = self._check(card)

        self.assertFalse(ok)
        self.assertEqual(
            "goc validate's per-card rules crash on this card (TypeError: unhashable type: 'list')", summary
        )

    def test_more_than_three_errors_are_counted_and_the_rest_summarised(self) -> None:
        tags = "[" + ", ".join(f"unknown-tag-{n}" for n in range(5)) + "]"
        card = self._card("noisy-card", _readme("noisy-card", tags=tags))

        ok, summary = self._check(card)

        self.assertFalse(ok)
        self.assertTrue(summary.startswith("5 schema errors: tags: unknown tag 'unknown-tag-0'"), summary)
        self.assertTrue(summary.endswith(" (+2 more)"), summary)
        self.assertEqual(3, summary.count("unknown tag"), summary)
        self.assertNotIn("noisy-card: ", summary)


class SchemaValidatesAttestPathTest(unittest.TestCase):
    """The shipped path: `goc attest` under a copy of the shipped config."""

    TITLE = "closing-card"

    def _attest(self, readme: str, *, canonical_tags_md: str | None = None) -> tuple[subprocess.CompletedProcess, str]:
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp)
            (cwd / ".game-of-cards").mkdir()
            shutil.copyfile(
                ROOT / "goc" / "templates" / "game_of_cards" / "config.yaml",
                cwd / ".game-of-cards" / "config.yaml",
            )
            if canonical_tags_md is not None:
                (cwd / ".game-of-cards" / "canonical-tags.md").write_text(canonical_tags_md)
            card_dir = cwd / ".game-of-cards" / "deck" / self.TITLE
            card_dir.mkdir(parents=True)
            (card_dir / "README.md").write_text(readme)
            (card_dir / "log.md").write_text(CLOSURE_ENTRY)
            env = os.environ.copy()
            env.pop("GOC_WORKTREE_DECK", None)
            result = subprocess.run(
                [sys.executable, str(ROOT / "goc" / "_launch.py"), "attest", self.TITLE, "--non-interactive"],
                cwd=cwd,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            return result, (card_dir / "log.md").read_text()

    def test_a_card_validate_rejects_fails_attestation_naming_the_error(self) -> None:
        result, log = self._attest(_readme(self.TITLE, tags=f"[{BAD_TAG}]"))

        output = f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}"
        self.assertEqual(2, result.returncode, output)
        self.assertNotIn("Attestation OK.", result.stdout)
        self.assertIn(f"[ ] schema-validates — 1 schema error: tags: unknown tag '{BAD_TAG}'", result.stdout)
        self.assertIn(f"- [ ] schema-validates FAIL — 1 schema error: tags: unknown tag '{BAD_TAG}'", log)

    def test_a_schema_valid_card_still_attests(self) -> None:
        result, log = self._attest(_readme(self.TITLE))

        output = f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}"
        self.assertEqual(0, result.returncode, output)
        self.assertIn("Attestation OK.", result.stdout)
        self.assertIn("[x] schema-validates — passes goc validate's per-card rules", result.stdout)
        self.assertIn("- [x] schema-validates — passes goc validate's per-card rules", log)

    def test_a_card_validate_cannot_evaluate_fails_without_a_traceback(self) -> None:
        # A nested list inside `tags` crashes `validate_card` (and so
        # `goc validate`); attest must record a failed check and still write
        # its block, never end on the traceback. Only the outcome is held, so
        # a later typed error for this shape keeps the test green.
        result, log = self._attest(_readme(self.TITLE, tags="[bug, [a, b]]"))

        output = f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}"
        self.assertEqual(2, result.returncode, output)
        self.assertNotIn("Traceback", result.stderr, output)
        self.assertIn("[ ] schema-validates — ", result.stdout)
        self.assertIn("- [ ] schema-validates FAIL — ", log)
        self.assertIn("- [x] dod-100-percent", log)

    def test_a_project_local_tag_passes_as_it_does_in_validate(self) -> None:
        # `goc validate` merges `.game-of-cards/canonical-tags.md` into the
        # schema's tag set; the check must read the same set, or every
        # consuming repo with its own tags fails attestation on them.
        tags_md = "# Tags\n\n```yaml\ncanonical_tags:\n  - project-tag\n```\n"

        result, _ = self._attest(_readme(self.TITLE, tags="[project-tag]"), canonical_tags_md=tags_md)

        self.assertEqual(0, result.returncode, f"stdout:\n{result.stdout}\n\nstderr:\n{result.stderr}")
        self.assertIn("[x] schema-validates", result.stdout)


if __name__ == "__main__":
    unittest.main()
