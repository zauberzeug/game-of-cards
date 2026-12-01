"""Reproduce: `goc attest` accepts an automated check's `timeout_seconds` that
`subprocess.run` cannot take, then dies on it with an `OverflowError` traceback.

The guard admits any positive integer up to `threading.TIMEOUT_MAX` (about
9.2e9 s on POSIX). With captured output, POSIX `subprocess.run` waits in
`selectors.PollSelector`, which hands the timeout to `poll()` as milliseconds
in a C int, so anything above 2147483 s raises `OverflowError: timeout is too
large` after the check command has already been spawned.

Each case builds a throwaway deck holding one card and one `kind: automated`
layer-2 check whose command exits 0 at once, runs `goc attest <card>
--non-interactive` from the source tree, and reports the exit code, whether
stderr carries a traceback, whether log.md gained the closure-verification
block, and the check's result row.

The control is the largest timeout `poll()` can represent, 2147483 s: it must
pass before and after the fix. The cases sit one second past it and at
99999999 s, a natural way to write "effectively no timeout". The contract is
the one the closed card attest-timeout-cannot-fit-project-check-runtime
promised: a clean result row, the closure-verification block in log.md, and
no traceback.

Exit codes: 0 — no case crashes attest (the defect no longer fires);
1 — a case crashes attest with a traceback and leaves log.md unchanged (the
defect fires); 2 — the harness is broken (setup failed or the control did not
pass). On a host whose `subprocess` path can represent these values (one
without `select.poll`, such as Windows), the cases cannot crash and the
script exits 0.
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
        if (p / ".game-of-cards").is_dir() and (p / "goc" / "_launch.py").is_file():
            return p
        p = p.parent
    raise RuntimeError("goc source tree not found above this reproducer")


ROOT = _repo_root()
CARD = "probe-card"
CHECK = "repository-check"
CONFIG = """\
layer_2_project_dod:
  - name: {name}
    kind: automated
    cmd: [{python}, "-c", "pass"]
    timeout_seconds: {timeout}
layer_3_goc_dod: []
workflow:
  auto_commit: false
"""

POLL_MAX_SECONDS = (2**31 - 1) // 1000  # 2147483: poll() takes int milliseconds


class HarnessError(RuntimeError):
    pass


def _goc(cwd: Path, *args: str) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    for var in ("GOC_WORKTREE_DECK", "GOC_WORKER", "PYTHONPATH"):
        env.pop(var, None)
    return subprocess.run(
        [sys.executable, str(ROOT / "goc" / "_launch.py"), *args],
        cwd=cwd, env=env, capture_output=True, text=True, check=False,
    )


def _yaml_quoted(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'


def run_case(label: str, timeout: int) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        (repo / ".game-of-cards" / "deck").mkdir(parents=True)
        (repo / ".game-of-cards" / "config.yaml").write_text(
            CONFIG.format(name=CHECK, python=_yaml_quoted(sys.executable), timeout=timeout)
        )
        new = _goc(repo, "new", CARD, "--summary", "Probe card.", "--no-commit")
        if new.returncode != 0:
            raise HarnessError(f"goc new failed: {new.stderr.strip()}")
        log_path = repo / ".game-of-cards" / "deck" / CARD / "log.md"
        before = log_path.read_text() if log_path.exists() else ""
        r = _goc(repo, "attest", CARD, "--non-interactive")
        after = log_path.read_text() if log_path.exists() else ""
    traceback = "Traceback" in r.stderr
    row = next(
        (ln.strip() for ln in r.stdout.splitlines() if ln.strip().startswith(("[ ]", "[x]")) and CHECK in ln),
        None,
    )
    outcome = {
        "label": label,
        "exit": r.returncode,
        "traceback": traceback,
        "last_stderr": r.stderr.strip().splitlines()[-1] if r.stderr.strip() else "",
        "log_unchanged": after == before,
        "block_written": "Closure verification" in after and "Closure verification" not in before,
        "row": row,
    }
    print(label)
    print(
        f"  exit={outcome['exit']}  traceback={'YES' if traceback else 'no'}  "
        f"log.md unchanged={'YES' if outcome['log_unchanged'] else 'no'}  "
        f"closure block written={'yes' if outcome['block_written'] else 'NO'}"
    )
    print(f"  row: {row or '(none)'}")
    if traceback:
        print(f"  stderr tail: {outcome['last_stderr']}")
    return outcome


def main() -> int:
    try:
        control = run_case(f"control — timeout_seconds: {POLL_MAX_SECONDS} (the largest poll() can take)",
                           POLL_MAX_SECONDS)
        cases = [
            run_case(f"case 1 — timeout_seconds: {POLL_MAX_SECONDS + 1} (one second past it)",
                     POLL_MAX_SECONDS + 1),
            run_case("case 2 — timeout_seconds: 99999999 (\"effectively no timeout\")", 99999999),
        ]
    except HarnessError as exc:
        print(f"HARNESS BROKEN: {exc}")
        return 2
    print()
    if control["traceback"] or control["exit"] != 0 or not (control["row"] or "").startswith("[x]"):
        print("HARNESS BROKEN: the control did not pass, so the cases prove nothing.")
        return 2
    crashed = [c for c in cases if c["traceback"] or not c["block_written"]]
    if crashed:
        print(
            f"DEFECT CONFIRMED: {len(crashed)} of {len(cases)} timeouts the guard accepts crash "
            "`goc attest` instead of producing a check result: "
            + "; ".join(f"{c['label'].split(' — ')[0]}: {c['last_stderr'] or 'no closure block'}" for c in crashed)
        )
        return 1
    print("OK: every timeout either runs or fails as a clean check result; no traceback, log.md written.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
