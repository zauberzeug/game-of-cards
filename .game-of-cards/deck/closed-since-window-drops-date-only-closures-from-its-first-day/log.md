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
