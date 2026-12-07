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
