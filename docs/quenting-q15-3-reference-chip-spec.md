# Q15.3 — Approved requirements to reference chip specification

Status: **Implementation on `quenting/q15-quantum-lifecycle-closure`; CI acceptance pending**

## Purpose

Q15.3 connects an approved requirements document to the existing Q13 process-neutral two-qubit transmon `ChipSpecification` generator. It validates the approval digest, profile identity, requirement catalogue and decision history before generating a specification.

## Explicit parameter-source decision

The only implemented parameter source is `synthetic_reference`. The caller must pass it explicitly. There is no default and `user_supplied` is not implemented yet.

The existing Q13 reference generator supplies illustrative synthetic values:

| Parameter | Reference value | Classification |
|---|---:|---|
| Die outline | 5,000 × 3,000 µm | Synthetic geometry |
| Q0 / Q1 target frequency | 5.00 / 5.25 GHz | Synthetic design target |
| Transmon anharmonicity | −250 MHz | Synthetic design target |
| Qubit coupling target | 10 MHz | Synthetic design target |
| R0 / R1 readout targets | 6.5 / 7.0 GHz | Synthetic design target |
| Readout feedline impedance | 50 Ω | Synthetic design target |

These are values already embedded in the Q13 reference generator, not measured or literature-validated device parameters. They are not a selected process window, foundry rule or calibrated design. The specification retains unselected substrate, junction process and PDK assumptions.

## Python API

```python
from idiot import quenting

case = quenting.case("Design a two-qubit superconducting transmon chip.")
proposal = case.propose_reference_design("two_qubit_transmon_reference")
proposal.set_design_name("Northstar Q2")
for requirement in proposal.requirements:
    proposal.accept(requirement.requirement_id)

approved = proposal.to_approved_specification()

specification = quenting.build_chip_specification_from_approved_requirements(
    approved,
    parameter_source="synthetic_reference",
)

print(specification.as_dict())
print(specification.digest())
```

The generator refuses incomplete or tampered approved-requirements documents and rejects unsupported parameter sources. The resulting specification records the approved-requirements digest, proposal ID, case ID, synthetic parameter source and `not_process_qualified` status in its provenance.

## Studio flow

After all required proposals are accepted and the design is named, the Design Intake page exposes the illustrative parameter table and an unchecked consent control. The user must explicitly approve use of those synthetic reference values before selecting **Generate illustrative chip specification**.

The generated `chip_specification` is saved as an immutable project artifact with the approved proposal artifact as its parent. Repeating the same generation request for the same proposal revision and parameter source is idempotent.

## Verification boundary

The generated `ChipSpecification` is process-neutral design intent. Structural geometry validation can be run against it, but that check does not evaluate minimum spacing, overlaps, impedance, EM, thermal behavior, critical dimensions, process layers, PDK rules or fabrication readiness. Q15.4 completes and integrates physical layout; Q15.5 handles executable process verification.

No RTL, mask data, GDSII, foundry package, physical measurement or fabrication approval is produced by Q15.3.
