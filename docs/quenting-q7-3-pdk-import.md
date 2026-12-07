# Q7.3 — Versioned PDK Import Contract and Technology-Layer Metadata

Status: Verified — PR #242 merged as `082fc0c09f1ab9fdd213b05a182b2f6b1999df60`  
Scope: import and validate a caller-supplied PDK manifest and its technology-layer map.

## Public API

- PDK_MANIFEST_SCHEMA_VERSION: strict manifest schema version.
- TechnologyLayer(name, layer_number, datatype, purpose, description, metadata): one declared technology-layer mapping.
- PDKManifest(pdk_id, revision, units, layers, source_provenance, foundry, metadata): caller-supplied PDK identity and layer catalogue.
- PDKManifest.from_dict(), as_dict(), canonical_json(), digest(): strict schema import and deterministic SHA-256 identity.
- validate_pdk_manifest(manifest): validates non-empty layer maps, unique names and unique layer-number/datatype pairs.
- import_pdk_manifest(document): imports a strict mapping or JSON string and returns the manifest plus a validation report.
- PDKImportIssue, PDKImportReport, PDKImportResult: structured validation and import evidence.

## Contract

The manifest requires an explicit PDK identifier, revision, unit (nm, um or mm), non-empty source-provenance description and layer catalogue. Each layer has a non-negative integer layer number/datatype, unique name, explicit purpose and optional JSON-compatible metadata. Numeric layer/datatype pairs must be unique. Layer order is canonicalized for stable serialization and digest.

All PDK identity and source-provenance fields are caller-declared. The import does not fetch or authenticate an external foundry source. No default layer map, unit conversion, electrical meaning or manufacturing process is inferred.

## Validation boundary

Q7.3 imports descriptive PDK/layer metadata only. It does not load rule decks, evaluate design rules, establish electrical limits, map geometry, execute DRC/LVS, emit GDSII/OASIS or provide foundry sign-off.

## Tests

tests/test_quenting_q7_3_pdk_import.py covers valid import, strict JSON/schema round-trip, deterministic layer ordering/digest, duplicate layer names and numeric mappings, empty maps, invalid units/numeric values/metadata, missing/unknown fields and malformed JSON.

## Next increment

Q7.4 — explicit design-rule metadata and provenance. Imported layer metadata remains separate from rule-deck execution and sign-off.


## Acceptance evidence

- PR CI [#47807362503](https://github.com/purple-idiot/purpleidiot/actions/runs/47807362503) passed all ten jobs.
- Post-merge main CI [#47807599151](https://github.com/purple-idiot/purpleidiot/actions/runs/47807599151) passed all ten jobs across Python 3.9–3.13 and MPS optional extras.
- Quenting tracker deployment [#47807599056](https://github.com/purple-idiot/purpleidiot/actions/runs/47807599056) succeeded.
