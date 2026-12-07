# Q7.4 — Design-Rule Metadata and Provenance

Status: Verified — PR #244 merged as `edad9ee1bcb490207c90ff39ba481acc7a724091`  
Scope: versioned, provenance-aware declarations of design rules bound to an exact Q7.3 PDK manifest.

## Public API

- DESIGN_RULE_SCHEMA_VERSION: strict design-rule deck schema version.
- DesignRule(rule_id, rule_type, value, unit, scope, layers, severity, description, source_reference, metadata): one explicit numeric rule declaration.
- DesignRuleDeck(deck_id, revision, pdk_id, pdk_revision, pdk_manifest_digest, source_provenance, rules, metadata): a rule metadata bundle tied to one PDK manifest digest.
- DesignRuleDeck.from_dict(), as_dict(), canonical_json(), digest(): strict import and deterministic SHA-256 identity.
- validate_design_rule_deck(deck, pdk_manifest=None): checks rule IDs, deck completeness, exact PDK manifest digest/identity and layer references when a PDK manifest is supplied.
- DesignRuleIssue and DesignRuleValidationReport: structured validation evidence.

## Contract

Each rule declares a positive finite numeric value, explicit unit, rule type, scope (global/layer/layer_pair), severity and source reference. Layer-scoped rules name the referenced technology layers. The deck records the PDK identifier, revision and SHA-256 digest of the exact Q7.3 manifest. Duplicate rule IDs, unknown PDK layers and mismatched PDK identity/digest fail validation. Rule order is canonicalized for stable serialization.

Rule values, units, severities and source references are caller-declared metadata. The schema does not interpret unit conversions, derive rule values or authenticate the source document.

## Validation boundary

Q7.4 stores and validates declarations only. It does not evaluate layout geometry, run DRC/LVS, implement electrical checks, read a foundry rule deck, generate masks or claim foundry sign-off. Q7.5 will define provider-neutral DRC/LVS execution adapter contracts.

## Tests

tests/test_quenting_q7_4_design_rules.py covers valid PDK binding, strict schema round-trip, deterministic rule ordering/digest, duplicate rule IDs, unknown layers, PDK digest mismatch, missing PDK warnings, empty decks and invalid values/units/scopes/severity/provenance.

## Next increment

Q7.5 — provider-neutral DRC/LVS adapter contracts and reproducible reports. A metadata pass is not a DRC/LVS pass.


## Acceptance evidence

- PR CI [#47808848493](https://github.com/purple-idiot/purpleidiot/actions/runs/47808848493) passed all ten jobs.
- Post-merge main CI [#47809092296](https://github.com/purple-idiot/purpleidiot/actions/runs/47809092296) passed all ten jobs across Python 3.9–3.13 and MPS optional extras.
- Quenting tracker deployment [#47809092174](https://github.com/purple-idiot/purpleidiot/actions/runs/47809092174) succeeded.
