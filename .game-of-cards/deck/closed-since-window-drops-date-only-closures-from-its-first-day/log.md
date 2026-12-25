## 2026-12-21T01:12:00Z — Parked unverified by the 2026-12-21 audit-deck pass

Surfaced by the round's general-purpose hunter agent. The filing pass re-read
`_is_date_only`, `_closed_at_instant`, `parse_closed_since` and the window
filter in `_cmd_default`, and re-ran the two-card scenario on a scratch deck
(output in the README). Dedup covered `closed-since`, `_closed_at_instant` and
`date-only`. The nearest card,
`board-done-column-and-closed-views-sort-by-scheduler-value-hiding-recent-closures`,
is about sort order, not window membership.

The hunter rated it medium. The filing pass parked it at low because current
goc writes datetime stamps, so only legacy, migrated or hand-closed cards
carry the date-only shape. Parked rather than filed: the round's reproducer
budget went to the mirror-sync card.

## 2026-12-25T04:27:36Z — Closure

- **What changed**: `goc/engine.py:3843-3861` — new `_closed_on_or_after`
  compares a date-only `closed_at` (string or `date`) by its UTC day and a
  datetime as an instant; the `--closed-since` filter in `_cmd_default`
  (`goc/engine.py:5134-5138`) calls it instead of comparing the midnight
  promotion. The `--closed-since` help text says a date-only `closed_at`
  counts as its whole UTC day. Plugin mirrors re-synced.
- **Verification**: `reproduce.py` exit 1 -> 0 (before:
  `--closed-since 24h -> ['datetime-inside-window']`; after: both cards, as
  the absolute form and `--done --since` already listed).
  `tests/test_closed_since_date_only_closures.py` adds 10 tests: its CLI test
  fails against the pre-fix engine extracted from HEAD, and 6 unit tests fail
  with the old midnight comparison swapped back in. The absolute-threshold
  tests pass both ways, which is the point: a midnight threshold reads the
  same either way, so `--closed-since YYYY-MM-DD` keeps its results.
- **Falsification recipe**: not met. The date-only card was omitted, and
  nothing a user reads documents midnight promotion as the window's
  semantics. `--help` said "falls within WINDOW", the standup skill says
  "falls within the last 24 hours", and card-schema's reference calls the
  two stamp shapes ordering-compatible. The only "a bare date is midnight
  UTC" sentence (advance-card) is about `waiting_until` deadlines, a
  different field with deliberate start-of-day semantics.
- **Audit**: no rubric configured; mechanical fix
- **Project impact**: n/a — this deck's 125 date-only stamps all predate
  2026-05-12, so no current `--closed-since` view of this deck changes.
- **Tests**: 1644 passed / 0 failed / 0 xfailed
  (`uv run python -m unittest discover -s tests`); `uv run goc validate`
  exit 0.

## Closure verification (2026-12-25T04:27:46Z)

### Layer-3 (GoC DoD)

- [x] schema-validates — passes goc validate's per-card rules
- [x] advanced-by-closed — no advanced_by edges
- [x] dod-100-percent — 4/4 ticked
- [x] log-md-closure-entry — '## 2026-12-25T04:27:36Z — Closure' present
