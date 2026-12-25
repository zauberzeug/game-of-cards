---
title: closed-since-window-drops-date-only-closures-from-its-first-day
summary: "A relative --closed-since window (24h, 7d) promotes a date-only closed_at to midnight UTC and compares it against now minus the window, so a card closed on the window's first calendar day is dropped while --closed-since <that date> lists it. That breaks the rule _is_date_only states for comparing a day-granular value with a datetime, on the filter the standup skill's 24h view uses."
status: active
stage: null
contribution: low
created: "2026-12-21T01:07:52Z"
closed_at: null
human_gate: none
advances: []
advanced_by: []
tags: [bug, api-contract, unverified]
definition_of_done: |
  - [ ] TDD: a `reproduce.py` builds a deck with a done card whose `closed_at` is the bare UTC date of now minus 24h, plus a datetime closure inside the window. It exits 1 while `goc --closed-since 24h --json` omits the date-only card, and the `unverified` tag is dropped once it lands.
  - [ ] TDD: a regression test pins the relative-window comparison for date-only stamps: day granularity, as `_is_date_only` states. An absolute `--closed-since YYYY-MM-DD` and `--done --since` keep their current results.
  - [ ] MECHANICAL: the window filter at `goc/engine.py:5112-5116` compares a date-only `closed_at` by calendar day, or the card is flipped to `disproved` with the reason midnight promotion is the intended window semantics recorded in log.md.
  - [ ] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass, and the plugin mirrors are re-synced.
worker: {who: "claude[bot]", where: main}
---

# A relative --closed-since window drops date-only closures from its first day

Parked `unverified` by the 2026-12-21 audit-deck pass under its
park-or-disprove rule. The round's general-purpose hunter agent surfaced it.
The filing pass re-read the code and re-ran the scenario. Nobody has written a
`reproduce.py` yet.

## Hypothesis

`_is_date_only` (`goc/engine.py:1494-1507`) states the rule for comparing a
day-granular value with an instant:

> callers that compare such a value against a full datetime must compare at
> day granularity rather than promoting it to midnight UTC.

The `--closed-since` window does the opposite. `_closed_at_instant`
(`goc/engine.py:3820-3839`) turns a bare `YYYY-MM-DD` into midnight UTC, and
the filter compares that instant against the threshold
(`goc/engine.py:5114-5115`):

```python
if (dt := _closed_at_instant(t.closed_at)) is not None
and dt >= closed_since_threshold
```

For a relative window the threshold is `now - N` (`parse_closed_since`,
`goc/engine.py:3796`). That instant usually falls after midnight on its own
calendar day, so a card stamped with that day is dropped, although most of
that day lies inside the window. The absolute form (`--closed-since
2026-12-20`, threshold at midnight) and `--done --since 2026-12-20` (a string
comparison) both list the same card. `validate` already compares mixed shapes
by day (`goc/engine.py:2307-2308`).

Re-run by the filing pass on a scratch deck at `2026-12-21T01:07:46Z`. Both
cards passed `goc validate`:

```
--closed-since 24h -> ['closed-datetime-inside-window']
--closed-since 2d -> ['closed-datetime-inside-window', 'closed-date-only-on-window-start-day']
--closed-since 2026-12-20 -> ['closed-datetime-inside-window', 'closed-date-only-on-window-start-day']
```

## Why it matters, and why it is low

`Skill(standup)` reads closures through `goc --json --closed-since 24h --slim`
(`goc/templates/skills/standup/SKILL.md:71`). A date-only closure from
yesterday drops out of "closed in the last 24h" silently. The reach is narrow:
current goc stamps `closed_at` as a datetime. Date-only stamps come from
goc v0.0.15 and earlier, from migrated legacy cards (125 in this deck, all
closed long before any short window), and from hand-closed cards.

## Why deferred

This round filed one card with a reproducer
([mirror-sync-hook-leaves-stale-mirrors-staged-and-commits-mirrors-of-uncommitted-files](../mirror-sync-hook-leaves-stale-mirrors-staged-and-commits-mirrors-of-uncommitted-files/)).
This one is narrower and had no budget for a `reproduce.py`.

## Falsification recipe

In a temp deck, write two done cards that pass `goc validate`. One has
`closed_at` equal to the UTC date of now minus 24h, as a bare date. The other
has a datetime inside the window. Run `goc --closed-since 24h --json --slim`.
The hypothesis is disproved if the date-only card is listed, or if the window
semantics are documented as midnight promotion anywhere a user would read
them (`--help`, the standup and card-schema skills).
