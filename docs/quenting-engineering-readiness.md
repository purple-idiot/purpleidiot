# Quenting engineering readiness interfaces

This note records the minimum interfaces needed to connect the current device,
simulation, CAD, verification and manufacturing workstreams. It does not add a
roadmap milestone or change the completed Q12 workflow.

## Existing reference boundary

`reference_workflow.run_reference_design_workflow` validates an explicit
`ReferenceDesignBaseline`, compiles and ideal-state-vector simulates a circuit,
and binds `DeviceModel` as metadata only. Its `device_model_binding` stage
explicitly records `physics_solver: not_run`; it must remain true for callers
that do not supply a physical model result. Q12.3's handoff separately records
logical-to-layout bindings and generic geometry checks. The generic checks are
not PDK DRC/LVS. Q12.5 and Q12.6 preserve software evidence integrity and
independent review, not physical qualification.

## Shared transmon output

`idiot.quenting.transmon_contract.TransmonSpectrum` defines a structural
consumer interface so separately developed solvers and adapters do not need a
new dependency on each other. A producer must expose:

- energy levels and adjacent transitions with names that encode GHz (`E/h`);
- an explicit `frequency_unit == "GHz"`;
- a true convergence status and at least one cutoff record;
- parameter provenance and a serialized `schema_version`;
- a finite JSON-compatible `as_dict()` snapshot.

`validate_transmon_spectrum` checks this envelope before a downstream adapter
uses it. This is contract validation, not independent eigensolver validation;
the separate Technology Verification workstream owns numerical oracles.
Consumers converting to pulse controls must state their conversion and retain
the source result/version. No generic Hamiltonian or Pulse API is changed.

## Integration boundaries

The Device Engineering output is an isolated single-transmon charge-basis
spectrum. The simulation adapter can consume its adjacent transition and
convert GHz to the existing rad/µs pulse detuning. It must not infer device
calibration or noise. Physical CAD can deterministically generate and inspect
declared geometry, while foundry rules and DRC/LVS remain unavailable absent a
selected PDK and qualified tools. Manufacturing exports may package local,
traceable evidence but cannot establish fabrication readiness without
foundry-qualified inputs.

The Q12 reference path remains backward compatible and does not invoke a
device solver, external EDA, foundry, MES or instrument automatically.
