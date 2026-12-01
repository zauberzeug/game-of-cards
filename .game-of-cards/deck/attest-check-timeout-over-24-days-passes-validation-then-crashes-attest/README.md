---
title: attest-check-timeout-over-24-days-passes-validation-then-crashes-attest
summary: "goc attest accepts any timeout_seconds up to threading.TIMEOUT_MAX (about 9.2e9 s), but subprocess.run with captured output on Linux/macOS overflows above 2147483 s, so values in between pass the guard and crash attest with an OverflowError traceback, writing nothing. A closed card's DoD promised overflowing values fail as a clear check result. UNVERIFIED: the overflow is confirmed in isolation; no reproduce.py yet."
status: active
stage: null
contribution: low
created: "2026-11-30T01:05:56Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug, api-contract, unverified]
definition_of_done: |
  - [ ] TDD: reproduce.py configures an automated `layer_2_project_dod` check with `timeout_seconds: 2147484` and shows `goc attest` dying with an `OverflowError` traceback and an unchanged log.md. It exits 1 before the fix (drop `unverified` then), or the recipe disproves it and the card flips to `disproved`.
  - [ ] TDD: every `timeout_seconds` the guard accepts reaches `subprocess.run` without raising, and a value the platform cannot represent fails as a clear check result, as the closed card's DoD promised
  - [ ] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass
worker: {who: "claude[bot]", where: main}
---

# attest accepts check timeouts over 24 days, then crashes on them

## Location

`goc/engine.py:6642` (the bound), `goc/engine.py:6645-6654` (the guard,
`_automated_check_timeout_seconds`), and `_run_automated_check`
(`goc/engine.py:6658`).

## Hypothesis (verbatim quote)

```python
MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS = int(threading.TIMEOUT_MAX)
```

```python
        or value > MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS
```

`threading.TIMEOUT_MAX` bounds lock waits (9223372036 s on CPython 3.12 on
Linux). It does not bound `subprocess.run`. With `capture_output=True` on
POSIX, `communicate()` waits through `selectors`, whose `poll()` takes
milliseconds as a C int. Any timeout above 2147483 s therefore raises
`OverflowError: timeout is too large`. The `except` clauses in
`_run_automated_check` catch only `TimeoutExpired`, `FileNotFoundError` and
`OSError`.

Confirmed in isolation on `3edc7e7e` (Python 3.12.16):
`subprocess.run(["true"], capture_output=True, text=True, timeout=2147483)`
returns, and `timeout=2147484` raises `OverflowError: timeout is too large`.

## Why it matters

The closed card
[attest-timeout-cannot-fit-project-check-runtime](../attest-timeout-cannot-fit-project-check-runtime/)
ticked "TDD: … subprocess-overflowing timeout values fail as a clear check
result without invoking the subprocess or raising a traceback".
`tests/test_attest_automated_timeout.py` tests only `10**300`, far above both
bounds, so the window between them is untested. A value in that window
crashes `goc attest` with a traceback and writes nothing to log.md, and
`timeout_seconds: 99999999` is a natural way to write "effectively no
timeout". Contribution is low because the window starts at about 24.8 days.
Sibling shape: the closed
[closed-since-huge-window-crashes-with-overflowerror-traceback](../closed-since-huge-window-crashes-with-overflowerror-traceback/).

The bound differs per platform; Windows waits on a different path. The fix
should catch `OverflowError`, or derive the bound from what `subprocess.run`
accepts, rather than hard-code one platform's limit.

## Why deferred (unverified)

An audit-deck hunter agent (general-purpose) surfaced this. It ran
`goc attest alpha-card` with `timeout_seconds: 99999999` in a scratch deck
and got the traceback: `selectors.py … self._selector.poll(timeout)` →
`OverflowError: timeout is too large`, exit 1, log.md untouched. The filing
pass confirmed the overflow in isolation. It had no budget for an
end-to-end reproduce.py this round.

## Falsification recipe

1. Scratch deck whose config has one automated `layer_2_project_dod` check:
   `cmd: [true]`, `timeout_seconds: 2147484`.
2. File, author and claim a card, then run `goc attest <card>
   --non-interactive`. The hypothesis holds if attest exits with an
   `OverflowError` traceback.
3. Bound check: `timeout_seconds: 2147483` must run normally.

If step 2 reports a clean check result (a pass, or "invalid
timeout_seconds"), flip the card to `disproved`.
