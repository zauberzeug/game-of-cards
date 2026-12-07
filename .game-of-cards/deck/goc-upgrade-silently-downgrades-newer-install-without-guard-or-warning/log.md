
## 2026-09-01T05:45:00Z — Staleness re-check

Still live — this card's defect is untouched. But the code it quotes has
moved: closing
`goc-upgrade-cannot-repair-a-damaged-install-at-the-same-version` rewrote the
same-version guard this card's `## Location` block excerpts. `and not dry_run`
and the three `pending_*` terms are gone; the guard now reads
`plan_has_effect`, derived from `_plan_upgrade_writes`. The line numbers in
`## Location` all shifted, and there is still no ordering check anywhere in
`upgrade()`, so the defect and the proposed fix site are unchanged in
substance — a downgrade guard would sit next to `existing == __version__` at
`goc/install.py:1989`. The two rmtree/sentinel citations moved too
(`_sync_skill_tree`'s wipe is now `goc/install.py:1427`, the sentinel
write `:2048`). Re-verify against current line numbers before working
this card; nothing here lowers its gate.

## 2026-12-07T01:53:15Z — Staleness re-check: falsifying recipe run, promoted

97 days since the last re-check, so refine-deck's unverified decay applied.
The recipe was cheap, so it ran instead of the card being parked again:
the new `reproduce.py` (DoD item 1) installs `--local-skills` in a scratch
repo, stamps `.goc-version` as `9.9.9`, adds a line to the vendored deck
skill, and runs `goc upgrade` with stdin closed. On `b125da3a`: exit 0,
`goc upgrade complete for agents: claude — 9.9.9 → 0.0.29.post1.dev18.`,
sentinel rewritten to `0.0.29.post1.dev18`, the added skill line gone, no
downgrade wording. `reproduce.py` exits 1.

Verdict: still live, now verified. DoD item 1 checked and `unverified`
dropped, as that item asks. `## Evidence` now carries the run, and
`## Location` is re-anchored by reading: the equality guard
`goc/install.py:2143-2153`, the vendored sync loop `:2204-2207`, the
`_sync_skill_tree` wipe `:1574-1578`, and the sentinel write `:2222`. The
guard's snippet now shows the current `and not agents_explicit` term in
place of the removed `and not dry_run`. Gate unchanged: which guard to
ship is still the open decision.
