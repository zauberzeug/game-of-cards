"""Regression: goc names an unreadable config.yaml instead of running on its defaults.

Card: unparseable-config-yaml-is-silently-ignored-and-auto-commit-turns-back-on.

`load_deck_config()` used to turn any parse failure into `{}` without a word.
Each caller then applied its own default, and those defaults reverse the file:
`auto_commit: false` started committing, `closure_on_integration: true`
stopped guarding `goc done`, `goc attest` reported that no checks were
configured, the shared-deck opt-in of a linked worktree was dropped, and
`goc upgrade` guessed the skills source. The vendored parser rejects valid
YAML outside its subset — a leading `---`, a folded `>` scalar — so an
ordinary hand edit was enough.

Each test breaks the config one way and runs the verb whose behaviour the
config changes, through the checked-out engine's launcher. The verb must exit
2, name the file, the line and the reason, and write nothing: no commit, no
card change, no closure, no attestation, no vendored skills.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

LAUNCHER = ROOT / "goc" / "_launch.py"
TEMPLATE = ROOT / "goc" / "templates" / "game_of_cards" / "config.yaml"
TITLE = "fixture-card"

CARD = """---
title: {title}
summary: "A fixture card."
status: {status}
stage: null
contribution: medium
created: "2026-11-01T00:00:00Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug]
definition_of_done: |
  - [{box}] MECHANICAL: the fixture step runs
---

# {title}

Fixture body.
"""

# A layer-2 check whose description uses a folded scalar: valid YAML, which
# the vendored parser rejects on the `description: >` line.
FOLDED_CHECK = (
    "layer_2_project_dod:\n"
    "  - name: tests\n"
    "    kind: automated\n"
    "    cmd: [\"true\"]\n"
    "    description: >\n"
    "      Runs the project tests.\n"
)


class _ScratchRepo(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        home = self.tmp / "home"
        home.mkdir()
        self.env = {k: v for k, v in os.environ.items()
                    if not k.startswith(("GOC_", "CLAUDE", "CODEX_", "GIT_"))}
        self.env.update(
            PYTHONPATH=str(ROOT), HOME=str(home),
            GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_NOSYSTEM="1",
            GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
            GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
            GIT_CEILING_DIRECTORIES=str(self.tmp),
        )
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git(self.repo, "init", "-q", "-b", "main")
        self.config = self.repo / ".game-of-cards" / "config.yaml"
        (self.repo / ".game-of-cards" / "deck").mkdir(parents=True)

    def git(self, cwd: Path, *args: str) -> str:
        r = subprocess.run(["git", *args], cwd=cwd, env=self.env, capture_output=True, text=True)
        self.assertEqual(0, r.returncode, msg=f"git {' '.join(args)}: {r.stderr}")
        return r.stdout

    def goc(self, cwd: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(LAUNCHER), *args], cwd=cwd, env=self.env,
                              capture_output=True, text=True, timeout=120)

    def write_card(self, *, status: str = "open", ticked: bool = False) -> Path:
        card = self.repo / ".game-of-cards" / "deck" / TITLE
        card.mkdir()
        (card / "README.md").write_text(
            CARD.format(title=TITLE, status=status, box="x" if ticked else " "))
        (card / "log.md").write_text("")
        return card

    def commit_all(self) -> None:
        self.git(self.repo, "add", "-A")
        self.git(self.repo, "commit", "-q", "-m", "fixture")

    def commits(self) -> int:
        return int(self.git(self.repo, "rev-list", "--count", "HEAD").strip())

    def snapshot(self, card: Path) -> dict[str, str]:
        return {p.name: p.read_text() for p in sorted(card.iterdir())}

    def template(self, *, auto_commit: bool = True) -> str:
        text = TEMPLATE.read_text(encoding="utf-8")
        self.assertIn("  auto_commit: true\n", text, msg="template drift: auto_commit moved")
        return text.replace("  auto_commit: true\n", f"  auto_commit: {str(auto_commit).lower()}\n", 1)

    def assert_refused(self, r: subprocess.CompletedProcess, config: Path, line_and_reason: str) -> None:
        """Exit 2 naming the file, the line and the reason — never a traceback."""
        self.assertEqual(2, r.returncode, msg=f"stdout:\n{r.stdout}\nstderr:\n{r.stderr}")
        self.assertIn(f"ERROR: {config}: {line_and_reason}", r.stderr)
        self.assertNotIn("Traceback", r.stderr)


class UnreadableConfigIsRefusedTest(_ScratchRepo):
    def test_claim_refuses_instead_of_committing_on_the_defaults(self) -> None:
        card = self.write_card()
        self.config.write_text(self.template(auto_commit=False))
        self.commit_all()
        self.config.write_text("---\n" + self.template(auto_commit=False))
        before, files = self.commits(), self.snapshot(card)

        r = self.goc(self.repo, "status", TITLE, "active")

        self.assert_refused(r, self.config, "line 1: '---' is not a valid 'key: value' mapping entry")
        self.assertEqual(before, self.commits(), msg="the claim was committed on the defaults")
        self.assertEqual(files, self.snapshot(card), msg="the card changed before the refusal")

    def test_done_refuses_instead_of_closing_without_the_integration_guard(self) -> None:
        card = self.write_card(status="active", ticked=True)
        self.config.write_text(
            FOLDED_CHECK + "workflow:\n  auto_commit: false\n  closure_on_integration: true\n")
        files = self.snapshot(card)

        r = self.goc(self.repo, "done", TITLE)

        self.assert_refused(r, self.config, "line ")
        self.assertIn("folded scalars (>) not supported", r.stderr)
        self.assertEqual(files, self.snapshot(card), msg="goc done closed the card on the defaults")

    def test_attest_names_the_file_instead_of_reporting_empty_check_lists(self) -> None:
        card = self.write_card(status="active")
        self.config.write_text("---\n" + self.template())
        files = self.snapshot(card)

        r = self.goc(self.repo, "attest", TITLE, "--non-interactive")

        self.assert_refused(r, self.config, "line 1: ")
        self.assertNotIn("no closure checks configured", r.stderr)
        self.assertEqual(files, self.snapshot(card))

    def test_linked_worktree_refuses_when_the_primary_config_does_not_parse(self) -> None:
        # The committed config opts into the shared deck and parses, so the
        # linked checkout's own copy does too. Only the primary's working
        # copy, which decides the redirect, is broken.
        shared = "workflow:\n  auto_commit: false\n  worktree_deck: shared\n"
        self.config.write_text(shared)
        self.write_card()
        self.commit_all()
        linked = self.tmp / "linked"
        self.git(self.repo, "worktree", "add", "-q", "-b", "feature", str(linked))
        self.config.write_text("workflow:\n\tauto_commit: false\n  worktree_deck: shared\n")

        r = self.goc(linked, "status", TITLE, "active")

        self.assert_refused(r, self.config, "line 2: tabs are not allowed as indentation")
        for root in (self.repo, linked):
            readme = root / ".game-of-cards" / "deck" / TITLE / "README.md"
            self.assertIn("status: open", readme.read_text(), msg=f"claimed in {root}")

    def test_read_views_and_validate_refuse_too_and_help_still_runs(self) -> None:
        self.write_card()
        self.config.write_text("---\n" + self.template())
        for argv in ([], ["show", TITLE], ["validate"]):
            with self.subTest(argv=argv):
                self.assert_refused(self.goc(self.repo, *argv), self.config, "line 1: ")
        r = self.goc(self.repo, "--help")
        self.assertEqual(0, r.returncode, msg=r.stderr)

    def test_non_mapping_config_is_refused_rather_than_read_as_empty(self) -> None:
        card = self.write_card()
        self.config.write_text("- auto_commit: false\n")
        files = self.snapshot(card)

        r = self.goc(self.repo, "status", TITLE, "active", "--no-commit")

        self.assert_refused(r, self.config, "the file parsed to a list")
        self.assertEqual(files, self.snapshot(card))

    def test_empty_config_still_reads_as_no_settings(self) -> None:
        self.write_card()
        self.config.write_text("# every setting left at its default\n")
        r = self.goc(self.repo, "status", TITLE, "active", "--no-commit")
        self.assertEqual(0, r.returncode, msg=r.stderr)


class UnreadableConfigRefusesUpgradeTest(_ScratchRepo):
    def test_upgrade_refuses_instead_of_guessing_the_skills_source(self) -> None:
        # A plugin-mode install pins `skills_source: plugin`. Read as no config,
        # the source falls back to `auto`, finds no plugin on this host, and
        # vendors the skills into a repo that chose the plugin.
        self.git(self.repo, "commit", "-q", "--allow-empty", "-m", "init")
        (self.repo / ".game-of-cards" / "deck").rmdir()
        r = self.goc(self.repo, "install", "--agents", "claude")
        self.assertEqual(0, r.returncode, msg=r.stderr)
        self.assertIn("skills_source: plugin", self.config.read_text())
        self.config.write_text("---\n" + self.config.read_text())

        r = self.goc(self.repo, "upgrade")

        self.assert_refused(r, self.config, "line 1: ")
        self.assertFalse((self.repo / ".claude" / "skills").exists(),
                         msg="upgrade vendored the skills on the defaults")


if __name__ == "__main__":
    unittest.main()
