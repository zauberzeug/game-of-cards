## 2026-12-21T01:12:00Z — Evidence added by the 2026-12-21 audit-deck pass

Two more executable sites, surfaced by the round's general-purpose hunter
agent and re-run by the filing pass on this repo's canonical deck. The
orphaned-dependency sub-checks 3 and 4 in `refine-deck/reference.md`
(`:125`, `:144-145`) hard-code the legacy `deck/` root. Run as written, each
prints `ugrep: warning: deck/...: No such file or directory` to stderr and
nothing to stdout, so the pass reports clean. Both checks find 0 markers at
the canonical root here today, so nothing is being missed in this deck yet;
the silent failure is the point.

Added to the Location list rather than filed separately, because the root
cause is this card's (a shipped skill naming the legacy root). Either option
in the decision fixes them, since both are runnable commands. Gate and
options unchanged.
