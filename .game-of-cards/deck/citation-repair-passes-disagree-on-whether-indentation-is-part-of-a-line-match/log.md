## 2026-12-21T02:11:32Z — Filed by the 2026-12-21 refine-deck pass

Found while checking why the pass's first round proposed 12 plain unique
relocations on cites no `goc/` commit had moved since the previous pass. All 12
were written by the 2026-11-23 pass and had been defunct, with a unique exact
match, on the trees the 2026-12-07 and 2026-12-14 passes ran on. Both passes
repaired other cites written in the same commit (237 of them on 2026-12-07)
and left these alone without reporting them separately. The one trait the 12
share is a twin of each anchor line that differs only in indentation, which a
stripped comparison counts as a second copy.

The pass then replayed its own decision phase on the deck before its commit
(0e2835ba), once comparing exact lines and once comparing stripped ones, with
everything else equal. Exact proposed 56 relocations and stripped proposed 51.
The five that differ are ranges whose end has deeper copies inside its own
definition, which the enclosing-definition tie-break cannot tell apart. The
pass applied the exact reading, the one the test suite's `relocate()`
implements, and each of the 54 cites it moved keeps the def/class chain its
anchor line had.

Filed at human_gate none. Only one fix fits the recipe as it stands. The
reference already rejects whitespace normalization as a relaxation, and the
recipe's only executable form compares exact lines. So the fix states that
reading where the comparison is made, and does not pick between two
behaviours.
