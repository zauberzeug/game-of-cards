---
title: closed-since-window-drops-date-only-closures-from-its-first-day
summary: "A relative --closed-since window (24h, 7d) promotes a date-only closed_at to midnight UTC and compares it against now minus the window, so a card closed on the window's first calendar day is dropped while --closed-since <that date> lists it. That breaks the rule _is_date_only states for comparing a day-granular value with a datetime, on the filter the standup skill's 24h view uses."
status: done
stage: null
contribution: low
created: "2026-12-21T01:07:52Z"
closed_at: "2026-12-25T04:27:50Z"
human_gate: none
advances: []
advanced_by: []
tags: [bug, api-contract]
definition_of_done: |
  - [x] TDD: a `reproduce.py` builds a deck with a done card whose `closed_at` is the bare UTC date of now minus 24h, plus a datetime closure inside the window. It exits 1 while `goc --closed-since 24h --json` omits the date-only card, and the `unverified` tag is dropped once it lands.
  - [x] TDD: a regression test pins the relative-window comparison for date-only stamps: day granularity, as `_is_date_only` states. An absolute `--closed-since YYYY-MM-DD` and `--done --since` keep their current results.
  - [x] MECHANICAL: the window filter at `goc/engine.py:5134-5138` compares a date-only `closed_at` by calendar day, or the card is flipped to `disproved` with the reason midnight promotion is the intended window semantics recorded in log.md.
  - [x] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass, and the plugin mirrors are re-synced.
worker: {who: "claude[bot]", where: main}
---

# A relative --closed-since window drops date-only closures from its first day

Filed `unverified` by the 2026-12-21 audit-deck pass. `reproduce.py`
confirmed the defect on 2026-12-25, and the fix below landed the same day.

## What was broken

`_is_date_only` (`goc/engine.py:1494-1507`) states the rule for comparing a
day-granular value with an instant:

> callers that compare such a value against a full datetime must compare at
> day granularity rather than promoting it to midnight UTC.

The `--closed-since` window did the opposite. `_closed_at_instant`
(`goc/engine.py:3821-3840`) turns a bare `YYYY-MM-DD` into midnight UTC, and
the filter compared that instant against the threshold:

```python
if (dt := _closed_at_instant(t.closed_at)) is not None
and dt >= closed_since_threshold
```

For a relative window the threshold is `now - N` (`parse_closed_since`,
`goc/engine.py:3797`). That instant usually falls after midnight on its own
calendar day, so a card stamped with that day was dropped, although most of
that day lies inside the window. The absolute form (`--closed-since
2026-12-24`, threshold at midnight) and `--done --since 2026-12-24` (a string
comparison) both listed the same card. `validate` already compared mixed
shapes by day (`goc/engine.py:2307-2308`).

## Fix

`_closed_on_or_after` (`goc/engine.py:3843-3861`) is the window's membership
test, and the filter in `_cmd_default` (`goc/engine.py:5134-5138`) calls it.
A datetime stamp still compares as an instant. A date-only stamp, string or
`date`, passes when its day is on or after the threshold's UTC day. An
absolute threshold is a midnight, where the day reading and the old midnight
reading agree, so `--closed-since YYYY-MM-DD` keeps its results.
`--done --since` was never affected. `goc --help` now says a date-only
`closed_at` counts as its whole UTC day (`goc/engine.py:4682-4686`).

`tests/test_closed_since_date_only_closures.py` pins the day reading for
every relative unit, the instant reading for datetimes, a threshold in
another zone read in UTC, and the absolute form's unchanged results. It also
runs the real CLI on a clock-stamped deck. That CLI test fails against the
pre-fix engine, and 6 of the unit tests fail with the old comparison swapped
back in.

## Reproducer

`reproduce.py` stamps three done cards from the clock: a date-only closure on
the window's first day, a datetime closure an hour ago, and a date-only
closure the day before the window. It runs `goc --closed-since 24h --json
--slim` through the real CLI and exits 0 when the first-day card is listed and
1 when it is omitted. It exits 2 when a precondition breaks: the scratch deck
fails `goc validate`, the in-window datetime card is missing, or the
day-before card is listed. If UTC midnight passes mid-run, it re-runs once.
Before the fix it exited 1:

```
goc --closed-since 24h          -> ['datetime-inside-window']
goc --closed-since 2026-12-24   -> ['datetime-inside-window', 'date-only-on-window-first-day']
goc --done --since 2026-12-24   -> ['datetime-inside-window', 'date-only-on-window-first-day']
```

After the fix it exits 0, and all three forms list both cards.

## Why it matters, and why it is low

`Skill(standup)` reads closures through `goc --json --closed-since 24h --slim`
(`goc/templates/skills/standup/SKILL.md:71`). A date-only closure from
yesterday dropped out of "closed in the last 24h" without a word. The reach is
narrow: current goc stamps `closed_at` as a datetime. Date-only stamps come
from goc v0.0.15 and earlier, from migrated legacy cards, and from hand-closed
cards. This deck holds 125, the newest closed on 2026-05-11, so none of its
current views changes.
