#!/usr/bin/env python3
"""Reproduce: the sync-plugin-assets pre-commit hook stages into git's
temporary index on a pathspec commit.

`scripts/sync_plugin_assets.py` (the `sync-plugin-assets` hook in
`.pre-commit-config.yaml`) regenerates every mirror from the working tree and
runs `git add` on what it changed. `git commit -- <paths>`, the form AGENTS.md
§ Parallel-Agent Commit Safety prescribes and the one goc's own auto-commit
uses, runs hooks against a temporary index built from HEAD plus <paths>. The
hook's `git add` lands there, so:

  A. A pathspec commit of a template edit does carry the regenerated mirrors,
     but the real index keeps their old blobs. `git diff --cached --name-only`
     then lists mirror files nobody staged, which AGENTS.md says to read as
     another agent's commit window.
  B. A source file under goc/ that is untracked when someone else commits is
     mirrored into that commit without its source. A `goc status <t> active`
     claim commit is enough, and the committed tree fails
     `sync_plugin_assets.py --check` (a CI step) and `goc validate`.

The script works in a throwaway shallow clone of this repo's HEAD, with the
working tree's `scripts/sync_plugin_assets.py` copied in so it tests the
current hook entry. It installs a plain git pre-commit hook that runs the
hook's entry (`uv run python scripts/sync_plugin_assets.py` in
`.pre-commit-config.yaml`, here the same script under this interpreter).
The pre-commit framework's stash of unstaged changes does not change either
scenario: in A the template change is part of the commit, and in B the
source is untracked, which the framework never stashes.

Exit 1 while either scenario reproduces, 0 once both are clean.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def _repo_root() -> Path:
    p = Path(__file__).resolve().parent
    while p != p.parent:
        if (p / ".game-of-cards").is_dir():
            return p
        p = p.parent
    raise RuntimeError(".game-of-cards/ not found")


REPO = _repo_root()
PY = sys.executable
CARD = "sync-hook-probe-card"
TEMPLATE = "goc/templates/skills/deck/SKILL.md"
UNTRACKED = "goc/templates/skills/deck/scratch-note.md"

ENV = {
    **{k: v for k, v in os.environ.items() if not k.startswith("GIT_") and k != "GOC_WORKER"},
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
}


def run(argv: list[str], cwd: Path, check: bool = True) -> subprocess.CompletedProcess:
    proc = subprocess.run(argv, cwd=cwd, env=ENV, capture_output=True, text=True)
    if check and proc.returncode != 0:
        sys.exit(f"setup step failed: {' '.join(argv)}\n{proc.stdout}{proc.stderr}")
    return proc


def git(clone: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    return run(["git", *args], clone, check=check)


def lines(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.strip()]


def head_check(clone: Path, scratch: Path, name: str) -> tuple[int, str]:
    """Run the CI drift check on HEAD's committed tree, not the working tree."""
    tree = scratch / name
    git(clone, "worktree", "add", "-q", "--detach", str(tree), "HEAD")
    proc = run([PY, "scripts/sync_plugin_assets.py", "--check"], tree, check=False)
    return proc.returncode, (proc.stdout + proc.stderr).strip()


def main() -> int:
    scratch = Path(tempfile.mkdtemp(prefix="sync-hook-index-"))
    clone = scratch / "clone"
    try:
        run(["git", "clone", "-q", "--depth", "1", f"file://{REPO}", str(clone)], scratch)
        # No remote: nothing the clone runs can push back into this repo.
        git(clone, "remote", "remove", "origin")
        git(clone, "config", "user.name", "repro")
        git(clone, "config", "user.email", "repro@example.invalid")
        git(clone, "config", "commit.gpgsign", "false")
        # Test the working tree's hook entry, not only the committed one.
        shutil.copy2(REPO / "scripts/sync_plugin_assets.py", clone / "scripts/sync_plugin_assets.py")
        git(clone, "add", "scripts/sync_plugin_assets.py")
        git(clone, "commit", "-q", "--no-verify", "--allow-empty", "-m", "fixture: current hook entry")

        hook = clone / ".git/hooks/pre-commit"
        hook.write_text(f'#!/bin/sh\nexec "{PY}" scripts/sync_plugin_assets.py\n')
        hook.chmod(0o755)
        failures = 0

        # Control: the same edit committed from the index, without a pathspec.
        # The hook's `git add` then writes the real index, and nothing is left over.
        print("Control. template edit committed with plain `git commit`")
        with open(clone / TEMPLATE, "a", encoding="utf-8") as fh:
            fh.write("\n<!-- sync hook control -->\n")
        git(clone, "add", "--", TEMPLATE)
        control = git(clone, "commit", "-q", "-m", "template edit, no pathspec", check=False)
        carried = len(lines(git(clone, "show", "--name-only", "--format=", "HEAD").stdout))
        leftover = lines(git(clone, "diff", "--cached", "--name-only").stdout)
        print(f"   commit exit {control.returncode}; HEAD carries {carried} path(s); staged afterwards: {leftover or 'none'}")

        # Scenario A: the same edit, committed with a pathspec.
        print("A. template edit committed with `git commit -- <template>`")
        with open(clone / TEMPLATE, "a", encoding="utf-8") as fh:
            fh.write("\n<!-- sync hook probe -->\n")
        git(clone, "add", "--", TEMPLATE)
        commit = git(clone, "commit", "-q", "-m", "template edit", "--", TEMPLATE, check=False)
        committed = lines(git(clone, "show", "--name-only", "--format=", "HEAD").stdout)
        phantom = [p for p in lines(git(clone, "diff", "--cached", "--name-only").stdout) if p != TEMPLATE]
        print(f"   commit exit {commit.returncode}; HEAD carries {len(committed)} path(s): {', '.join(committed)}")
        print(f"   staged afterwards, never staged by the author: {phantom or 'none'}")
        for path in phantom:
            head_blob = git(clone, "rev-parse", f"HEAD:{path}", check=False).stdout.strip()
            index_blob = git(clone, "rev-parse", f":{path}", check=False).stdout.strip()
            parent_blob = git(clone, "rev-parse", f"HEAD~1:{path}", check=False).stdout.strip()
            state = "the pre-commit blob" if index_blob == parent_blob else "another blob"
            print(f"     {path}: index {index_blob[:8]} = {state}, HEAD {head_blob[:8]}")
        code, out = head_check(clone, scratch, "head-a")
        print(f"   sync_plugin_assets.py --check on HEAD: exit {code}")
        if phantom or code != 0:
            failures += 1
            print("   [FAIL] the real index keeps the old mirror blobs (`git status`: MM)")
        else:
            print("   [ok]")
        # Leave the index as the author would after a clean commit.
        git(clone, "reset", "-q")
        git(clone, "checkout", "-q", "--", ".")

        # Scenario B: an untracked source file, then a goc claim commit.
        print("B. untracked template file present while `goc status <card> active` auto-commits")
        goc = [PY, str(clone / "goc/_launch.py")]
        run([*goc, "new", CARD, "--gate", "none", "--summary", "Probe card for the sync hook reproducer"], clone)
        git(clone, "add", "--", f".game-of-cards/deck/{CARD}")
        git(clone, "commit", "-q", "--no-verify", "-m", f"fixture: file {CARD}")
        (clone / UNTRACKED).write_text("notes another agent has not committed yet\n", encoding="utf-8")
        claim = run([*goc, "status", CARD, "active"], clone, check=False)
        committed = lines(git(clone, "show", "--name-only", "--format=", "HEAD").stdout)
        foreign = [p for p in committed if not p.startswith(f".game-of-cards/deck/{CARD}/")]
        staged = lines(git(clone, "diff", "--cached", "--name-only").stdout)
        print(f"   claim exit {claim.returncode}; HEAD subject: {git(clone, 'log', '-1', '--format=%s').stdout.strip()}")
        print(f"   paths in the claim commit outside the card: {foreign or 'none'}")
        print(f"   source {UNTRACKED} in the commit: {UNTRACKED in committed}")
        print(f"   staged afterwards: {staged or 'none'}")
        code, out = head_check(clone, scratch, "head-b")
        print(f"   sync_plugin_assets.py --check on HEAD: exit {code}")
        for line in out.splitlines()[:6]:
            print(f"     {line}")
        if foreign or staged or code != 0:
            failures += 1
            print("   [FAIL] the claim commit carries mirrors of a source it does not contain")
        else:
            print("   [ok]")

        print(f"\n{failures} of 2 scenarios reproduce")
        return 1 if failures else 0
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
