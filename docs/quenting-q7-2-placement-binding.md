# Q7.2 — Logical-to-Physical Placement Integration

Status: Verified — PR #240 merged as `52f4164e77a18715a0240310f65510ca5c2102cd`  
Scope: explicit mapping from Q7.1 logical component references to existing technology-neutral parametric layout objects.

## Public API

- `NetlistLayoutBinding(component_reference, geometry_kind, geometry_identifier)`: caller-declared mapping to one existing `qubit` or `coupler` object in `QuantumChipLayout`.
- `validate_netlist_placement(netlist, layout, bindings)`: validates logical netlist structure, complete component coverage, unique component/object assignments, geometry references and the existing layout's generic bounds/spacing checks.
- `NetlistPlacementIssue` and `NetlistPlacementReport`: deterministic issues and resolved placement evidence.

## Mapping rules

Every logical component must be mapped exactly once. A geometry object may be assigned to at most one logical component. The caller explicitly selects the geometry kind; the library does not infer that a component named or typed "qubit", "coupler", "resonator" or otherwise must map to a particular geometry object. Extra unused layout objects are allowed and reported as warnings.

Resolved evidence includes the logical reference, geometry type and identifier, and the declared geometry values. Invalid netlist structure and any generic layout geometry violations block acceptance.

## Validation boundary

The mapping reuses existing `QuantumChipLayout` qubit/coupler objects. Its checks are still technology-neutral geometric checks (bounds and minimum qubit spacing). It does not add arbitrary device shapes, PDK layer assignment, routing geometry, electrical rules, design-rule decks, DRC/LVS, mask generation or manufacturing readiness.

## Tests

`tests/test_quenting_q7_2_netlist_placement.py` covers complete explicit mappings, missing/unknown components, unknown geometry, duplicate component/object assignments, propagated layout violations, invalid logical connectivity, deterministic reports and fail-closed API validation.

## Next increment

Q7.3 — versioned PDK import contract and technology-layer metadata. No PDK is selected or loaded by this increment.


## Acceptance evidence

- PR CI [#47805965189](https://github.com/purple-idiot/purpleidiot/actions/runs/47805965189) passed all ten jobs.
- Post-merge main CI [#47806190987](https://github.com/purple-idiot/purpleidiot/actions/runs/47806190987) passed all ten jobs across Python 3.9–3.13 and MPS optional extras.
- Quenting tracker deployment [#47806191102](https://github.com/purple-idiot/purpleidiot/actions/runs/47806191102) succeeded.
