# Q12.2 — Design-to-Compile Workflow Integration

## Purpose

Q12.2 connects the approved Q12.1 two-qubit superconducting reference baseline to the existing Quenting target, compilation and simulation contracts. It is an explicit orchestration API, not a new compiler, physics solver or hardware backend.

## API

`run_reference_design_workflow(baseline, circuit, target, shots=1024, seed=0, max_qubits=20)` returns a `ReferenceDesignWorkflowResult`.

The caller supplies all three core inputs:

- A passing `ReferenceDesignBaseline`, including its explicit platform parameters, units, design revision, connectivity, synthetic evidence classification and dependency declarations.
- A `Circuit` whose width exactly matches the reference design.
- A `TargetProfile` whose target ID, qubit count, native gate set and connectivity are explicit. Target qubit count and connectivity must exactly match the reference design; directed couplers are rejected because the Q12.1 baseline does not declare directionality.

The workflow binds a `DeviceModel` using the baseline platform, connectivity, T1 and T2 metadata. This is metadata binding only. T1/T2 are not used to infer gate durations, noise probabilities or a physical Hamiltonian.

The existing `compile_circuit_for_target` performs gate decomposition and connectivity-aware compilation. The compiled circuit is then run through `StateVectorSimulator` with an explicit shot count and seed. The simulation is ideal software simulation with no noise model.

## Stage and evidence record

The result records these stages in order:

1. `baseline_validation` — software contract validation.
2. `device_model_binding` — synthetic device metadata binding only; no physics solver.
3. `target_binding` — caller-selected software target; no provider selection.
4. `compilation` — native-gate decomposition and routing by the existing compiler.
5. `simulation` — ideal state-vector software simulation with explicit shots and seed.
6. `physical_drc_lvs` — blocked because no PDK or DRC/LVS engine is selected.
7. `lab_characterization` — blocked because no instrument is selected.

Source IR, compiled IR, target, baseline, model binding, compilation report and simulation outputs are serialized with SHA-256 digests. The workflow digest binds the complete ordered stage record and explicit software scope. Equivalent inputs, target, shot count and seed produce a deterministic workflow digest.

## Acceptance

- Public API import works without optional dependencies.
- Invalid baseline, implicit/mismatched target, wrong circuit width, invalid shot count and invalid seed fail closed.
- The two-qubit Bell reference circuit compiles to the explicitly declared native gate set and simulates reproducibly.
- Stage records retain input/output digests, status and evidence classification.
- Synthetic model parameters remain classified synthetic; the simulation remains software-only.
- Physical DRC/LVS and lab characterization remain blocked; no vendor, foundry, PDK or instrument is inferred.
- Focused tests and the complete Python 3.9–3.13 CI/MPS matrix pass.

## Non-claims

Q12.2 does not validate the physical accuracy of the device model, derive calibrated noise, execute a QPU, invoke an instrument, perform physical DRC/LVS, submit fabrication, or qualify a chip. A passing workflow establishes deterministic software integration only.
