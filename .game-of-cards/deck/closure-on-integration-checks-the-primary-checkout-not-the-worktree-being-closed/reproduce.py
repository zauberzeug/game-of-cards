"""Under worktree_deck: shared, closure_on_integration tests the wrong HEAD.

Each scenario builds its own scratch layout: a bare `origin.git`, a primary
checkout on `main` holding the deck (`workflow.worktree_deck: shared`,
`workflow.closure_on_integration: true`) and one authored gate-`none` card
whose DoD is ticked, pushed. The card is claimed with `goc status ... active`,
which auto-commits the claim in the primary, as it does in real use.

- control: no worktree. The primary carries an unpushed commit and
  `goc done` runs there. The check must refuse (exit 2); otherwise the
  recipe is broken (the check never ran): exit 2.
- unmerged: a linked worktree on `feature` claims the card, the primary
  pushes the claim, and the worktree commits work it never pushes.
  `goc done` from the worktree must refuse: the work being closed is not
  reachable from origin/main.
- integrated: the worktree claims the card (the claim commit stays unpushed
  in the primary) and pushes its own work to origin/main. `goc done` from
  the worktree must close: the work being closed is on origin/main.

Before each `goc done`, git itself is asked whether the worktree's HEAD and
the primary's HEAD are reachable from origin/main, so the scenario is the one
it claims to be; a mismatch, or a check that warned and skipped, is a broken
recipe: exit 2.

Exit 1 while the defect fires (either worktree scenario gets the primary's
answer). Exit 0 once both get the worktree's answer.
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
        if (p / "pyproject.toml").exists():
            return p
        p = p.parent
    raise RuntimeError("repo root (pyproject.toml) not found")


ROOT = _repo_root()
sys.path.insert(0, str(ROOT))

from goc import engine  # noqa: E402

LAUNCHER = ROOT / "goc" / "_launch.py"
TITLE = "ship-feature"
CONFIG = "workflow:\n  worktree_deck: shared\n  closure_on_integration: true\n"
CONTROL_CONFIG = "workflow:\n  closure_on_integration: true\n"
REFUSAL = "closure_on_integration is enabled and HEAD is not reachable"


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


def integrated(cwd: Path) -> bool:
    """Whether HEAD in `cwd` is reachable from origin/main, asked of git directly."""
    git(cwd, "fetch", "--quiet", "origin", "main")
    r = _run(cwd, ["git", "merge-base", "--is-ancestor", "HEAD", "origin/main"])
    if r.returncode not in (0, 1):
        raise RecipeBroken(f"merge-base in {cwd.name} failed: {r.stderr.strip()}")
    return r.returncode == 0


def commit_all(cwd: Path, message: str) -> None:
    git(cwd, "add", "-A")
    if git(cwd, "status", "--porcelain").strip():
        git(cwd, "commit", "-q", "-m", message)


def card_status(primary: Path) -> str | None:
    readme = primary / ".game-of-cards" / "deck" / TITLE / "README.md"
    fm, _ = engine.parse_frontmatter(readme.read_text(encoding="utf-8"))
    return fm.get("status")


def build(base: Path, config: str) -> Path:
    """A bare origin and a pushed primary on `main` holding the deck and one
    authored, gate-`none` card with its DoD ticked. Returns the primary."""
    base.mkdir()
    git(base, "init", "-q", "--bare", "-b", "main", str(base / "origin.git"))
    primary = base / "primary"
    git(base, "init", "-q", "-b", "main", str(primary))
    git(primary, "remote", "add", "origin", str(base / "origin.git"))
    (primary / ".game-of-cards" / "deck").mkdir(parents=True)
    (primary / ".game-of-cards" / "config.yaml").write_text(config, encoding="utf-8")
    (primary / "app.txt").write_text("v1\n", encoding="utf-8")
    commit_all(primary, "seed")
    r = goc(primary, "new", TITLE, "--gate", "none", "--summary", "Ship the feature.")
    if r.returncode != 0:
        raise RecipeBroken(f"goc new failed: {r.stderr.strip()}")
    readme = primary / ".game-of-cards" / "deck" / TITLE / "README.md"
    text = readme.read_text(encoding="utf-8")
    text = text.replace(engine.SCAFFOLD_DOD_PLACEHOLDER, "- [x] MECHANICAL: the feature ships")
    text = text.replace(engine.SCAFFOLD_BODY_PLACEHOLDER, "Why the repro card exists.")
    readme.write_text(text, encoding="utf-8")
    commit_all(primary, "author the card")
    git(primary, "push", "-q", "-u", "origin", "main")
    return primary


def add_worktree(primary: Path) -> Path:
    wt = primary.parent / "wt"
    git(primary, "worktree", "add", "-q", "-b", "feature", str(wt))
    return wt


def claim(cwd: Path, primary: Path) -> None:
    """Claim from `cwd`. The claim must land in the primary's deck: from a
    worktree, that is the proof that shared mode is on."""
    r = goc(cwd, "status", TITLE, "active")
    if r.returncode != 0:
        raise RecipeBroken(f"goc status {TITLE} active failed: {r.stderr.strip()}")
    if card_status(primary) != "active":
        raise RecipeBroken(f"the claim from {cwd.name} did not reach the primary's deck")


def work(wt: Path) -> None:
    (wt / "app.txt").write_text("v2\n", encoding="utf-8")
    commit_all(wt, "feature work")


def done(cwd: Path, primary: Path, label: str,
         wt_integrated: bool | None, primary_integrated: bool) -> tuple[int, str]:
    """Run `goc done` from `cwd` and report it; returns (exit, status after)."""
    r = goc(cwd, "done", TITLE)
    status = card_status(primary)
    head = "n/a" if wt_integrated is None else wt_integrated
    print(f"{label}: worktree HEAD on origin/main: {head}; "
          f"primary HEAD on origin/main: {primary_integrated}")
    print(f"  goc done (from {cwd.name}): exit {r.returncode}, card status {status!r}")
    if r.stderr.strip():
        print(f"  stderr: {r.stderr.strip()[:300]!r}")
    if "skipping check" in r.stderr:
        raise RecipeBroken(f"{label}: the integration check warned and skipped")
    if r.returncode not in (0, 2):
        raise RecipeBroken(f"{label}: goc done exited {r.returncode}")
    if r.returncode == 2 and (REFUSAL not in r.stderr or status != "active"):
        raise RecipeBroken(f"{label}: goc done refused for another reason")
    if r.returncode == 0 and status != "done":
        raise RecipeBroken(f"{label}: goc done exited 0 but the primary's card is {status!r}")
    return r.returncode, status


def control(base: Path) -> None:
    primary = build(base, CONTROL_CONFIG)
    claim(primary, primary)  # auto-commits the claim: the primary is one commit ahead
    if integrated(primary):
        raise RecipeBroken("control: the unpushed claim is already on origin/main")
    rc, _ = done(primary, primary, "control (no worktree, unpushed claim)", None, False)
    if rc != 2:
        raise RecipeBroken("control: goc done closed an unpushed HEAD; the check never ran")


def unmerged(base: Path) -> str | None:
    primary = build(base, CONFIG)
    wt = add_worktree(primary)
    claim(wt, primary)  # the claim commit lands in the primary
    git(primary, "push", "-q", "origin", "main")
    work(wt)
    wt_on, primary_on = integrated(wt), integrated(primary)
    if wt_on or not primary_on:
        raise RecipeBroken(f"unmerged: expected worktree off / primary on origin/main, "
                           f"got {wt_on} / {primary_on}")
    rc, status = done(wt, primary, "unmerged worktree work", wt_on, primary_on)
    if rc == 0:
        return f"goc done closed unmerged worktree work (card status {status!r})"
    return None


def integrated_work(base: Path) -> str | None:
    primary = build(base, CONFIG)
    wt = add_worktree(primary)
    claim(wt, primary)  # the claim commit lands in the primary and stays unpushed
    work(wt)
    git(wt, "push", "-q", "origin", "HEAD:main")
    wt_on, primary_on = integrated(wt), integrated(primary)
    if not wt_on or primary_on:
        raise RecipeBroken(f"integrated: expected worktree on / primary off origin/main, "
                           f"got {wt_on} / {primary_on}")
    rc, status = done(wt, primary, "integrated worktree work", wt_on, primary_on)
    if rc == 2:
        return "goc done refused worktree work already on origin/main"
    return None


def main() -> int:
    fired: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        try:
            control(tmp_path / "control")
            for scenario, name in ((unmerged, "unmerged"), (integrated_work, "integrated")):
                finding = scenario(tmp_path / name)
                if finding:
                    fired.append(finding)
        except RecipeBroken as exc:
            print(f"\nRECIPE BROKEN: {exc}")
            return 2
    if fired:
        print("\nDEFECT FIRES: under worktree_deck: shared the check tests the primary's HEAD:")
        for item in fired:
            print(f"  - {item}")
        return 1
    print("\nOK: under worktree_deck: shared the check tests the worktree's HEAD.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
