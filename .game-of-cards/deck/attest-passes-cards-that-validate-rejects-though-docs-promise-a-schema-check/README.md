---
title: attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check
summary: "The card-schema and finish-card skills listed schema validity among the GoC-wide (layer-3) closure checks that goc attest records, but no derived check by that name existed and the shipped config listed only the other three, so goc attest printed Attestation OK. and goc done closed a card that goc validate rejects. Fixed: a schema-validates derived check runs validate_card on the closing card and ships first in layer_3_goc_dod; the derived checks are now one name-to-function mapping, and a guard test holds the shipped config and every skill passage that enumerates layer 3 to it."
status: done
stage: null
contribution: high
created: "2026-12-07T00:57:06Z"
closed_at: "2026-12-07T04:36:48Z"
human_gate: none
advances:
  - doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them
advanced_by: []
tags: [bug, documentation, api-contract]
definition_of_done: |
  - [x] TDD: reproduce.py installs the shipped `config.yaml` in a scratch deck, attests a card that `goc validate` rejects (an unknown tag, DoD ticked, closure entry written) and shows `Attestation OK.` with exit 0 beside `goc validate` exit 1. It exits 1 before the fix (drop `unverified` then), or the recipe disproves it and the card flips to `disproved`.
  - [x] TDD: after the fix, `goc attest` on that card fails a check that names the schema error, and `goc attest` on a schema-valid card still passes.
  - [x] MECHANICAL: the shipped `goc/templates/game_of_cards/config.yaml` and the card-schema / finish-card reference text name the same layer-3 checks the engine implements.
  - [x] MECHANICAL: this card's row in the instance list of `doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them` names the guard test and the closure date.
  - [x] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass.
worker: {who: "claude[bot]", where: main}
---

# goc attest passes cards goc validate rejects, though the docs promise a schema check

## Location

As filed, against `d63ee4e1` (the fix moved every line below; see
Resolution for the current sites):

- `goc/engine.py:6832-6875` — `_run_derived_check` knew three names
  (`advanced-by-closed`, `dod-100-percent`, `log-md-closure-entry`). Any
  other name hit `return False, f"unknown derived check '{name}'"`.
- `goc/templates/game_of_cards/config.yaml:12-18` — the shipped
  `layer_3_goc_dod` listed exactly those three.
- Contract text: `goc/templates/skills/card-schema/reference.md:177-179`,
  `goc/templates/skills/finish-card/reference.md:24-30`.

## Hypothesis (verbatim quote, pre-fix)

`card-schema/reference.md:177-179`:

```
audits / no-debug / doc-consistency. Layer 3 covers schema-validates
/ advanced_by-closed / log.md-has-closure-entry / DoD-100%.
```

`finish-card/reference.md:25-28`:

```
Why attest (Step 5) exists: implicit DoD layers — project-wide rules
("tests pass, ruff green, audit pass") and GoC-wide rules ("schema
valid, advanced_by closed, log.md has closure entry, DoD 100%") — are
the *meta*-contract applying to every closure regardless of what the
```

Three of the four GoC-wide rules existed as derived checks and shipped in
the default config. The fourth, schema validity, existed nowhere in attest. A
fresh install's `goc attest` never checked the closing card's frontmatter
against `validate_card`. `goc done` does not either: it checks the DoD, the
gate, a draft's summary and a missing `created`, but not tags or the other
schema rules. So a card `goc validate` rejects closed cleanly, and its
Closure verification block in `log.md` said nothing about schema validity.

Adding the documented name to the config did not help:
`- {name: schema-validates, kind: derived}` failed with
`unknown derived check 'schema-validates'`.

## Why it matters

The attestation block exists so a reader months later sees *exactly* what
was verified at closure (card-schema `reference.md` § DoD layers). For schema
validity, the docs said it was verified when it was not. `goc validate` runs
in this repo's pre-commit hook and CI, so here the gap surfaces one step
later. A consumer without that hook gets a closed, attested card that fails
`goc validate`, and later deck views or verbs can trip over it.

History: the shipped `layer_3_goc_dod` was empty until
[default-config-omits-goc-closure-checks](../default-config-omits-goc-closure-checks/)
filled in the three checks the engine had (commit `9241075d`). The fourth
documented rule was the sibling that fix did not reach. The closed
[finish-card-records-implicit-dod-attestation](../finish-card-records-implicit-dod-attestation/)
listed "schema validates" in its layer-3 inventory.

Instance of the doc-accuracy family, as its forty-third instance:
[doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them](../doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them/).
The prose enumerated checks whose ground truth is one engine function, and
nothing compared the two — now `tests/test_layer_3_closure_check_names.py`
does (see Resolution).

Related, not a duplicate:
[attest-treats-dangling-advanced-by-refs-as-closed](../attest-treats-dangling-advanced-by-refs-as-closed/)
(decision-gated) asks the narrower question of dangling `advanced_by` refs
inside one check. Its Option B, attest calling the validator first, sits in
the same fix space. This card landed first; Resolution says what it covers.

## Resolution

- **The check.** `goc/engine.py` `_check_schema_validates` runs
  `validate_card` — the per-card rules `goc validate` applies, with
  project-local tags merged — on the closing card and fails naming up to
  three errors (`1 schema error: tags: unknown tag '…'`). Deck-wide passes
  (half-edges, cycles, `supersedes` targets) stay with `goc validate`, as
  the fix direction asked. A crash inside `validate_card` (a nested list in
  `tags` still raises `TypeError`, see the decision-gated
  `goc-validate-crashes-with-typeerror-on-non-string-element-in-*` cards) is
  recorded as a failed check instead of ending attest on a traceback before
  it writes its block — without that, the new check would have turned such a
  card's clean pass into a crash.
- **One set.** The four derived checks are now functions behind one
  mapping, `engine.DERIVED_CHECKS`, which `_run_derived_check` dispatches
  through (signature unchanged for the deck reproducers that call it).
- **Config.** `schema-validates` ships first in the template's
  `layer_3_goc_dod` and in this repo's `.game-of-cards/config.yaml`. An
  existing consumer config is preserved by `goc upgrade` (an evolving file),
  so it gains the check through `Skill(upgrade)`'s merge; the card-schema
  reference now says so.
- **Docs.** card-schema `reference.md` § DoD layers, finish-card
  `reference.md` (why attest exists; the derived-checks bullet) and
  finish-card `SKILL.md` Step 5 name the four checks by their config names.
- **Guard.** `tests/test_layer_3_closure_check_names.py` holds the shipped
  config (names, order, `kind: derived`) and each of those four passages to
  `DERIVED_CHECKS`; `PreFixTextFiresTest` shows it fires on the verbatim
  pre-fix texts, a passage one name short, a passage naming a check the
  engine lacks, and a reworded passage whose anchor no longer matches.
  Behaviour: `tests/test_attest_schema_validates.py`.

Overlap with
[attest-treats-dangling-advanced-by-refs-as-closed](../attest-treats-dangling-advanced-by-refs-as-closed/):
under a config listing `schema-validates`, a card whose `advanced_by` names
a missing card now fails attestation
(`advanced_by: references unknown title '…'`), but `advanced-by-closed`
still reports `all N closed` for it. That card's message defect, and decks
whose config predates the check, stay open there; its log records this.

## Verification

`reproduce.py` packages the falsification recipe below: the shipped config,
a card with `tags: [not-a-canonical-tag]`, its DoD ticked and a closure
entry, run through the real CLI. Before the fix it exited 1 — `goc attest`
exit 0 with `Attestation OK.` beside `goc validate` exit 1 naming the tag.
After it, it exits 0: attest exits 2 on
`[ ] schema-validates — 1 schema error: tags: unknown tag 'not-a-canonical-tag' — …`.
Step 5's `unknown derived check 'schema-validates'` held before the fix too.

## Falsification recipe

1. A scratch git repo with `.game-of-cards/deck/`. Copy
   `goc/templates/game_of_cards/config.yaml` to `.game-of-cards/config.yaml`.
2. `goc new probe-card --gate none --summary "…" --no-commit`. Set
   `tags: [not-a-canonical-tag]`, tick the DoD, drop `draft: true`, replace
   the body placeholder, and append a `## 2026-12-07T00:00:00Z — Closure`
   heading to `log.md`.
3. `goc attest probe-card --non-interactive`: exit 0 and `Attestation OK.`
   confirm the hypothesis. Any failing check refutes it.
4. `goc validate`: exit 1 naming the tag confirms that the attested card is
   schema-invalid.
5. Add `- {name: schema-validates, kind: derived}` to `layer_3_goc_dod`
   and re-attest. `unknown derived check 'schema-validates'` confirms that
   the documented name is not implemented.
