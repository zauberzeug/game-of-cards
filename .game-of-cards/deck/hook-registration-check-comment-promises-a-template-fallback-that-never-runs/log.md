## 2026-12-21T01:12:00Z — Parked unverified by the 2026-12-21 audit-deck pass

Surfaced by the round's general-purpose hunter agent, which reproduced the
"does not ship" errors in a temp copy of the tree. The filing pass re-read
`validate_plugin_hook_registration` and confirmed the `registry.exists()` skip
makes the `else shipped_by_source` branch unreachable. `git log -S` puts the
branch's arrival at `cdef05a0`. Dedup covered `shipped_by_source`,
`hooks_dir.exists` and the comment's wording, with no deck hits.

Parked at low: the code is dead and the comment is misleading, but no shipped
behavior changes.
