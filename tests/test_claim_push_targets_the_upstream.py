"""Regression guard: `workflow.claim_push` publishes a claim to the branch's upstream.

The shipped config template and `claim_push_enabled` say a `claim_push` claim
is pushed to "the remote tracking branch", so that a later conflicting claimer
is refused. The engine ran `git push origin <local branch name>`, which reaches
the tracking branch only when the remote is called `origin` and the local
branch has its upstream's name. Two agents on per-agent branches tracking
`origin/main` each created a side branch on the remote, both printed `pushed`,
and neither was refused while `origin/main` still said `open`. A clone whose
remote is called `upstream` failed every claim with exit 2
(`claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed`).

Each test claims one card on a scratch bare remote, in one topology:

- `main` tracking `origin/main`: the claim lands on `origin/main`, and a stale
  second claimer is still refused;
- two per-agent branches tracking `origin/main`: the first claim lands on
  `origin/main`, the second claimer is refused, and the remote gains no branch;
- a per-agent branch behind `origin/main`: the rejected push is retried after
  a rebase onto `origin/main`, and the claim lands beside the newer work;
- `main` tracking `upstream/main`: the claim lands on `upstream/main`;
- a branch with no upstream: the claim goes to `origin/<branch>`, the
  documented fallback, and the success line says the branch has no remote
  upstream.

The success line and the claim-race message must name the remote branch the
claim was compared against. Git asks for each clone's upstream before the
claim, so each topology is the one its test names.

Git runs under a global config of the test's own (an identity and
`safe.bareRepository = explicit`, so the bare remote is named with
`--git-dir`), with no system config, so a host's signing key or global hooks
cannot decide the result.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CARD = "shared-card"
CARD_TEXT = """\
---
title: shared-card
summary: "A card two workers race to claim."
status: open
stage: null
contribution: medium
created: "2026-12-07T00:00:00Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug]
definition_of_done: |
  - [ ] MECHANICAL: something happens
---

# Shared card
"""
CONFIG = "workflow:\n  auto_commit: true\n  claim_push: true\n"
GITCONFIG = (
    "[user]\n\tname = claim-push-test\n\temail = claim-push-test@example.com\n"
    "[safe]\n\tbareRepository = explicit\n"
)


def _field(readme: str, name: str) -> str | None:
    match = re.search(rf"^{name}: (.*)$", readme, re.MULTILINE)
    return match.group(1).strip() if match else None


class ClaimPushTargetsTheUpstreamTest(unittest.TestCase):
    tmp: Path
    env: dict[str, str]

    @classmethod
    def setUpClass(cls) -> None:
        if shutil.which("git") is None:
            raise unittest.SkipTest("git is not installed")
        tmp = tempfile.TemporaryDirectory(prefix="goc-claim-push-target-")
        cls.addClassCleanup(tmp.cleanup)
        cls.tmp = Path(tmp.name)
        gitconfig = cls.tmp / "gitconfig"
        gitconfig.write_text(GITCONFIG, encoding="utf-8")
        env = {k: v for k, v in os.environ.items() if not k.startswith(("GIT_", "GOC_", "CLAUDE"))}
        env.update(PYTHONPATH=str(ROOT), GIT_CONFIG_GLOBAL=str(gitconfig), GIT_CONFIG_NOSYSTEM="1")
        cls.env = env

    # ── scratch remotes and clones ──────────────────────────────────────────

    def git(self, cwd: Path, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["git", *args], cwd=cwd, env=self.env, capture_output=True, text=True, timeout=60
        )

    def git_ok(self, cwd: Path, *args: str) -> str:
        proc = self.git(cwd, *args)
        if proc.returncode != 0:
            raise AssertionError(f"git {' '.join(args)} failed in {cwd.name}: {proc.stderr.strip()}")
        return proc.stdout.strip()

    def remote_git(self, remote: Path, *args: str) -> str:
        return self.git_ok(remote, f"--git-dir={remote}", *args)

    def seed(self, name: str) -> Path:
        """A bare remote whose `main` holds a deck with one open card and claim_push on."""
        work = self.tmp / name
        work.mkdir()
        remote = work / "remote.git"
        self.git_ok(work, "init", "-q", "--bare", "-b", "main", str(remote))
        seed = work / "seed"
        self.git_ok(work, "init", "-q", "-b", "main", str(seed))
        card_dir = seed / ".game-of-cards" / "deck" / CARD
        card_dir.mkdir(parents=True)
        (seed / ".game-of-cards" / "config.yaml").write_text(CONFIG, encoding="utf-8")
        (card_dir / "README.md").write_text(CARD_TEXT, encoding="utf-8")
        self.git_ok(seed, "add", "-A")
        self.git_ok(seed, "commit", "-q", "-m", "seed deck")
        self.git_ok(seed, "push", "-q", str(remote), "main")
        return remote

    def clone(self, remote: Path, name: str, *, remote_name: str = "origin",
              branch: str | None = None, track: bool = True) -> Path:
        dest = remote.parent / name
        self.git_ok(remote.parent, "clone", "-q", "-o", remote_name, str(remote), str(dest))
        if branch is not None:
            start = ["--track", f"{remote_name}/main"] if track else ["--no-track"]
            self.git_ok(dest, "switch", "-q", "-c", branch, *start)
        return dest

    def assert_upstream(self, clone: Path, expected: str | None) -> None:
        """Git itself must agree on the clone's upstream before the claim runs."""
        proc = self.git(clone, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}")
        actual = proc.stdout.strip() if proc.returncode == 0 else None
        self.assertEqual(actual, expected, f"{clone.name}: the fixture does not build the topology it names")

    def claim(self, clone: Path, who: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, "-m", "goc.cli", "status", CARD, "active", "--worker-who", who],
            cwd=clone, env=self.env, capture_output=True, text=True, timeout=120,
        )

    def remote_card(self, remote: Path, ref: str = "main") -> str:
        return self.remote_git(remote, "show", f"{ref}:.game-of-cards/deck/{CARD}/README.md")

    def remote_branches(self, remote: Path) -> list[str]:
        return self.remote_git(remote, "for-each-ref", "--format=%(refname:short)", "refs/heads/").split()

    # ── verdicts ────────────────────────────────────────────────────────────

    @staticmethod
    def pushed_lines(claim: subprocess.CompletedProcess[str]) -> list[str]:
        return [line.strip() for line in claim.stdout.splitlines() if line.strip().startswith("pushed")]

    def assert_claim_landed(self, claim: subprocess.CompletedProcess[str], remote: Path,
                            where: str, who: str) -> None:
        self.assertEqual(claim.returncode, 0, f"the claim failed:\n{claim.stdout}{claim.stderr}")
        card = self.remote_card(remote)
        self.assertEqual(_field(card, "status"), "active",
                         f"the claim reported {self.pushed_lines(claim)} but {where} does not hold it")
        self.assertIn(who, _field(card, "worker") or "", f"{where} holds someone else's claim")
        self.assertEqual(self.pushed_lines(claim), [f"pushed to {where}"],
                         f"the success line must name {where}, where the claim went:\n{claim.stdout}")

    def assert_refused(self, claim: subprocess.CompletedProcess[str], where: str, by: str) -> None:
        self.assertEqual(claim.returncode, 2, f"a later conflicting claimer was not refused:\n{claim.stdout}{claim.stderr}")
        self.assertIn("claim race", claim.stderr)
        self.assertIn(f"already claimed by {by!r} on {where}", claim.stderr,
                      "the refusal must name the racing worker and the remote branch it was compared against")
        self.assertEqual(self.pushed_lines(claim), [], "a refused claim must not report a push")

    # ── topologies ──────────────────────────────────────────────────────────

    def test_main_tracking_origin_main_lands_there_and_refuses_a_stale_claimer(self) -> None:
        remote = self.seed("same-name")
        first, stale = self.clone(remote, "first"), self.clone(remote, "stale")
        self.assert_upstream(first, "origin/main")
        self.assert_upstream(stale, "origin/main")
        self.assert_claim_landed(self.claim(first, "worker-1"), remote, "origin/main", "worker-1")
        self.assert_refused(self.claim(stale, "worker-2"), "origin/main", by="worker-1")
        self.assertEqual(self.remote_branches(remote), ["main"])

    def test_per_agent_branches_tracking_origin_main_race_on_origin_main(self) -> None:
        remote = self.seed("per-agent")
        a = self.clone(remote, "a", branch="agent-a")
        b = self.clone(remote, "b", branch="agent-b")
        self.assert_upstream(a, "origin/main")
        self.assert_upstream(b, "origin/main")
        self.assert_claim_landed(self.claim(a, "agent-a"), remote, "origin/main", "agent-a")
        self.assert_refused(self.claim(b, "agent-b"), "origin/main", by="agent-a")
        self.assertEqual(self.remote_branches(remote), ["main"],
                         "a claim created a side branch on the remote that no other worker reads")

    def test_a_per_agent_claim_behind_origin_main_rebases_onto_it_and_lands(self) -> None:
        # The rejected push is retried after a rebase onto the fetched upstream;
        # rebasing onto anything else leaves the retry as stale as the first push.
        remote = self.seed("behind")
        a = self.clone(remote, "a", branch="agent-a")
        self.assert_upstream(a, "origin/main")
        seed = remote.parent / "seed"
        (seed / "unrelated.txt").write_text("work that landed after the clone\n", encoding="utf-8")
        self.git_ok(seed, "add", "unrelated.txt")
        self.git_ok(seed, "commit", "-q", "-m", "unrelated work")
        self.git_ok(seed, "push", "-q", str(remote), "main")
        claim = self.claim(a, "agent-a")
        self.assertEqual(claim.returncode, 0, f"the claim failed:\n{claim.stdout}{claim.stderr}")
        self.assertEqual(self.pushed_lines(claim), ["pushed to origin/main (after rebase)"], claim.stdout)
        self.assertEqual(_field(self.remote_card(remote), "status"), "active")
        self.assertEqual(self.remote_git(remote, "ls-tree", "--name-only", "main", "unrelated.txt"),
                         "unrelated.txt", "the claim replaced the work origin/main had moved on to")
        self.assertEqual(self.remote_branches(remote), ["main"])

    def test_main_tracking_upstream_main_lands_on_upstream_main(self) -> None:
        remote = self.seed("non-origin")
        clone = self.clone(remote, "u", remote_name="upstream")
        self.assert_upstream(clone, "upstream/main")
        self.assert_claim_landed(self.claim(clone, "worker-u"), remote, "upstream/main", "worker-u")
        self.assertEqual(self.remote_branches(remote), ["main"])

    def test_a_branch_without_upstream_pushes_to_its_namesake_and_says_so(self) -> None:
        remote = self.seed("no-upstream")
        clone = self.clone(remote, "s", branch="solo", track=False)
        self.assert_upstream(clone, None)
        claim = self.claim(clone, "worker-s")
        self.assertEqual(claim.returncode, 0, f"the claim failed:\n{claim.stdout}{claim.stderr}")
        pushed = self.pushed_lines(claim)
        self.assertEqual(len(pushed), 1, claim.stdout)
        self.assertTrue(pushed[0].startswith("pushed to origin/solo"), pushed[0])
        self.assertIn("solo has no remote upstream", pushed[0],
                      "the success line must say why the claim went to origin/solo")
        self.assertEqual(_field(self.remote_card(remote, "solo"), "status"), "active")
        self.assertEqual(_field(self.remote_card(remote, "main"), "status"), "open")


if __name__ == "__main__":
    unittest.main()
