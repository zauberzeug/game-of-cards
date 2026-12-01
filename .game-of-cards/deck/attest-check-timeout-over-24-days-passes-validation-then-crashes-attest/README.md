---
title: attest-check-timeout-over-24-days-passes-validation-then-crashes-attest
summary: "goc attest's guard admitted any timeout_seconds up to threading.TIMEOUT_MAX (about 9.2e9 s), but POSIX subprocess.run with captured output overflows above 2147483 s, so values in between crashed attest with an OverflowError traceback and wrote nothing to log.md. Fixed: the bound is now 2147483 s (about 24 days), the smallest any host's subprocess wait takes, so larger values fail as a clean check result before spawning, and an OverflowError backstop turns a tighter host limit into a failed check."
status: done
stage: null
contribution: low
created: "2026-11-30T01:05:56Z"
closed_at: "2026-12-01T05:02:30Z"
human_gate: none
advances: []
advanced_by: []
tags: [bug, api-contract]
definition_of_done: |
  - [x] TDD: reproduce.py configures an automated `layer_2_project_dod` check with `timeout_seconds: 2147484` and shows `goc attest` dying with an `OverflowError` traceback and an unchanged log.md. It exits 1 before the fix (drop `unverified` then), or the recipe disproves it and the card flips to `disproved`.
  - [x] TDD: every `timeout_seconds` the guard accepts reaches `subprocess.run` without raising, and a value the platform cannot represent fails as a clear check result, as the closed card's DoD promised
  - [x] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass
worker: {who: "claude[bot]", where: main}
---

# attest accepts check timeouts over 24 days, then crashes on them

## Location

`goc/engine.py`: the bound `MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS`, the guard
`_automated_check_timeout_seconds`, and `_run_automated_check`.
`goc/templates/game_of_cards/config.yaml` documents the field.
`tests/test_attest_automated_timeout.py` holds the regression tests.

## Defect (as filed)

```python
MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS = int(threading.TIMEOUT_MAX)
```

```python
        or value > MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS
```

`threading.TIMEOUT_MAX` bounds lock waits (9223372036 s on CPython on
Linux). It does not bound `subprocess.run`. With `capture_output=True` on
POSIX, `communicate()` waits through `selectors.PollSelector`, whose `poll()`
takes milliseconds as a C int. Any timeout above 2147483 s therefore raises
`OverflowError: timeout is too large`, after the check command has been
spawned. The `except` clauses in `_run_automated_check` caught only
`TimeoutExpired`, `FileNotFoundError` and `OSError`.

## Why it matters

The closed card
[attest-timeout-cannot-fit-project-check-runtime](../attest-timeout-cannot-fit-project-check-runtime/)
ticked "TDD: … subprocess-overflowing timeout values fail as a clear check
result without invoking the subprocess or raising a traceback".
`tests/test_attest_automated_timeout.py` tested only `10**300`, far above both
bounds, so the window between them was untested. A value in that window
crashed `goc attest` with a traceback and wrote nothing to log.md, and
`timeout_seconds: 99999999` is a natural way to write "effectively no
timeout". Contribution is low because the window starts at about 24.8 days.
Sibling shape: the closed
[closed-since-huge-window-crashes-with-overflowerror-traceback](../closed-since-huge-window-crashes-with-overflowerror-traceback/).

## Verification

`reproduce.py` builds a scratch deck per case with one automated
`layer_2_project_dod` check (`cmd: [<python>, -c, pass]`), files a card and
runs `goc attest <card> --non-interactive` from the source tree. Exit 0 means
the defect no longer fires, 1 that it fires, 2 that the harness is broken.

Before the fix (on `236ddff6`, Python 3.12.16) it exited 1. The control,
`timeout_seconds: 2147483`, passed as `[x] repository-check — OK`. Both
`2147484` and `99999999` died with `OverflowError: timeout is too large`,
exit 1, no result row, and log.md unchanged.

In isolation the same bound holds on CPython 3.10.22, 3.11.18, 3.12.16,
3.13.18 and 3.14.4 on Linux: `subprocess.run(..., capture_output=True,
timeout=2147483)` returns and `timeout=2147484` raises.

After the fix it exits 0. The control still passes, and both cases record
`[ ] repository-check — invalid timeout_seconds: expected a positive integer
no larger than 2147483 (about 24 days)` with the closure-verification block
written and no traceback.

## Resolution

- **One portable bound.** `MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS` is
  `min(int(threading.TIMEOUT_MAX), (2**31 - 1) // 1000)`, which is 2147483 s
  on every host. POSIX waits in `poll()` (int milliseconds). Windows joins
  reader threads, bounded by `threading.TIMEOUT_MAX` (about 49.7 days there),
  then waits in `WaitForSingleObject` with a DWORD millisecond count. Taking
  the smaller limit everywhere, rather than deriving a per-host one, keeps a
  shared `config.yaml` valid on every host that attests it. Values above the
  bound fail in the guard, before anything is spawned, and the summary names
  the bound.
- **Backstop.** `_run_automated_check` also catches `OverflowError` from
  `subprocess.run`. A host whose wait takes less than the bound then records a
  failed check (`timeout_seconds N is too large for this host's subprocess
  wait (…)`) instead of crashing. `run` has already killed the command by
  then.
- **Docs.** The shipped config template states the bound.
- **Tests.** The invalid-value set now covers the window (`MAX + 1`,
  `2147484`, `99999999`). An unmocked test runs the largest accepted timeout
  through the real `subprocess.run` of the host. Because the overflow is
  monotonic, that covers every smaller value. Further tests pin the portable
  value, check that the template states it, and cover the backstop.
