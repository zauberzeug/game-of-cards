
## 2026-08-01 — consumer evidence: the drift shipped a wrong audit verdict downstream (claude-code, downstream consumer host)

Concrete cost of the drift, observed in a downstream consumer repository: their card
`deck-commands-run-from-a-subdirectory-report-a-healthy-empty-deck`
(2026-07-31) reproduced the healthy-empty-deck defect against the
marketplace 0.0.27 bundle — whose engine still reads "Otherwise returns
cwd unchanged" — while this repo's HEAD had shipped the walk-up fix in
3e17e3b3 on 2026-07-15 under the *same* 0.0.27 version string. Two weeks
of drift turned a fixed defect into a fresh downstream bug card plus a
refine pass that had trusted an empty aggregate read. Sibling filing:
[subdirectory-deck-resolution-has-no-test-pinning-it](../subdirectory-deck-resolution-has-no-test-pinning-it/).

## 2026-11-29 — pin bumped to v0.0.29; v0.0.28 never reached this marketplace (claude-code, downstream consumer host)

- The drift recurred after the July bump to v0.0.27. v0.0.28 was tagged on 2026-10-13, and a bump PR (zauberzeug/zauberzeug-claude#29, opened 2026-10-21) stayed unmerged for five weeks. Meanwhile `main` kept shipping fixes under the unchanged 0.0.28 version string, among them the prompt router's opt-in gate of 2026-10-24 ([runtime-hooks-fire-in-repos-that-never-opted-in](../runtime-hooks-fire-in-repos-that-never-opted-in/)), which the v0.0.28 tag does not contain.
- On 2026-11-29, at the maintainer's request, v0.0.29 was cut from `main` (release run 46225975549; the tag is `1010141c` plus the version-literal commit `4a33e5e3`). The same PR, retargeted to v0.0.29, was merged as `14f50c27`. `claude plugin validate` passed on the plugin at the tag (one warning: no icon) and on the marketplace manifest.
- MECHANICAL box 1 ticked: the marketplace resolves game-of-cards to v0.0.29.
- The EMPIRICAL box stays open, and the reason is evidence for the decision. On a headless consumer host without GitHub credentials, `claude plugin marketplace update zauberzeug-claude` fails on both attempts: SSH remote without a key, HTTPS without credentials for the private repository. `claude plugin update game-of-cards@zauberzeug-claude` then proceeds with the stale local catalog and reports only "Warning: marketplace not refreshed". On that host the catalog was fast-forwarded by hand before `claude plugin update` landed 0.0.29 ("updated from 0.0.28 to 0.0.29"; a second run reports `up_to_date`). A bumped tag therefore never reaches such hosts by itself. A floating ref (option 2) would need no catalog change for a new release; whether `claude plugin update` then follows a moving branch is untested.
