"""An unparseable .game-of-cards/config.yaml is silently replaced by defaults.

A scratch git deck gets the shipped config template with
`workflow.auto_commit: false` and a leading `---` line, valid YAML the
vendored parser rejects. Three probes run against the checked-out engine:

1. `load_deck_config()` returns `{}`, so every setting in the file is gone.
2. `goc status alpha-card active` commits, though the file turns auto-commit
   off, and says nothing about config.yaml.
3. `goc attest alpha-card --non-interactive` reports that no closure checks
   are configured, though the template configures three.

The control runs the same steps on the same config without the `---` line.
There `goc status` prints the "auto_commit is disabled" note and makes no
commit. If the control fails, the recipe itself is broken: exit 2.

Exit 1 while the defect fires, meaning any probe falls back to the defaults
without a word. Exit 0 once every probe reports the file, the line and the
reason instead, and refuses before it writes anything.
"""

from __future__ import annotations

import json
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
TEMPLATE = ROOT / "goc" / "templates" / "game_of_cards" / "config.yaml"
TITLE = "alpha-card"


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
        raise RuntimeError(f"git {' '.join(argv)} failed: {r.stderr.strip()}")
    return r.stdout


def commit_count(cwd: Path) -> int:
    return int(git(cwd, "rev-list", "--count", "HEAD").strip())


def config_text(*, leading_marker: bool) -> str:
    text = TEMPLATE.read_text(encoding="utf-8")
    assert "  auto_commit: true\n" in text, "template drift: auto_commit line moved"
    text = text.replace("  auto_commit: true\n", "  auto_commit: false\n", 1)
    return ("---\n" + text) if leading_marker else text


def seed(root: Path) -> Path:
    """A git repo holding a deck with one authored card, committed under a
    config that parses. The config under test is written afterwards."""
    root.mkdir()
    git(root, "init", "-q", "-b", "main")
    config = root / ".game-of-cards" / "config.yaml"
    (root / ".game-of-cards" / "deck").mkdir(parents=True)
    config.write_text(config_text(leading_marker=False), encoding="utf-8")
    r = goc(root, "new", TITLE, "--gate", "none", "--summary", "Repro card.")
    if r.returncode != 0:
        raise RuntimeError(f"goc new failed: {r.stderr.strip()}")
    readme = root / ".game-of-cards" / "deck" / TITLE / "README.md"
    text = readme.read_text(encoding="utf-8")
    text = text.replace(engine.SCAFFOLD_DOD_PLACEHOLDER, "- [ ] MECHANICAL: the repro step runs")
    text = text.replace(engine.SCAFFOLD_BODY_PLACEHOLDER, "Why the repro card exists.")
    readme.write_text(text, encoding="utf-8")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "seed")
    return config


def load_config_in(root: Path) -> dict:
    """`load_deck_config()` as goc runs it from `root`: the engine resolves
    its roots at import, so it is imported in a fresh process there."""
    code = (
        "import json, sys; sys.path.insert(0, sys.argv[1]); from goc import engine\n"
        "try:\n"
        "    print(json.dumps({'config': engine.load_deck_config()}))\n"
        "except Exception as exc:\n"
        "    print(json.dumps({'error': f'{type(exc).__name__}: {exc}'}))\n"
    )
    r = _run(root, [sys.executable, "-I", "-c", code, str(ROOT)])
    if r.returncode != 0:
        raise RuntimeError(f"load probe crashed: {r.stderr.strip()}")
    return json.loads(r.stdout)


def card_status(root: Path) -> str:
    readme = root / ".game-of-cards" / "deck" / TITLE / "README.md"
    fm, _ = engine.parse_frontmatter(readme.read_text(encoding="utf-8"))
    return fm.get("status")


def names_the_parse_error(text: str) -> bool:
    return "config.yaml" in text and "line 1" in text


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)

        # Control: the same config without `---` keeps auto-commit off.
        control = tmp_path / "control"
        seed(control)
        before = commit_count(control)
        r = goc(control, "status", TITLE, "active")
        control_ok = (
            r.returncode == 0
            and commit_count(control) == before
            and "auto_commit is disabled" in r.stderr
        )
        print(f"control (no '---'): exit {r.returncode}, commits {before} -> "
              f"{commit_count(control)}, auto_commit note: "
              f"{'auto_commit is disabled' in r.stderr}")
        if not control_ok:
            print("RECIPE BROKEN: the control did not keep auto-commit off.")
            return 2

        broken = tmp_path / "broken"
        config = seed(broken)
        config.write_text(config_text(leading_marker=True), encoding="utf-8")
        fired: list[str] = []

        # 1. The loader.
        loaded = load_config_in(broken)
        print(f"load_deck_config(): {loaded}")
        if "config" in loaded:
            fired.append(f"load_deck_config() returned {loaded['config']!r} without a word")
        elif not names_the_parse_error(loaded["error"]):
            fired.append(f"load_deck_config() raised without file and line: {loaded['error']}")

        # 2. The claim, which auto-commits unless the config says otherwise.
        before = commit_count(broken)
        r = goc(broken, "status", TITLE, "active")
        after = commit_count(broken)
        status = card_status(broken)
        print(f"goc status {TITLE} active: exit {r.returncode}, commits {before} -> {after}, "
              f"card status {status!r}")
        print(f"  stderr: {r.stderr.strip()[:300]!r}")
        if after != before:
            fired.append("goc status active committed although the file sets auto_commit: false")
        if r.returncode == 0 or status != "open":
            fired.append("goc status active ran on the defaults instead of refusing")
        if not names_the_parse_error(r.stderr):
            fired.append("goc status active did not name config.yaml and the line")

        # 3. Attest, whose checks live in the config.
        r = goc(broken, "attest", TITLE, "--non-interactive")
        print(f"goc attest {TITLE} --non-interactive: exit {r.returncode}")
        print(f"  stderr: {r.stderr.strip()[:300]!r}")
        if "no closure checks configured" in r.stderr:
            fired.append("goc attest reported empty check lists for a file that configures three")
        if r.returncode == 0 or not names_the_parse_error(r.stderr):
            fired.append("goc attest did not refuse with config.yaml and the line")

    if fired:
        print("\nDEFECT FIRES:")
        for item in fired:
            print(f"  - {item}")
        return 1
    print("\nFIXED: every probe reports config.yaml, the line and the reason, and refuses.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
