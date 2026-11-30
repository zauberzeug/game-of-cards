## 2026-11-30T01:07:38Z — Parked by audit-deck (unverified)

A hunter agent in the same audit round surfaced this. It was parked under the
park-or-disprove rule beside the round's filed card,
[published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/).
The filing pass confirmed the cited `git_cwd = str(DECK_ROOT)` and the
`REPO_ROOT` contract in `_resolve_project_roots` by reading them. The
both-direction reproduction is the hunter's. Dedup: the three other
closure_on_integration cards cover other defects in the same check.
