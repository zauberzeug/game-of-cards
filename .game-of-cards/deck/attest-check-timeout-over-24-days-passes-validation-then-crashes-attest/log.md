## 2026-11-30T01:07:38Z — Parked by audit-deck (unverified)

A hunter agent in the same audit round surfaced this. It was parked under the
park-or-disprove rule beside the round's filed card,
[published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/).
The filing pass confirmed the bound mismatch in isolation: `subprocess.run`
with `capture_output` returns at 2147483 s and raises `OverflowError` at
2147484 s, while the guard admits up to `threading.TIMEOUT_MAX`. A forward
pointer was added to `attest-timeout-cannot-fit-project-check-runtime`.

## 2026-12-01T05:02:16Z — Closure

- **What changed**: `goc/engine.py` `MAX_AUTOMATED_CHECK_TIMEOUT_SECONDS` is now `min(int(threading.TIMEOUT_MAX), (2**31 - 1) // 1000)`, which is 2147483 s on every host. That is the smallest bound any host's captured-output `subprocess.run` wait takes: POSIX `poll()` takes int milliseconds, and Windows joins reader threads under `threading.TIMEOUT_MAX`. The guard now rejects the 24-day-to-9.2e9-s window before spawning, and the summary names the bound. `_run_automated_check` also catches `OverflowError` as a backstop, so a host with a tighter limit records a failed check instead of a traceback. The shipped `config.yaml` template states the bound. Mirrors synced to claude-plugin, codex-plugin and openclaw-plugin.
- **Verification**: `reproduce.py` exited 1 before the fix: `2147484` and `99999999` died with `OverflowError: timeout is too large`, with no result row and log.md unchanged. It exits 0 after: both values record `[ ] repository-check — invalid timeout_seconds: expected a positive integer no larger than 2147483 (about 24 days)` and the closure block is written. The `2147483` control passes both times. The bound holds in isolation on CPython 3.10.22, 3.11.18, 3.12.16, 3.13.18 and 3.14.4 on Linux. The new tests in `tests/test_attest_automated_timeout.py` fail on `236ddff6` (old bound, no backstop) and pass on the fix.
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: n/a
- **Tests**: 1567 passed / 0 failed (`uv run python -m unittest discover -s tests`); `tests.test_attest_automated_timeout` 7/7; `uv run goc validate` exit 0; `scripts/sync_plugin_assets.py --check`, `check_card_language.py` and `check_card_frontmatter_yaml.py` clean.
- **Not fixed here**: an integer element (`cmd: ["sleep", 5]`), an empty `cmd: []` and a null `cmd` still crash `_run_automated_check` with a traceback. That family is tracked on the decision-gated [attest-cmd-as-string-fails-with-misleading-single-character-not-found-error](../attest-cmd-as-string-fails-with-misleading-single-character-not-found-error/).

## Closure verification (2026-12-01T05:02:28Z)

### Layer-3 (GoC DoD)

- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 3/3 ticked
- [x] log-md-closure-entry — '## 2026-12-01T05:02:16Z — Closure' present
