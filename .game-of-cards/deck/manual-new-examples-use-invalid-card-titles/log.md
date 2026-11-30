## 2026-11-30T00:59:38Z — Post-close: the README.md:116 example survives in ABOUT.md

Found by an audit pass. The example this card listed as `README.md:116` was
moved into `ABOUT.md` by `e6dece2e` before the fix landed, and the fix
(`2b40e9c7`) touched only `goc.md`. `ABOUT.md:94` still reads
`uv run goc new "card title"`, which exits 2 on the title rule. This card's
`reproduce.py` is run by no test, and the same redesign commit re-pointed its
file list from `docs/cli.md` to `goc.md` without adding `ABOUT.md`, so it
reported `invalid_doc_examples=0` throughout. Filed as
[published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/),
together with the lifecycle blocks in `CONTRIBUTING.md`, `goc.md` and
`site/llms.txt`. A `## Post-close follow-up` pointer was added to this
card's README.
