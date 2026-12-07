---
title: attest-passes-cards-that-validate-rejects-though-docs-promise-a-schema-check
summary: "The card-schema and finish-card skills list schema validity among the GoC-wide (layer-3) closure checks that goc attest records, but no derived check by that name exists and the shipped config lists only the other three. goc attest therefore prints Attestation OK. and goc done closes a card that goc validate rejects. UNVERIFIED: re-run by the filing pass in a scratch deck; no reproduce.py yet."
status: active
stage: null
contribution: high
created: "2026-12-07T00:57:06Z"
closed_at: null
human_gate: none
advances:
  - doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them
advanced_by: []
tags: [bug, documentation, api-contract, unverified]
definition_of_done: |
  - [ ] TDD: reproduce.py installs the shipped `config.yaml` in a scratch deck, attests a card that `goc validate` rejects (an unknown tag, DoD ticked, closure entry written) and shows `Attestation OK.` with exit 0 beside `goc validate` exit 1. It exits 1 before the fix (drop `unverified` then), or the recipe disproves it and the card flips to `disproved`.
  - [ ] TDD: after the fix, `goc attest` on that card fails a check that names the schema error, and `goc attest` on a schema-valid card still passes.
  - [ ] MECHANICAL: the shipped `goc/templates/game_of_cards/config.yaml` and the card-schema / finish-card reference text name the same layer-3 checks the engine implements.
  - [ ] MECHANICAL: this card's row in the instance list of `doc-accuracy-guards-are-opt-in-per-claim-and-new-doc-facts-keep-missing-them` names the guard test and the closure date.
  - [ ] PROCESS: `uv run python -m unittest discover -s tests` and `uv run goc validate` pass.
worker: {who: "claude[bot]", where: main}
---

# goc attest passes cards goc validate rejects, though the docs promise a schema check

## Location

- `goc/engine.py:6832-6875` — `_run_derived_check` knows three names
  (`advanced-by-closed`, `dod-100-percent`, `log-md-closure-entry`). Any
  other name hits `return False, f"unknown derived check '{name}'"`.
- `goc/templates/game_of_cards/config.yaml:12-18` — the shipped
  `layer_3_goc_dod` lists exactly those three.
- Contract text: `goc/templates/skills/card-schema/reference.md:177-179`,
  `goc/templates/skills/finish-card/reference.md:24-30`.

## Hypothesis (verbatim quote)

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

Three of the four GoC-wide rules exist as derived checks and ship in the
default config. The fourth, schema validity, exists nowhere in attest. A
fresh install's `goc attest` never checks the closing card's frontmatter
against `validate_card`. `goc done` does not either: it checks the DoD, the
gate, a draft's summary and a missing `created`, but not tags or the other
schema rules. So a
card `goc validate` rejects closes cleanly, and its Closure verification
block in `log.md` says nothing about schema validity.

Adding the documented name to the config does not help:
`- {name: schema-validates, kind: derived}` fails with
`unknown derived check 'schema-validates'`.

## Why it matters

The attestation block exists so a reader months later sees *exactly* what
was verified at closure (`card-schema/reference.md:180-183`). For schema
validity, the docs say it was verified when it was not. `goc validate` runs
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
The prose enumerates checks whose ground truth is one engine function, and
nothing compares the two.

Related, not a duplicate:
[attest-treats-dangling-advanced-by-refs-as-closed](../attest-treats-dangling-advanced-by-refs-as-closed/)
(decision-gated) asks the narrower question of dangling `advanced_by` refs
inside one check. Its Option B, attest calling the validator first, sits in
the same fix space. Whichever lands first should say whether it covers the
other.

## Fix direction

The docs are the target. Add a `schema-validates` derived check that runs
`validate_card` on the closing card (the per-card errors only, not deck-wide
edge checks). Add it to the shipped `layer_3_goc_dod` and to this repo's
`.game-of-cards/config.yaml`. Keep the reference text's list and the
engine's set in one place, or pinned by a test, so they cannot drift again.

## Why deferred (unverified)

Surfaced by this audit round's general-purpose hunter agent, which ran it in
a scratch deck. The filing pass re-read the cited code and re-ran the core
scenario: a `goc new` card with `tags: [not-a-canonical-tag]`, its DoD
ticked and a `## <ts> — Closure` heading in `log.md`, attested under a copy
of the shipped config. It printed `Attestation OK.` (exit 0), and
`goc validate` printed `ERROR: schema-broken-card: tags: unknown tag
'not-a-canonical-tag' …` (exit 1). There was no budget for a committed
reproduce.py this round. The round's reproduce.py budget went to
[claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed](../claim-push-ignores-the-tracking-branch-so-racing-claims-on-per-agent-branches-both-succeed/).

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
