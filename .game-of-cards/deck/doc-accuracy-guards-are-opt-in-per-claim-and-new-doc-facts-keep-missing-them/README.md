---
title: doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them
summary: "tests/test_guidance_accuracy.py now holds twelve guard classes, plus four more in their own files, each added reactively after a reader caught a doc claim that had already rotted. Nothing sweeps the doc surfaces for UNGUARDED restatements of tree-derived facts, so every next stale claim is found by a human or an audit pass rather than by CI. Fourteenth instance of the shape; the fix path needs a scope decision that must say which surfaces count — the ninth added prose restating *prose*, where a derive-from-tree guard is structurally impossible, the eleventh added machine-readable manifests, where it is not just possible but cheap, and the twelfth added the public website plus a claim whose ground truth is an external registry rather than this tree. The thirteenth widens nothing and is the sharpest for it: three false clauses in an *already-guarded* AGENTS.md sentence, all three written by an earlier instance's own repair, so neither a per-surface sweep nor per-claim pinning would have caught them. The fourteenth adds the first surface whose rot is executed rather than read — a skill body specifying a procedure an agent follows literally, which moved 165 correct citations onto unrelated code before it was caught — and it is guardable only by running the instruction against a fixture, which is neither option as written."
status: open
stage: null
contribution: medium
created: "2026-07-26T07:47:11Z"
closed_at: null
human_gate: decision
advances: []
advanced_by:
  - generated-agents-guidance-overstates-done-commit
  - agents-md-architecture-section-cites-removed-click-and-omits-verbs
  - deck-skill-board-legend-misstates-pullability-of-dependency-flagged-cards
  - sort-default-docstring-cites-wrong-engine-line-for-value-walk-dangling-edge-drop
  - create-card-and-deck-skills-claim-goc-new-scaffolds-a-reproduce-py-stub
  - cli-reference-plugin-sections-describe-a-payload-goc-no-longer-ships
  - ci-workflow-header-miscounts-skill-templates-and-cites-a-nonexistent-card
  - openclaw-verb-mirror-comment-names-click-in-an-argparse-cli
  - story-tag-predicate-fails-on-two-thirds-of-the-cards-carrying-it
  - card-schema-reference-links-to-a-deck-card-no-consumer-repo-has
  - openclaw-plugin-manifest-config-options-do-not-behave-as-documented
  - llms-txt-still-presents-the-clawhub-install-as-unpublished
  - five-of-six-content-stubs-promise-inlining-no-shipped-skill-performs
  - meta-fix-predicate-cannot-fire-on-a-newly-filed-umbrella-card
  - agents-md-cli-bullet-describes-parser-wiring-the-entry-point-never-does
  - second-citation-repair-pass-moves-correct-cites-onto-unrelated-code
  - cli-reference-steers-authors-onto-deprecated-blocked-status-not-the-wait-overlay
  - migrate-list-style-help-promises-key-order-normalisation-the-emitter-never-does
  - hook-catalogue-cites-an-audit-skill-section-that-never-existed
  - installed-files-point-readers-at-a-deck-folder-install-never-creates
  - shipped-docs-abbreviate-the-deck-path-to-a-root-install-no-longer-creates
  - contributor-guide-sends-readers-to-a-conventions-file-that-holds-no-conventions
  - shipped-epic-recipe-builds-the-backwards-edge-its-own-next-bullet-forbids
  - cli-reference-plugin-switch-recipe-deletes-user-skills-and-the-next-upgrade-reverts-it
  - install-docs-still-describe-the-pre-plugin-install-model-and-a-removed-no-harness-flag
  - deck-location-doc-says-claims-push-by-default-and-last-writer-wins
  - deck-skill-promises-git-merge-settles-claim-races-the-default-config-never-detects
  - shipped-skills-still-point-at-the-deck-script-and-schema-file-goc-replaced
  - codex-install-guidance-predates-the-codex-plugin-and-its-bundled-engine
  - agents-md-says-goc-validate-checks-hook-entries-in-claude-settings
  - agents-md-mislabels-claude-settings-json-as-user-owned-permission-list
  - kickoff-autonomy-choice-hands-off-to-host-complements-that-carry-no-recipe
  - loop-examples-trail-a-bare-interval-that-claude-code-does-not-parse
  - engine-comments-claim-unflagged-placeholder-cards-count-as-drafts
  - engine-still-names-the-deck-script-and-schema-file-goc-replaced
  - reproduce-py-recipe-crashes-in-repos-without-a-pyproject-toml
  - plugin-payload-still-declares-click-and-pyyaml-dependencies-the-engine-dropped
  - internal-project-name-keeps-reaching-cards-because-the-rule-against-it-is-unguarded
  - bug-tag-row-excludes-epic-though-card-schema-calls-the-axes-orthogonal
  - published-manual-card-walkthroughs-fail-when-run-as-written
  - refine-deck-unverified-decay-prescribes-a-disproved-flip-the-engine-refuses-on-gated-cards
  - card-schema-says-summary-is-not-validator-enforced-but-validate-requires-it
  - attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check
  - claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed
  - advance-card-guide-says-priority-flows-the-wrong-way-along-an-advances-edge
tags: [meta-fix, documentation, infra]
definition_of_done: |
  - [ ] (replace with real criteria once the decision below is recorded)
---

# Doc-accuracy guarding is opt-in per claim, so each new stale doc fact is found by a human

`tests/test_guidance_accuracy.py` is this repo's answer to doc drift: a test that
pins a prose claim to the code or tree it describes. The mechanism works — but it
is applied **one claim at a time, always after the fact**. Twelve guard classes now
live in that file (four further guards got their own files), and every one was written in
response to an already-rotted claim someone happened to notice. Nothing looks for
the *unguarded* claims.

## The instance list

| Guard class | Filed by | Closed |
|---|---|---|
| `GuidanceAccuracyTest` | [generated-agents-guidance-overstates-done-commit](../generated-agents-guidance-overstates-done-commit/) | 2026-05-05 |
| `AgentsArchitectureAccuracyTest` | [agents-md-architecture-section-cites-removed-click-and-omits-verbs](../agents-md-architecture-section-cites-removed-click-and-omits-verbs/) | 2026-05-27 |
| `DeckBoardLegendAccuracyTest` | [deck-skill-board-legend-misstates-pullability-of-dependency-flagged-cards](../deck-skill-board-legend-misstates-pullability-of-dependency-flagged-cards/) | 2026-06-18 |
| `DocstringCitationAccuracyTest` | [sort-default-docstring-cites-wrong-engine-line-for-value-walk-dangling-edge-drop](../sort-default-docstring-cites-wrong-engine-line-for-value-walk-dangling-edge-drop/) | 2026-06-24 |
| `CreateCardScaffoldClaimAccuracyTest` | [create-card-and-deck-skills-claim-goc-new-scaffolds-a-reproduce-py-stub](../create-card-and-deck-skills-claim-goc-new-scaffolds-a-reproduce-py-stub/) | 2026-06-25 |
| `GocMdPluginReferenceAccuracyTest` | [cli-reference-plugin-sections-describe-a-payload-goc-no-longer-ships](../cli-reference-plugin-sections-describe-a-payload-goc-no-longer-ships/) | 2026-07-26 |
| *(none yet — open)* | [ci-workflow-header-miscounts-skill-templates-and-cites-a-nonexistent-card](../ci-workflow-header-miscounts-skill-templates-and-cites-a-nonexistent-card/) | — |
| `CliFrameworkPointerAccuracyTest` | [openclaw-verb-mirror-comment-names-click-in-an-argparse-cli](../openclaw-verb-mirror-comment-names-click-in-an-argparse-cli/) | 2026-07-26 |
| `ClaudeSettingsOwnershipAccuracyTest` | [agents-md-mislabels-claude-settings-json-as-user-owned-permission-list](../agents-md-mislabels-claude-settings-json-as-user-owned-permission-list/) | 2026-07-26 |
| *(none — not guardable by the technique; see below)* | [story-tag-predicate-fails-on-two-thirds-of-the-cards-carrying-it](../story-tag-predicate-fails-on-two-thirds-of-the-cards-carrying-it/) | 2026-07-27 |
| `test_no_shipped_skill_body_links_into_a_deck` (own file, `tests/test_skill_template_deck_links.py`) | [card-schema-reference-links-to-a-deck-card-no-consumer-repo-has](../card-schema-reference-links-to-a-deck-card-no-consumer-repo-has/) | 2026-07-29 |
| *(none yet — open)* | [openclaw-plugin-manifest-config-options-do-not-behave-as-documented](../openclaw-plugin-manifest-config-options-do-not-behave-as-documented/) | — |
| `LlmsTxtInstallChannelTest` (own file, `tests/test_llms_txt_install_channels.py`) | [llms-txt-still-presents-the-clawhub-install-as-unpublished](../llms-txt-still-presents-the-clawhub-install-as-unpublished/) | 2026-08-01 |
| *(no new class — four tests added to the existing `AgentsArchitectureAccuracyTest`)* | [agents-md-cli-bullet-describes-parser-wiring-the-entry-point-never-does](../agents-md-cli-bullet-describes-parser-wiring-the-entry-point-never-does/) | 2026-08-15 |
| `DocumentedAnchorRuleTest` + `SecondRepairPassTest` (own file, `tests/test_refine_deck_citation_anchor.py`) | [second-citation-repair-pass-moves-correct-cites-onto-unrelated-code](../second-citation-repair-pass-moves-correct-cites-onto-unrelated-code/) | 2026-08-17 |
| `MigrateListStyleKeyOrderScopeTest` (own file, `tests/test_migrate_list_style_key_order_scope.py`) | [migrate-list-style-help-promises-key-order-normalisation-the-emitter-never-does](../migrate-list-style-help-promises-key-order-normalisation-the-emitter-never-does/) | 2026-09-07 |
| `ContributorGuideAccuracyTest` | [contributor-guide-sends-readers-to-a-conventions-file-that-holds-no-conventions](../contributor-guide-sends-readers-to-a-conventions-file-that-holds-no-conventions/) | 2026-09-21 |
| `SkillAdvanceExampleDirectionTest` (own file, `tests/test_skill_advance_example_direction.py`) | [shipped-epic-recipe-builds-the-backwards-edge-its-own-next-bullet-forbids](../shipped-epic-recipe-builds-the-backwards-edge-its-own-next-bullet-forbids/) | 2026-09-21 |
| `PluginSwitchRecipeTest` (own file, `tests/test_plugin_switch_recipe.py`) | [cli-reference-plugin-switch-recipe-deletes-user-skills-and-the-next-upgrade-reverts-it](../cli-reference-plugin-switch-recipe-deletes-user-skills-and-the-next-upgrade-reverts-it/) | 2026-10-02 |
| `InstallDocClaimsTest` (own file, `tests/test_install_doc_claims.py`) | [install-docs-still-describe-the-pre-plugin-install-model-and-a-removed-no-harness-flag](../install-docs-still-describe-the-pre-plugin-install-model-and-a-removed-no-harness-flag/) | 2026-10-03 |
| `DeckLocationClaimRowsTest` (own file, `tests/test_deck_location_claim_rows.py`) | [deck-location-doc-says-claims-push-by-default-and-last-writer-wins](../deck-location-doc-says-claims-push-by-default-and-last-writer-wins/) | 2026-10-04 |
| `ClaimRaceReassuranceTest` (own file, `tests/test_claim_race_reassurance.py`) | [deck-skill-promises-git-merge-settles-claim-races-the-default-config-never-detects](../deck-skill-promises-git-merge-settles-claim-races-the-default-config-never-detects/) | 2026-10-04 |
| `retired_files` sweep + `DeckLayoutBlockTest` (widened `tests/test_skill_template_deck_links.py`) | [shipped-skills-still-point-at-the-deck-script-and-schema-file-goc-replaced](../shipped-skills-still-point-at-the-deck-script-and-schema-file-goc-replaced/) | 2026-10-14 |
| `DeliveryChannelSurfacesTest` + `PreFixTextFiresTest` (own file, `tests/test_delivery_channel_surfaces.py`) | [codex-install-guidance-predates-the-codex-plugin-and-its-bundled-engine](../codex-install-guidance-predates-the-codex-plugin-and-its-bundled-engine/) | 2026-10-07 |
| `ClaudeSettingsHookEditClaimsTest` (own file, `tests/test_claude_settings_hook_edit_claims.py`) | [agents-md-says-goc-validate-checks-hook-entries-in-claude-settings](../agents-md-says-goc-validate-checks-hook-entries-in-claude-settings/) | 2026-10-07 |
| `ShippedRecipeTest` + `PreFixRecipeFiresTest` (own file, `tests/test_reproduce_recipe_root.py`) | [reproduce-py-recipe-crashes-in-repos-without-a-pyproject-toml](../reproduce-py-recipe-crashes-in-repos-without-a-pyproject-toml/) | 2026-10-17 |
| `PayloadManifestTest` + `PreFixManifestFiresTest` + `ManifestFormatTest` (own file, `tests/test_plugin_payload_dependency_manifests.py`) | [plugin-payload-still-declares-click-and-pyyaml-dependencies-the-engine-dropped](../plugin-payload-still-declares-click-and-pyyaml-dependencies-the-engine-dropped/) | 2026-10-17 |
| `PublishedInternalNamesGuardTest` (in `tests/test_card_authoring_rules.py`) | [internal-project-name-keeps-reaching-cards-because-the-rule-against-it-is-unguarded](../internal-project-name-keeps-reaching-cards-because-the-rule-against-it-is-unguarded/) | 2026-11-09 |
| `test_delivery_rows_leave_epic_orthogonal` (in `tests/test_canonical_tag_rows.py`) | [bug-tag-row-excludes-epic-though-card-schema-calls-the-axes-orthogonal](../bug-tag-row-excludes-epic-though-card-schema-calls-the-axes-orthogonal/) | 2026-11-20 |
| `PublishedWalkthroughsRunAsWrittenTest` + `GocNewSummaryHintTest` (own file, `tests/test_published_walkthroughs_run_as_written.py`) | [published-manual-card-walkthroughs-fail-when-run-as-written](../published-manual-card-walkthroughs-fail-when-run-as-written/) | 2026-11-30 |
| `CategoryBranchTest` + `PreFixTextFiresTest` + `LongFormTest` + `EngineGateTest` (own file, `tests/test_refine_deck_gated_refutations.py`) | [refine-deck-unverified-decay-prescribes-a-disproved-flip-the-engine-refuses-on-gated-cards](../refine-deck-unverified-decay-prescribes-a-disproved-flip-the-engine-refuses-on-gated-cards/) | 2026-12-01 |
| `CardSchemaSummaryRuleTest` + `SummaryRuleProbeTest` + `PreFixTextFiresTest` (own file, `tests/test_card_schema_summary_rule.py`) | [card-schema-says-summary-is-not-validator-enforced-but-validate-requires-it](../card-schema-says-summary-is-not-validator-enforced-but-validate-requires-it/) | 2026-12-07 |
| `Layer3CheckNamesTest` + `PreFixTextFiresTest` (own file, `tests/test_layer_3_closure_check_names.py`) | [attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check](../attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check/) | 2026-12-07 |
| `ClaimPushTargetsTheUpstreamTest` (own file, `tests/test_claim_push_targets_the_upstream.py`) | [claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed](../claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed/) | 2026-12-07 |
| `SkillValueInheritanceDirectionTest` (widened `tests/test_skill_advance_example_direction.py`) | [advance-card-guide-says-priority-flows-the-wrong-way-along-an-advances-edge](../advance-card-guide-says-priority-flows-the-wrong-way-along-an-advances-edge/) | 2026-12-14 |

Forty-five instances across seven months, each its own file → claim → fix →
guard cycle. `advanced_by` is the authoritative count; the table above shows
thirty-five of them, because nine closed instances and one still-open one carry
the edge but no row yet
([five-of-six-content-stubs-promise-inlining-no-shipped-skill-performs](../five-of-six-content-stubs-promise-inlining-no-shipped-skill-performs/),
[meta-fix-predicate-cannot-fire-on-a-newly-filed-umbrella-card](../meta-fix-predicate-cannot-fire-on-a-newly-filed-umbrella-card/),
[cli-reference-steers-authors-onto-deprecated-blocked-status-not-the-wait-overlay](../cli-reference-steers-authors-onto-deprecated-blocked-status-not-the-wait-overlay/),
[hook-catalogue-cites-an-audit-skill-section-that-never-existed](../hook-catalogue-cites-an-audit-skill-section-that-never-existed/),
[installed-files-point-readers-at-a-deck-folder-install-never-creates](../installed-files-point-readers-at-a-deck-folder-install-never-creates/),
[shipped-docs-abbreviate-the-deck-path-to-a-root-install-no-longer-creates](../shipped-docs-abbreviate-the-deck-path-to-a-root-install-no-longer-creates/),
[kickoff-autonomy-choice-hands-off-to-host-complements-that-carry-no-recipe](../kickoff-autonomy-choice-hands-off-to-host-complements-that-carry-no-recipe/),
[loop-examples-trail-a-bare-interval-that-claude-code-does-not-parse](../loop-examples-trail-a-bare-interval-that-claude-code-does-not-parse/),
[engine-comments-claim-unflagged-placeholder-cards-count-as-drafts](../engine-comments-claim-unflagged-placeholder-cards-count-as-drafts/),
[engine-still-names-the-deck-script-and-schema-file-goc-replaced](../engine-still-names-the-deck-script-and-schema-file-goc-replaced/)).
The gap ran three rows, then seven; the twenty-third instance is the first to
arrive with its row already written, and the twenty-fourth through
thirtieth did the same, so it held at six. The thirty-first closed in
July and was linked late, with its row (see the thirtieth below). Between
2026-10-08 and 2026-10-14 four more were linked, none of them with a DoD
naming a row, and none got one, so the gap stands at ten. The narrowing was
never the process self-correcting — a row exists only where that card's DoD
named it as a closure item, one card at a time. Absent such an item the table
is still a hand-maintained restatement of `advanced_by`, and it rots exactly
the way every claim catalogued in it did.
`Skill(audit-deck)`'s sibling-sweep rule sets the threshold at four: "If the sweep
would produce a 4th instance of an already-catalogued family, file the
architectural meta-fix instead." This card is that filing.

The seventh arrived the same day this card was filed, before any option below was
adopted — and it carries a finding that changes Option A's scope. Its two stale
claims ("All 11 skill templates" when there are 18; a shipped capability framed
as pending behind a card title that never existed) live in a **`.github/workflows/`
header comment**, a surface class absent from Option A's sweep list. Doc-shaped
prose is not confined to `.md` files: workflow headers, `Makefile`s and module
docstrings all restate tree state, and a sweep or lint scoped to the documentation
set would have missed this one.

The eighth widens the surface class once more — a **TypeScript source comment**
(`openclaw-plugin/index.ts`) — and adds the sharpest evidence yet that per-surface
guarding is the wrong unit. Its stale claim was *the same false claim* the second
instance already guarded: that goc's CLI is built with click. `AgentsArchitectureAccuracyTest`
pinned that down in `AGENTS.md` on 2026-05-27 and in `goc/cli.py`; the identical
assertion sat unguarded in the OpenClaw plugin entry for two more months. A guard
keyed to *the claim* rather than *the file* would have caught it the day the first
one was written. That is a datum for Option B: the cheap version of a shape-level
lint may be "every fact a guard already pins, pin everywhere it is asserted" —
grep the claim text across all tracked surfaces, not just the one where it was
caught.

The ninth is the first where the restated fact is **not tree state at all**, and
it is the one that bounds Option A. `Skill(refine-deck)` § "Tags without firing
predicates" restated the tag-application rule owned by `Skill(card-schema)`
("every applied tag must fire on title / H1 / first ~2500 chars of body"). On
2026-07-08 [meta-fix-tag-predicate-mismatches-how-the-deck-applies-the-tag](../meta-fix-tag-predicate-mismatches-how-the-deck-applies-the-tag/)
widened that rule at its source — the window became a *default* a row may
override — and the restatement was never touched. It sat wrong for nineteen days
until an audit pass caught it, and because refine-deck is the skill that
*executes* the rule on every hygiene sweep, the stale copy was the operative one:
an agent following it would have stripped `story` from 67 cards regardless of
what card-schema said.

Two things follow for the scope decision.

First, this instance is the strongest case yet for Option B, and it is stronger
than the eighth: there, one assertion was guarded and a copy elsewhere rotted;
here, **the act of fixing the first assertion is what created the stale second
one**. A claim-keyed guard is the only shape that catches that class, because the
rot is introduced by the repair.

Second, Option A cannot reach it. The good guards work by *deriving* the expected
value from the tree — count the directories, read the parser. Prose restating
prose has no tree to derive from; checking it means comparing the *meaning* of two
paragraphs, and no lint does that. So the fix for this surface class is
structural rather than test-shaped: **don't restate a rule another document owns —
point at it.** The repair took that route (refine-deck now says "a tag must
satisfy its own row's predicate" and defers, instead of re-specifying the
surface), and no guard was added, which is why its row in the table above is
empty. Any option adopted here should say explicitly whether prose-restating-prose
is in scope, because "add a guard" is not an available answer for it.

The eleventh widens the surface class a fourth time, to a **machine-readable
manifest**. [openclaw-plugin-manifest-config-options-do-not-behave-as-documented](../openclaw-plugin-manifest-config-options-do-not-behave-as-documented/)
found both keys in `openclaw-plugin/openclaw.plugin.json`'s `configSchema`
misdescribing the code: `deck_path` declares a settable override that no consumer
reads, and `pattern_generalization_check` declares `"default": true` against a
runtime gate, a source comment, and a README that all say off-by-default. This is
the same rot as a stale prose claim, but the surface is a JSON declaration rather
than a sentence — so a sweep scoped to prose (`.md`, comments, docstrings, workflow
headers) misses it entirely, and the scope decision should name manifests
explicitly.

It is also the cheapest instance yet for Option A, and that is the useful datum:
both claims are derivable. "Every key in a `configSchema` is referenced by at
least one consumer" and "every declared `default` equals the runtime gate's
default" are both tree-derived predicates of exactly the self-maintaining kind
described below — no restated constant, nothing to go stale. Where the ninth
instance bounded Option A from above (prose restating prose is unreachable), this
one shows the technique reaching *further* than the surfaces catalogued so far:
declarations in structured config are guardable, and nobody has looked there.

The twelfth widens the surface class a fifth time, to the **public website**, and
is the first instance whose ground truth lives outside this tree.
[llms-txt-still-presents-the-clawhub-install-as-unpublished](../llms-txt-still-presents-the-clawhub-install-as-unpublished/)
found `site/llms.txt` — the file LLMs ingest to learn how to recommend GoC — still
saying the OpenClaw install works "Once the plugin is published" and pointing
readers at a from-source build "Until publish lands", ten releases after ClawHub
began serving the package. It is the second confirmed member of the
**forward-looking promise** shape this card's taxonomy already names, and the
first where the promise had an externally observable fulfilment date it outlived
by eleven weeks.

Two datums for the scope decision.

First, it bounds Option A from a direction the ninth did not. Prose restating
prose is unreachable because there is no tree to derive from; here there *is* a
fact, but it is not in the tree — "is this package published?" is answerable only
by an external registry, so a derive-from-tree guard structurally cannot pin it,
and a guard that could would make CI depend on a third-party API.

Second, the repair shows the way around that, and it generalizes: guard the
**agreement among restatements** instead of the fact. Four in-repo surfaces
(`README.md`, `ABOUT.md`, `goc.md`, `site/index.html`) already asserted the
install was live; `tests/test_llms_txt_install_channels.py` pins llms.txt against
them, which is fully tree-derived and would have failed the day they diverged.
Where Option B says "pin every fact a guard already pins, everywhere it is
asserted", this adds: **when a fact has no in-tree source at all, the fact that N
surfaces restate it is itself the derivable invariant.** That reaches a class
neither option currently covers, and it costs one consistency test per claim
family rather than one guard per claim.

The thirteenth widens nothing — and that is what makes it the sharpest instance
in the table. Its surface (`AGENTS.md`'s `## Code architecture`) and its guard
class (`AgentsArchitectureAccuracyTest`) are the *second* instance's, already
catalogued here since 2026-05-27.
[agents-md-cli-bullet-describes-parser-wiring-the-entry-point-never-does](../agents-md-cli-bullet-describes-parser-wiring-the-entry-point-never-does/)
found all three clauses of the `goc/cli.py` bullet false at once: the parser
build, the `install`/`upgrade` registration and the `--version` ownership were
each attributed to a file that does none of them. Every one of those clauses was
written *by the second instance's own repair*, in the same sentence it was
fixing, and the guard it added that day — `test_cli_bullet_does_not_mention_click`
— went green on the rewritten text without ever looking at what the rewrite now
asserted.

This is the ninth instance's lesson ("the act of fixing the first assertion is
what created the stale second one") recurring inside a *guarded* surface, and it
narrows the unit of coverage by one more level. The eighth showed a guard keyed
to a file misses the same claim asserted elsewhere; this shows a guard keyed to a
*claim* misses the other claims in the sentence it guards. Neither Option A's
sweep (the surface has a guard) nor Option B's claim-keyed pinning (the three new
claims were novel, pinned nowhere) would have caught it.

The datum for the scope decision is therefore about *when* to sweep, not where:
the highest-yield moment to look for unguarded restatements is the commit that
edits a documentation sentence, because a repair rewrites more prose than it was
aimed at. Whatever option is adopted, a guarded surface should not be treated as
a covered one — the repair took the local route (four derived tests replacing the
one `click` regex, three of them checked against the stale text to prove they
fire), but the general shape is a diff-scoped check: **when a commit touches a
guarded doc surface, every factual clause in the changed lines needs a guard, not
just the one that motivated the edit.**

The fourteenth adds a surface class the taxonomy above has no row for: prose
that is **executed rather than read**. `Skill(refine-deck)`'s citation-repair
recipe told a hygiene pass to anchor each cite at the card's creating commit;
[second-citation-repair-pass-moves-correct-cites-onto-unrelated-code](../second-citation-repair-pass-moves-correct-cites-onto-unrelated-code/)
measured that instruction moving 165 correct cites of 850 onto unrelated code
on the second pass. Every other instance in the table is a claim a reader may
be misled by; this one is an instruction an agent runs, so its rot mutates the
tree instead of merely describing it wrongly. The blast radius argues for
ranking, not for a new option: instruction-shaped prose ships in all five
plugin payloads and is followed literally.

Three datums for the scope decision. First, it recurs the thirteenth's lesson
one level deeper — the false claim ("anchoring at the creating commit is what
makes the check independent of any earlier repair pass") was itself written by
the *previous* instance's repair of that same recipe
([refine-deck-citation-check-cannot-detect-line-drift-in-a-growing-file](../refine-deck-citation-check-cannot-detect-line-drift-in-a-growing-file/),
closed 2026-08-10), so a repaired surface is no more covered than a guarded
one. Second, it is guardable, but by neither option as written: the rule is not
derivable from the tree (Option A) and not a restatement to pin against a twin
(Option B) — the guard parses the rule out of the skill body and *runs* it
against a synthetic fixture, which is a third technique the decision should
name. Third, its rot needed two hygiene passes to become visible at all, which
puts a lower bound on how long an instruction-shaped defect can sit green: the
sweep interval of whatever process executes it.

The twenty-third is the second instance of that same executed-rather-than-read
class, and it settles the "third technique" from hypothesis into precedent. The
aggregation-epic recipe in `advance-card/reference.md` stated an encoding
(`child.advances: [epic]`) and then gave a verb form that builds its inverse,
so both halves read as correct English and no derivation over the tree could
disagree with either
([shipped-epic-recipe-builds-the-backwards-edge-its-own-next-bullet-forbids](../shipped-epic-recipe-builds-the-backwards-edge-its-own-next-bullet-forbids/),
closed 2026-09-21). Its guard parses the example and the claim out of the skill
body and runs the example against a scratch deck — the same technique the
fourteenth described, now with two independent implementations
(`tests/test_refine_deck_citation_anchor.py`,
`tests/test_skill_advance_example_direction.py`). Two datums follow. The
technique generalizes across unrelated recipes rather than fitting one, so
naming it in the decision costs no new invention. And both instances shipped
identically to all six skill trees before anyone read them closely, so the unit
that needs sweeping is the *template*, not the surface count: one uncovered
instruction in `goc/templates/skills/` is six consumer-visible defects.

The twenty-fourth is the third instance of the executed class and the first on
a human-facing page rather than a skill body. `goc.md`'s vendored → plugin
switch told the reader to hand-delete `.claude/skills/`, which took the repo's
own skills with it and was undone by the next `goc upgrade`, because the recipe
never touched the `skills_source` pin
([cli-reference-plugin-switch-recipe-deletes-user-skills-and-the-next-upgrade-reverts-it](../cli-reference-plugin-switch-recipe-deletes-user-skills-and-the-next-upgrade-reverts-it/),
closed 2026-10-02). Its guard (`tests/test_plugin_switch_recipe.py`) reads the
numbered steps out of the page, runs them against a scratch install, and runs
the page's two warnings both ways, so it fails when either the doc or the engine
moves. Grepping for the same claim turned up a second copy in an engine string:
`goc validate`'s double-fire remedy said to remove `.claude/hooks/`, which
leaves the settings registrations pointing at deleted scripts. That is Option
B's claim-keyed sweep, applied by hand, finding a copy no doc-surface sweep
would have reached.

The twenty-fifth is the first instance where a guard protected the false claim.
`test_claude_skill_count_matches_payload` is cited below as a model guard because
it derives its count from `claude-plugin/skills/`. Its regex also required the
words beside the count, "(same as `goc install --agents claude`)", verbatim. That
clause had been false since 2026-05-07, when the plugin became the Claude
default, and the guard that pinned it was written on 2026-07-26. Correcting the
page would have turned CI red
([install-docs-still-describe-the-pre-plugin-install-model-and-a-removed-no-harness-flag](../install-docs-still-describe-the-pre-plugin-install-model-and-a-removed-no-harness-flag/),
closed 2026-10-03).

This is the thirteenth instance's lesson in a stronger form. There, a guard missed
the other claims in its sentence; here, it required one of them. That gives the
decision a cheap rule: **a guard's pattern should contain only the value it
derives.** Any other literal text in the pattern is a claim nobody checks, and the
guard turns its correction into a CI failure. The repair kept only the count in
the regex and checked the clause by running it. The instance also extends the
run-it technique from recipes to descriptions. "Flag X writes Y" is guardable by
installing with X, and the new guard does that for every harness bullet. Its
flag check is the claim-keyed sweep Option B describes, applied to one claim
shape: every `goc install` / `goc upgrade` flag named in any doc or shipped
template must appear in that verb's `--help` usage. It sweeps every one of them
with no false positives. The removed `--no-harness` had survived five months in
`ABOUT.md` because the card that removed it listed which docs to update, and
`ABOUT.md` was not on the list.

The twenty-sixth is the first whose false claim was faithful to its source.
`DECK_LOCATION.md`'s claim table said a claim race is settled last-writer-wins
"per the recorded decision" on
[design-claim-protocol-with-branch-and-author-metadata](../design-claim-protocol-with-branch-and-author-metadata/).
The decision does say that, but the same card's DoD shipped the reverse: a
stale claimer whose rebase conflicts is refused, so the first claim stays. The
row also presented a push that only the opt-in `workflow.claim_push` makes as
the default
([deck-location-doc-says-claims-push-by-default-and-last-writer-wins](../deck-location-doc-says-claims-push-by-default-and-last-writer-wins/),
closed 2026-10-04). Two datums. A recorded decision is prose like any other,
and a page that cites one inherits its errors, so the derivation has to reach
the implementation: the guard (`tests/test_deck_location_claim_rows.py`) runs
the protocol against scratch remotes instead of reading the decision. And the
fixed row documents a known, decision-gated defect (an identical racing claim
reports success), so the guard runs every check both ways and fails when an
observation flips. The card that closes that hole cannot leave the page
describing it.

The twenty-seventh came out of the same session. Grepping the claim rather
than the file found the same reassurance, that git's merge handles a claim
race, in `ABOUT.md` and in the shipped deck skill
([deck-skill-promises-git-merge-settles-claim-races-the-default-config-never-detects](../deck-skill-promises-git-merge-settles-claim-races-the-default-config-never-detects/),
closed 2026-10-04). That is Option B's claim-keyed sweep applied by hand once
more, and it reached copies a guard on `DECK_LOCATION.md` alone never would. The
repair made the sweep mechanical for this one claim: its guard
(`tests/test_claim_race_reassurance.py`) reads every tracked file outside the
deck and the tests, mirrors and plugin payloads included, while a scratch-remote
claim shows the default does not push. It also hit a constraint a page-local
guard never meets. The fix wanted to point at `DECK_LOCATION.md` rather than
restate it, as the ninth instance's lesson prescribes, but that page does not
ship, so a shipped skill naming it by filename would dangle in every consuming
repo. The pointer is an absolute URL. Any scope this card settles on should say
how a shipped surface cites a repo-only document.

The twenty-eighth came out of the twenty-seventh's closure, from the same skill
body
([shipped-skills-still-point-at-the-deck-script-and-schema-file-goc-replaced](../shipped-skills-still-point-at-the-deck-script-and-schema-file-goc-replaced/),
closed 2026-10-14). The deck skill's layout block listed a `SCHEMA.md` and a
`deck.py` inside the deck, and refine-deck scheduled a new tag as "a SCHEMA.md
PR": pre-package residue that two earlier repairs removed from the engine
docstring and the installed project README without reaching these copies. A
derive-from-tree guard was cheap here, because a fresh `goc install` is the
ground truth for which files a consumer has, and the repair took it alongside a
name ban: the ban covers the two retired names in every shipped template tree,
while the layout block's third phantom entry, a deck-root `README.md`, carries
a name legal for every card, so only comparing the block against a real
install catches it.

The thirtieth repeats the thirteenth's lesson in the same file.
[agents-md-says-goc-validate-checks-hook-entries-in-claude-settings](../agents-md-says-goc-validate-checks-hook-entries-in-claude-settings/)
found `AGENTS.md` telling contributors that `goc validate` enforces parity for
the goc-owned hook entries in `.claude/settings.json`. No validate step reads
those entries for parity, so a dropped or repointed registration passes. The
clause was written on 2026-07-26 (`8a89f791`) by the repair of
[agents-md-mislabels-claude-settings-json-as-user-owned-permission-list](../agents-md-mislabels-claude-settings-json-as-user-owned-permission-list/),
in the parenthetical that repair added. The guard written the same day pinned
the two names in that parenthetical, `GOC_CLAUDE_HOOKS` and `goc/install.py`,
but not the clause beside them. Two datums. First, the repair's own body called
it an instance of this card, but it never got the edge. It is linked now as the
thirty-first, so `advanced_by`, the count this card calls authoritative, was
opt-in too and was missing an instance. Second, the new guard
(`tests/test_claude_settings_hook_edit_claims.py`) makes the hand edit in a
scratch install and checks both ways every clause the rewritten sentence states.
For which files `goc validate` covers, the sentence points at the registry list
earlier in `AGENTS.md` instead of restating it.

## What's structurally wrong

The guard technique is sound and, at its best, self-maintaining: the good guards
**derive** the expected value from the tree rather than restating it.
`test_all_engine_verbs_listed_in_architecture_section` reads the verb set off the
live argparse parser; `test_claude_skill_count_matches_payload` counts
`claude-plugin/skills/` directories. A guard written that way cannot go stale — it
fails the build the moment tree and prose disagree.

But coverage is **opt-in per claim**. A doc surface can restate any number of
tree-derived facts and carry zero guards, and nothing reports that. The failure
mode is not "a guard broke"; it is "no guard was ever written, and the claim
quietly stopped being true." The most recent instance is the clearest
illustration: `goc.md`'s plugin sections carried **seven** simultaneously-false
claims, the oldest untrue since 2026-05-07, on a file linked from `README.md`,
`ABOUT.md`, `CONTRIBUTING.md` and the website. CI was green the whole time.

The claim shapes that rot are enumerable, which is what makes this tractable:

- **Bare counts in prose** — "11 GoC skills", "13 GoC skills", "Three lifecycle
  hooks", "16 deck skills". Each is a cardinality the tree already knows.
- **Enumerations of a set the tree defines** — hook event lists, verb lists,
  skill lists, template→destination tables.
- **Architecture assertions** — "are symlinks", "shells to the `goc` CLI",
  "requires X first". Each is checkable against a file mode, a wrapper script, or
  a manifest.
- **Forward-looking promises** — "A future release will fix … to use
  `${CLAUDE_SKILL_DIR}`". These have no expiry and no owner; that string appeared
  nowhere in the tree, and the promise outlived the actual fix by months.
- **`file.py:NNN` citations** in prose and docstrings — already the subject of
  `DocstringCitationAccuracyTest`, which fixed one instance by banning the shape.

## Why it matters

Doc drift here is not cosmetic, for two reasons specific to GoC:

1. **The docs are the agent's instructions.** `AGENTS.md` and the skill bodies are
   read cold by autonomous agents every session. A stale claim is not a misleading
   paragraph a human skims past — it is a wrong premise an agent acts on. The
   symlink claim in the last instance told contributors that editing
   `claude-plugin/skills/` edits the template; acting on it loses the edit
   silently at the next `sync-plugin-assets` run.
2. **The repo dogfoods itself, so the surface is doubled.** Every claim about the
   payload layout has a consumer copy and a template copy, and `goc.md` describes
   both. The surfaces needing guards outnumber the ones anybody remembers to check.

Same shape as
[draft-gating-is-opt-in-per-surface-and-new-verbs-keep-missing-it](../draft-gating-is-opt-in-per-surface-and-new-verbs-keep-missing-it/)
and
[query-flag-validation-is-opt-in-per-flag-and-new-flags-keep-missing-it](../query-flag-validation-is-opt-in-per-flag-and-new-flags-keep-missing-it/)
— an opt-in guard mechanism where the opt-in step is what keeps getting skipped.
Whatever mechanism those two land on may generalize here; they should be decided
together, or at least in a consistent direction.

Adjacent but distinct: the "X reimplements Y and keeps drifting" family
(e.g. [yaml-lite-quote-scanners-reimplement-the-same-state-machine-and-keep-drifting](../yaml-lite-quote-scanners-reimplement-the-same-state-machine-and-keep-drifting/))
is *code* duplicating *code*. This card is *prose* restating *tree state* — a
different axis, and one no existing card covers. The ninth instance adds a third
axis to this card's scope: *prose* restating *prose*, where the owning document
is itself guidance rather than code. Same root cause (no guard binds the copy to
its source), but the only two answers that work on it are "point instead of
restate" and a claim-keyed grep — not a derive-from-tree test.
[derive-openclaw-manifest-skills-array-from-ported-skill-dirs](../derive-openclaw-manifest-skills-array-from-ported-skill-dirs/)
is the single-surface version of the same instinct (a manifest hardcoding a list
the tree knows); it should probably fold into whatever this card decides.

## Decision required

The diagnosis is not in question — six instances document it. What needs a human
pick is **how much machinery to build**. The options trade real coverage against
real maintenance cost, and are not mutually exclusive; the decision is which to
adopt and in what order.

**Option A — sweep once, guard what's found, accept reactive from then on.**
One pass over `AGENTS.md`, `goc.md`, `README.md`, `ABOUT.md`, `CONTRIBUTING.md`,
`DECK_LOCATION.md`, `PERSONAS.md`, `site/`, the three plugin `README.md`s and the
skill bodies; add derive-from-tree guards for every count, enumeration and
architecture assertion found. Bounded and immediately valuable, but the class
stays opt-in — instance seven arrives eventually.

**Option B — a shape-level lint: no bare cardinalities in prose docs.**
A test that flags `\*\*\d+ (GoC )?skills\*\*`-style patterns in tracked docs
unless the number is covered by a derive-from-tree assertion. Catches the whole
class rather than known members. Risk: defining "covered" is fiddly, and false
positives on legitimate prose numbers ("Python 3.10+", "the 0.0.x line") need an
opt-out that itself becomes a maintenance surface.

**Option C — generate the volatile bullets instead of guarding them.**
Templating: `goc.md` gets placeholders that the Pages build (or a pre-commit step)
fills from the tree, the way `scripts/release_rewrite_versions.py` already
rewrites version literals. Removes the drift class outright rather than detecting
it. Cost: `goc.md` stops being a plain readable file in the repo, which cuts
against it being the human-facing CLI reference — and the release-rewrite
precedent shows how much anchoring care surgical rewrites need.

**Option D — a promise-expiry guard only, and document the rest as convention.**
Narrow: ban forward-looking "a future release will…" claims unless they cite a
card slug, so the promise has an owner and shows up in the deck. Cheapest, and it
targets the worst subclass (an unowned promise never expires), but leaves counts
and architecture assertions reactive.

Factors a human should weigh: whether `goc.md` staying a plain file is worth more
than eliminating the drift class (rules Option C in or out); whether this should
move in step with the two sibling `opt-in-per-X` cards; and whether Option B's
guard-maintenance cost is acceptable for a repo whose docs change on most
releases.

Once recorded, replace the DoD with criteria matching the chosen option.
