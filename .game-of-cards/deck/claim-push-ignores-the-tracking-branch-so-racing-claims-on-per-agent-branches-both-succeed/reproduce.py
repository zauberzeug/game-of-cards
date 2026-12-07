"""claim_push pushes the claim to origin/<local branch>, not the remote tracking branch.

`workflow.claim_push` is documented to push "the claim commit to the remote
tracking branch" (the shipped config.yaml template, `claim_push_enabled`'s
docstring), so that a later conflicting claimer is refused. The engine instead
runs `git push origin <local branch name>` (`_git_claim_push_with_retry`), so
the push lands on the tracking branch only when the remote is literally named
`origin` AND the local branch carries the same name as its upstream.

Each scenario builds its own scratch layout: a bare shared repository whose
`main` holds a deck (`workflow.claim_push: true`, `auto_commit: true`) and one
authored, gate-`none`, open card. Git runs under an empty global/system config.

- control: two clones on `main` (tracking origin/main). The first claim must
  reach origin/main and the stale second claim must be refused (exit 2,
  "claim race"). Otherwise the recipe is broken: exit 2.
- per-agent: two clones, each on its own branch (`agent-a`, `agent-b`) created
  with `--track origin/main`. Both claim the card.
- non-origin: one clone made with `git clone -o upstream`, so `main` tracks
  `upstream/main`. It claims the card.

Before each claim, git itself is asked for the branch's upstream, so the
scenario is the one it claims to be; a mismatch is a broken recipe: exit 2.

Exit 1 while the defect fires: a claim reports `pushed` while its tracking
branch on the remote still holds `status: open` (per-agent), or a claim fails
although its tracking branch is reachable (non-origin). Exit 0 once every claim
either reaches its tracking branch or stops reporting success.
"""

from __future__ import annotations

import os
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


ROOT = _repo_root()
sys.path.insert(0, str(ROOT))

from goc import engine  # noqa: E402

LAUNCHER = ROOT / "goc" / "_launch.py"
TITLE = "shared-card"
CONFIG = "workflow:\n  auto_commit: true\n  claim_push: true\n"
CARD = f"""---
title: {TITLE}
summary: "One card two workers both want to claim."
status: open
stage: null
contribution: medium
created: "2026-12-01T00:00:00Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: []
definition_of_done: |
  - [ ] TDD: a real criterion
---

# {TITLE}

Authored body.
"""


class RecipeBroken(RuntimeError):
    pass


def _env(cwd: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if not k.startswith(("GOC_", "CLAUDE", "GIT_"))}
    env.update(
        PYTHONPATH=str(ROOT),
        GIT_CONFIG_GLOBAL=os.devnull,
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_NAME="Repro", GIT_AUTHOR_EMAIL="repro@example.com",
        GIT_COMMITTER_NAME="Repro", GIT_COMMITTER_EMAIL="repro@example.com",
        GIT_CEILING_DIRECTORIES=str(cwd.parent),
    )
    return env


def _run(cwd: Path, argv: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, cwd=cwd, env=_env(cwd), text=True,
                          capture_output=True, check=False, timeout=120)


def goc(cwd: Path, *argv: str) -> subprocess.CompletedProcess[str]:
    return _run(cwd, [sys.executable, str(LAUNCHER), *argv])


def git(cwd: Path, *argv: str) -> str:
    r = _run(cwd, ["git", *argv])
    if r.returncode != 0:
        raise RecipeBroken(f"git {' '.join(argv)} in {cwd.name} failed: {r.stderr.strip()}")
    return r.stdout


def build(base: Path) -> Path:
    """A bare shared repository whose `main` holds the deck and one open card."""
    base.mkdir()
    shared = base / "shared.git"
    git(base, "init", "-q", "--bare", "-b", "main", str(shared))
    seed = base / "seed"
    git(base, "init", "-q", "-b", "main", str(seed))
    card_dir = seed / ".game-of-cards" / "deck" / TITLE
    card_dir.mkdir(parents=True)
    (seed / ".game-of-cards" / "config.yaml").write_text(CONFIG, encoding="utf-8")
    (card_dir / "README.md").write_text(CARD, encoding="utf-8")
    (card_dir / "log.md").write_text("", encoding="utf-8")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "seed deck")
    git(seed, "push", "-q", str(shared), "main")
    return shared


def clone(base: Path, shared: Path, name: str, *, remote: str = "origin", branch: str | None = None) -> Path:
    """Clone `shared` as `name`; optionally switch to `branch` tracking <remote>/main."""
    git(base, "clone", "-q", "-o", remote, str(shared), name)
    work = base / name
    if branch is not None:
        git(work, "switch", "-q", "-c", branch, "--track", f"{remote}/main")
    return work


def upstream(work: Path) -> str:
    return git(work, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}").strip()


def remote_status(shared: Path, ref: str = "main") -> str | None:
    """`status:` of the card as the shared repository's `ref` records it."""
    r = subprocess.run(
        ["git", f"--git-dir={shared}", "show", f"{ref}:.game-of-cards/deck/{TITLE}/README.md"],
        env=_env(shared), text=True, capture_output=True, check=False, timeout=60,
    )
    if r.returncode != 0:
        raise RecipeBroken(f"git show {ref} in {shared.name} failed: {r.stderr.strip()}")
    fm, _ = engine.parse_frontmatter(r.stdout)
    return fm.get("status")


def remote_heads(shared: Path) -> list[str]:
    r = subprocess.run(
        ["git", f"--git-dir={shared}", "for-each-ref", "--format=%(refname:short)", "refs/heads/"],
        env=_env(shared), text=True, capture_output=True, check=False, timeout=60,
    )
    if r.returncode != 0:
        raise RecipeBroken(f"for-each-ref in {shared.name} failed: {r.stderr.strip()}")
    return r.stdout.split()


def claim(work: Path, who: str) -> subprocess.CompletedProcess[str]:
    return goc(work, "status", TITLE, "active", "--worker-who", who)


def reported_pushed(r: subprocess.CompletedProcess[str]) -> bool:
    return r.returncode == 0 and any(line.strip().startswith("pushed") for line in r.stdout.splitlines())


def first_error_line(r: subprocess.CompletedProcess[str]) -> str:
    for line in r.stderr.splitlines():
        if line.strip():
            return line.strip()
    return "(no stderr)"


def control(base: Path) -> None:
    shared = build(base)
    first = clone(base, shared, "first")
    stale = clone(base, shared, "stale")
    for work in (first, stale):
        if upstream(work) != "origin/main":
            raise RecipeBroken(f"control: {work.name} does not track origin/main")
    r1 = claim(first, "worker-1")
    after_first = remote_status(shared)
    r2 = claim(stale, "worker-2")
    refused = r2.returncode == 2 and "claim race" in r2.stderr
    print(
        f"control   (both clones on main -> origin/main): first claim exit {r1.returncode}, "
        f"origin/main now says {after_first!r}; stale second claim exit {r2.returncode} "
        f"(claim race: {refused})"
    )
    if not (reported_pushed(r1) and after_first == "active" and refused):
        raise RecipeBroken("control: the claim protocol does not work even on a shared branch name")


def per_agent(base: Path) -> bool:
    shared = build(base)
    a = clone(base, shared, "a", branch="agent-a")
    b = clone(base, shared, "b", branch="agent-b")
    for work in (a, b):
        if upstream(work) != "origin/main":
            raise RecipeBroken(f"per-agent: {work.name} does not track origin/main")
    ra = claim(a, "agent-a")
    after_a = remote_status(shared)
    rb = claim(b, "agent-b")
    after_b = remote_status(shared)
    extra = [h for h in remote_heads(shared) if h != "main"]
    print(
        f"per-agent (agent-a, agent-b -> origin/main): claim A exit {ra.returncode} "
        f"pushed={reported_pushed(ra)}, origin/main then says {after_a!r}; claim B exit "
        f"{rb.returncode} pushed={reported_pushed(rb)}, origin/main then says {after_b!r}; "
        f"branches the claims created on the remote: {', '.join(extra) or '(none)'}"
    )
    fired = (reported_pushed(ra) and after_a != "active") or (reported_pushed(rb) and after_b != "active")
    if fired:
        print("[FAIL] per-agent: a claim reports 'pushed' while its tracking branch origin/main "
              "still holds status: open — the second claimer is never refused")
    return fired


def non_origin(base: Path) -> bool:
    shared = build(base)
    work = clone(base, shared, "u", remote="upstream")
    if upstream(work) != "upstream/main":
        raise RecipeBroken("non-origin: main does not track upstream/main")
    r = claim(work, "worker-u")
    after = remote_status(shared)
    print(
        f"non-origin (main -> upstream/main): claim exit {r.returncode}, upstream/main now "
        f"says {after!r}; first stderr line: {first_error_line(r)}"
    )
    fired = r.returncode != 0 and after != "active"
    if fired:
        print("[FAIL] non-origin: the claim fails although its tracking branch upstream/main is reachable")
    return fired


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="claim-push-target-") as tmp:
        tmp_path = Path(tmp)
        try:
            control(tmp_path / "control")
            fired = [per_agent(tmp_path / "per-agent"), non_origin(tmp_path / "non-origin")]
        except RecipeBroken as exc:
            print(f"RECIPE BROKEN: {exc}")
            return 2
    if any(fired):
        print("DEFECT CONFIRMED: claim_push targets origin/<local branch>, not the remote tracking branch")
        return 1
    print("OK: every claim reaches its remote tracking branch or stops reporting success")
    return 0


if __name__ == "__main__":
    sys.exit(main())
