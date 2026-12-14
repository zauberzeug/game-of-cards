## 2026-12-07T02:16:14Z — Filed by the 2026-12-07 refine-deck pass

Found while running the citation anchor check. Its first round proposed moving
the lead of two frontmatter number lists (`engine.py:6018, …` by +1248 and
`engine.py:691,490` by +306) because the classifier applied the records rule
to body lines only. Both were held before the commit, but the near miss showed
that the recipe never says what a list is. The passes since 2026-11-09 had
skipped lists by convention, and the passes before that moved their leads.
Continuations (``:N`` after a full cite) turned out to be the same gap: this
pass moved six leads beside numbers that have been stranded since their own
filing or a hand fix.

The pass's own repairs stay. Each moved lead is correct at HEAD, and the
path-less numbers beside it were already off their lines before the pass, so
reverting would only make the lead wrong again. Filed at `human_gate: none`
with a recommended fix (one cite, one path, plus a migration) per the
runner's instruction; raise the gate if the alternative is preferred.

## 2026-12-14T02:13:47Z — Refine-deck pass: two path-less shapes the migration and reproducer miss

The 2026-12-14 hygiene pass found path-less line numbers that the 4876a85c
migration did not rewrite. `reproduce.py` does not count them either: it
exits 0 on 20d367e5, with 1 path-less number counted and that one current.

- **A backticked bare number after a cite.**
  `mutate-frontmatter-field-append-truncates-final-keep-block-scalar` reads
  "(`goc/engine.py:5682`, `5310`)". `5310` was written at filing (10d51bfd,
  2026-07-23), where it named `_cmd_status`'s `closed_at` append. HEAD holds
  that line once, at goc/engine.py:7378, and HEAD line 5310 is a docstring.
  The lead beside it moved six times, 4270 to 5682, while `5310` stayed. That
  is a stranded member in a shape none of the reproducer's four patterns
  matches, and the only one of its shape in open or active cards.
- **Prose `line N` / `lines N-M` labels with no path.** 75 occurrences in 32
  open or active cards (30 decision-gated), counted outside fences with
  traceback and parser-error records excluded. Each names a line of a file
  its sentence implies but never writes, so neither the citation recipe nor
  the migration's patterns reach it. Spot checks find them thousands of lines
  off. "line 4593 (`filed = t.created or now`)" is now goc/engine.py:8345.
  "The guard at lines 4388-4390" in `_cmd_advance` is now goc/engine.py:7967-7969.
  "Line 826" (`text.split("---", 2)`) is now goc/install.py:1466. The
  `sorted(by_gate.keys())` loop cited as "line 4654" is now goc/engine.py:8449.

Both shapes have this card's root cause, a line number written without its
path, so they are evidence for DoD items 1 and 4 rather than a new card. Item
4's migration needs both shapes, and item 1's reproducer needs to count them,
or it reads zero while they rot. This pass rewrote none of them, because the
migration is this card's claimed work.
