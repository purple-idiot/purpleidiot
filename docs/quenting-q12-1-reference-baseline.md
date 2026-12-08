# Q12.1 — Reference Platform and Design Baseline

## Decision

The approved Q12.1 reference case is a **provider-neutral two-qubit superconducting (transmon-family) software reference design**. This is an explicit reference-case choice, not a default for Quenting projects or a claim that this is the best physical platform.

The baseline uses synthetic engineering parameters only to exercise the existing platform schema, logical netlist and parametric-layout contracts.

## Explicit selection and exclusions

| Item | Q12.1 decision |
|---|---|
| Platform family | superconducting |
| Reference design | two logical qubits, q0 and q1 |
| Connectivity | one declared edge, q0–q1 |
| Logical design | two qubit instances and one coupler instance |
| Layout | technology-neutral circular qubit footprints and straight coupler centerline |
| Parameter evidence | synthetic |
| QPU vendor | unselected |
| Foundry | unselected |
| PDK | unselected |
| Instrument | unselected |
| DRC/LVS engine | unselected; no execution claimed |

No vendor-specific calibration, foundry process, PDK layer map, instrument profile, or chip geometry rule is inferred.

## Synthetic parameter fixture

| Parameter | Value | Unit |
|---|---:|---|
| EJ | 20.0 | GHz |
| EC | 0.3 | GHz |
| Resonator frequency | 6.0 | GHz |
| Coupling | 12.0 | MHz |
| T1 | 100.0 | µs |
| T2 | 80.0 | µs |

These are synthetic test inputs, not published device specifications, measured or calibrated values, or performance targets.

## Baseline structure

- Stable design ID and revision.
- Explicit platform ID and validated platform parameter schema.
- Explicit units for every numeric platform parameter.
- Two-qubit connectivity and a versioned technology-neutral logical netlist.
- Parametric layout with declared micrometre units, outline, qubit placements and coupler.
- Toolchain identity and supported Python range.
- Explicit design constraints bound to the layout dimensions and units.
- Workflow-stage inventory distinguishing available software checks, planned integration, and blocked physical/lab stages. Physical verification cannot be marked available without explicit PDK and DRC/LVS-engine selection; lab characterization cannot be marked available without an instrument selection.
- Explicit status for vendor, foundry, PDK and instrument dependencies.
- Synthetic evidence classification.
- Canonical JSON and SHA-256 baseline digest.

The new `ReferenceDesignBaseline` API validates these records without discovering or contacting external services. Its report checks platform schema, parameter-unit coverage, explicit constraints, workflow-stage declarations, dependency declarations, logical netlist, qubit/layout consistency, and connectivity/layout consistency.

## Acceptance criteria

1. Platform is explicitly named and supported; there is no implicit fallback.
2. Platform parameters satisfy the selected platform schema.
3. Numeric parameter units cover exactly the numeric fields.
4. Netlist passes existing logical-reference validation.
5. Layout passes existing generic geometry checks.
6. Layout qubit IDs and coupler edges agree with the declared device.
7. Vendor, foundry, PDK and instrument status are each explicitly recorded.
8. Q12.1 fixture evidence is classified synthetic.
9. Canonical serialization and digest are deterministic.
10. Report scope is software baseline validation only.

## API example

```python
from idiot.quenting import ReferenceDesignBaseline, validate_reference_design_baseline

baseline = ReferenceDesignBaseline(
    design_id="quenting-reference-two-qubit",
    revision="r1",
    platform_id="superconducting",
    qubit_count=2,
    connectivity=((0, 1),),
    platform_parameters={
        "ej_ghz": 20.0, "ec_ghz": 0.3,
        "resonator_frequency_ghz": 6.0, "coupling_mhz": 12.0,
        "t1_us": 100.0, "t2_us": 80.0,
    },
    parameter_units={
        "ej_ghz": "GHz", "ec_ghz": "GHz",
        "resonator_frequency_ghz": "GHz", "coupling_mhz": "MHz",
        "t1_us": "us", "t2_us": "us",
    },
    netlist=netlist,  # caller supplies a versioned logical Netlist
    layout=layout,    # caller supplies a QuantumChipLayout
    toolchain={"quenting_version": "0.2.0", "python_requires": ">=3.9"},
    design_constraints={
        "qubit_count": 2, "layout_units": "um", "layout_width_um": 200.0,
        "layout_height_um": 100.0, "min_spacing_um": 10.0,
    },
    workflow_stages=(
        {"name": "platform_contract_validation", "status": "available"},
        {"name": "logical_netlist_validation", "status": "available"},
        {"name": "parametric_layout_validation", "status": "available"},
        {"name": "design_to_compile_integration", "status": "planned"},
        {"name": "physical_drc_lvs", "status": "blocked"},
        {"name": "lab_characterization", "status": "blocked"},
    ),
    external_dependencies=(
        {"kind": "vendor", "status": "unselected"},
        {"kind": "foundry", "status": "unselected"},
        {"kind": "pdk", "status": "unselected"},
        {"kind": "instrument", "status": "unselected"},
        {"kind": "drc_lvs_engine", "status": "unselected"},
    ),
)
report = validate_reference_design_baseline(baseline)
assert report.passed
print(baseline.digest())
```

## Scope and non-claims

A passing report establishes only that the declared software reference baseline is internally consistent under the implemented contracts. It does not establish device physics accuracy, optimality, manufacturability, process-rule compliance, DRC/LVS completion, lab execution, hardware performance, independent review, qualification or production readiness.

Q12.2 connects this baseline to design-to-compile workflow integration. Q12.1 does not pre-empt the external evidence gates in Q12.3–Q12.6.
