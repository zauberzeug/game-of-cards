## 2026-11-09T01:58:14Z — Staleness re-check

As-filed anchor gone from HEAD: `engine.py:161`
(`data = yaml.safe_load(m.group(1))`), moved by `05e13fc5`; the
frontmatter-parse call in `parse_frontmatter` now reads
`yaml.safe_load(m.group(1) + m.group(2))`.
Reproducer: none.
Verdict: not verified (no reproducer) — needs a human re-read. Re-anchored
`engine.py:161` → `:253`. Seen in HEAD, not verified: sites #1
(`load_deck_config`) and #3 (canonical-tags loader) now carry per-site
`isinstance(_, dict)` guards; site #2's probe now lives in
`_shared_worktree_deck_root` and still calls `.get` on an unchecked result.
Gate unchanged.

## 2026-11-30T05:03:58Z — Staleness re-check

Code moved under sites #1 and #2 in the commit that closes
[unparseable-config-yaml-is-silently-ignored-and-auto-commit-turns-back-on](../unparseable-config-yaml-is-silently-ignored-and-auto-commit-turns-back-on/).
Both config.yaml readers now go through one reader, `_read_config_file`
in `goc/engine.py`. It rejects the wrong shape at the source: a file that
does not parse, or does not parse to a mapping, raises `DeckConfigError`
naming the file. Neither a warning nor a coercion to `{}`, and `goc`
refuses every verb on it with exit 2.
- Site #1 `load_deck_config`: no longer coerces a non-mapping file to `{}`.
  It raises the same error.
- Site #2, the shared-deck probe, now `_shared_deck_request`: the
  top-level shape is checked by the reader, and the `workflow` value by an
  `isinstance(_, dict)` guard. No `.get` runs on an unchecked result.
- Site #3, the canonical-tags fenced-YAML loader: untouched.

This settles nothing for the family beyond config.yaml: JSON settings and
the canonical-tags blocks still follow their per-site guards. Reproducer:
none. Verdict: two of the three outstanding sites changed shape; the
A/B/C pick still needs a human re-read. Gate unchanged.

## 2026-12-07T02:05:32Z — Dashboard corrected to the re-check entries

The 2026-11-09 and 2026-11-30 entries recorded the code moving under all
three outstanding sites, but the summary still said "three more unguarded
callsites are still on disk". Read in HEAD on `efe401a9`: `load_deck_config`
returns `_read_config_file(path)`, which raises `DeckConfigError` on a file
that parses to anything but a mapping. The shared-deck probe
(`_shared_deck_request`) reads through the same function and guards
`workflow` with `isinstance(_, dict)`. The canonical-tags loader wraps the
parse in `try/except` and skips a non-mapping block. No reproducer exists.
Verdict: evidence rotted for the instance list; the family question (A vs
B/C for future loaders) stands — left at its gate for a human to re-scope
or retire. Rewrote the summary, renamed the instance section to say it is
as filed, and opened `## Decision required` with a status line. Options,
DoD, gate and tags unchanged. This pass's citation repair moved four of the
card's numbers to HEAD; `engine.py:135` and `goc/engine.py:466-471` were
declined (anchor text absent).
