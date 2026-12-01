"""Regression: closure_on_integration tests the HEAD of the checkout being closed.

Card: closure-on-integration-checks-the-primary-checkout-not-the-worktree-being-closed.

Under `workflow.worktree_deck: shared`, goc run from a linked worktree reads
and writes the deck in the primary working tree (`DECK_ROOT`), while the work
being closed is the worktree's own checkout (`REPO_ROOT`). The integration
check ran `git merge-base --is-ancestor HEAD origin/main` in `DECK_ROOT`, so
it tested the primary's HEAD: unmerged worktree work closed with exit 0, and
work already on origin/main was refused whenever the primary held an unpushed
commit, the state an auto-committed claim leaves behind.

The end-to-end tests build a bare origin, a primary on `main` holding the deck
and a linked worktree on `feature`. They claim the card from the worktree (the
claim auto-commits in the primary) and run `goc done` there through the
checked-out engine's launcher. Before each close, git is asked which HEAD is
on origin/main, so each test runs the scenario its name says. The unit test
pins the tree the check runs `git merge-base` in.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from goc import engine  # noqa: E402

LAUNCHER = ROOT / "goc" / "_launch.py"
TITLE = "ship-feature"
REFUSAL = "closure_on_integration is enabled and HEAD is not reachable from origin/main"
CONFIG = "workflow:\n  worktree_deck: shared\n  closure_on_integration: true\n"

CARD = f"""---
title: {TITLE}
summary: "A fixture card."
status: open
stage: null
contribution: medium
created: "2026-11-01T00:00:00Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug]
definition_of_done: |
  - [x] MECHANICAL: the feature ships
---

# {TITLE}

Fixture body.
"""


class SharedWorktreeClosureTest(unittest.TestCase):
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
            # The isolated config keeps the hardening bot sessions run under
            # (tests/test_bare_repository_fixtures_name_their_git_dir.py).
            GIT_CONFIG_COUNT="1",
            GIT_CONFIG_KEY_0="safe.bareRepository", GIT_CONFIG_VALUE_0="explicit",
            GIT_AUTHOR_NAME="Fixture", GIT_AUTHOR_EMAIL="fixture@example.invalid",
            GIT_COMMITTER_NAME="Fixture", GIT_COMMITTER_EMAIL="fixture@example.invalid",
            GIT_CEILING_DIRECTORIES=str(self.tmp),
        )
        origin = self.tmp / "origin.git"
        self.git(self.tmp, "init", "-q", "--bare", "-b", "main", str(origin))
        self.primary = self.tmp / "primary"
        self.git(self.tmp, "init", "-q", "-b", "main", str(self.primary))
        self.git(self.primary, "remote", "add", "origin", str(origin))
        card = self.primary / ".game-of-cards" / "deck" / TITLE
        card.mkdir(parents=True)
        (card / "README.md").write_text(CARD)
        (card / "log.md").write_text("")
        (self.primary / ".game-of-cards" / "config.yaml").write_text(CONFIG)
        (self.primary / "app.txt").write_text("v1\n")
        self.git(self.primary, "add", "-A")
        self.git(self.primary, "commit", "-q", "-m", "seed")
        self.git(self.primary, "push", "-q", "-u", "origin", "main")
        self.wt = self.tmp / "wt"
        self.git(self.primary, "worktree", "add", "-q", "-b", "feature", str(self.wt))

    def git(self, cwd: Path, *args: str) -> str:
        r = subprocess.run(["git", *args], cwd=cwd, env=self.env, capture_output=True, text=True)
        self.assertEqual(0, r.returncode, msg=f"git {' '.join(args)}: {r.stderr}")
        return r.stdout

    def goc(self, cwd: Path, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(LAUNCHER), *args], cwd=cwd, env=self.env,
                              capture_output=True, text=True, timeout=120)

    def on_origin_main(self, cwd: Path) -> bool:
        """Whether HEAD in `cwd` is reachable from origin/main, asked of git directly."""
        self.git(cwd, "fetch", "--quiet", "origin", "main")
        r = subprocess.run(["git", "merge-base", "--is-ancestor", "HEAD", "origin/main"],
                           cwd=cwd, env=self.env, capture_output=True, text=True)
        self.assertIn(r.returncode, (0, 1), msg=r.stderr)
        return r.returncode == 0

    def card_status(self) -> str:
        readme = self.primary / ".game-of-cards" / "deck" / TITLE / "README.md"
        fm, _ = engine.parse_frontmatter(readme.read_text())
        return fm["status"]

    def claim_from_worktree(self) -> None:
        """Claim from the worktree. The claim lands, and auto-commits, in the
        primary: the proof that shared mode is on."""
        before = self.git(self.primary, "rev-parse", "HEAD")
        r = self.goc(self.wt, "status", TITLE, "active")
        self.assertEqual(0, r.returncode, msg=r.stderr)
        self.assertEqual("active", self.card_status())
        self.assertNotEqual(before, self.git(self.primary, "rev-parse", "HEAD"),
                            msg="the claim did not auto-commit in the primary")

    def commit_work_in_worktree(self) -> None:
        (self.wt / "app.txt").write_text("v2\n")
        self.git(self.wt, "commit", "-q", "-am", "feature work")

    def test_unmerged_worktree_work_is_refused(self) -> None:
        self.claim_from_worktree()
        self.git(self.primary, "push", "-q", "origin", "main")
        self.commit_work_in_worktree()
        self.assertFalse(self.on_origin_main(self.wt))
        self.assertTrue(self.on_origin_main(self.primary))

        r = self.goc(self.wt, "done", TITLE)

        self.assertEqual(2, r.returncode, msg=f"unmerged worktree work closed:\n{r.stdout}{r.stderr}")
        self.assertIn(REFUSAL, r.stderr)
        self.assertEqual("active", self.card_status())

    def test_integrated_worktree_work_closes_while_the_primary_holds_an_unpushed_claim(self) -> None:
        self.claim_from_worktree()
        self.commit_work_in_worktree()
        self.git(self.wt, "push", "-q", "origin", "HEAD:main")
        self.assertTrue(self.on_origin_main(self.wt))
        self.assertFalse(self.on_origin_main(self.primary))

        r = self.goc(self.wt, "done", TITLE)

        self.assertEqual(0, r.returncode, msg=f"integrated worktree work refused:\n{r.stdout}{r.stderr}")
        self.assertNotIn("skipping check", r.stderr)
        self.assertEqual("done", self.card_status())


class ReachabilityCheckTreeTest(unittest.TestCase):
    def test_merge_base_runs_in_repo_root_not_deck_root(self) -> None:
        """`git merge-base` runs in REPO_ROOT, the checkout holding the work,
        which differs from DECK_ROOT under worktree_deck: shared."""
        calls: list[tuple[list[str], str]] = []

        def fake_run(cmd, *args, **kwargs):
            calls.append((cmd, kwargs.get("cwd")))
            return SimpleNamespace(returncode=0, stdout="", stderr="")

        with mock.patch.object(engine, "REPO_ROOT", Path("/work/linked-worktree")), \
                mock.patch.object(engine, "DECK_ROOT", Path("/work/primary")), \
                mock.patch.object(engine.subprocess, "run", fake_run), \
                mock.patch.object(engine, "load_deck_config",
                                  return_value={"workflow": {"closure_on_integration": True}}), \
                mock.patch.object(engine, "_deck_is_git_tracked", return_value=True):
            engine._enforce_closure_on_integration_or_exit("demo-card")

        merge_base = [cwd for cmd, cwd in calls if cmd[:2] == ["git", "merge-base"]]
        self.assertEqual([str(Path("/work/linked-worktree"))], merge_base)


if __name__ == "__main__":
    unittest.main()
