# Q5.3 — Quantum Phase Estimation

## Scope

Q5.3 adds a backend-neutral QPE reference circuit to the versioned algorithm library:

```python
from idiot.quenting import quantum_phase_estimation, StateVectorSimulator

circuit = quantum_phase_estimation(precision_qubits=3, eigenphase=0.375)
state = StateVectorSimulator().statevector(circuit)
```

The reference builder estimates the eigenphase of an explicitly parameterized one-qubit unitary. The target register is the eigenstate `|1>` of

`U = RZ(4π · eigenphase)`,

whose eigenvalue is `exp(2πi · eigenphase)`. The final qubit is the target ancilla; lower-index qubits form the phase register. Qubit 0 is least-significant.

## Circuit construction

1. Prepare the target eigenstate `|1>`.
2. Apply Hadamard gates to each phase-register qubit.
3. Apply controlled powers `U^(2^j)`, synthesized as controlled-RZ operations using RZ and CX gates.
4. Apply the inverse QFT, including final bit-reversal swaps, to the phase register.

For a phase exactly representable with the requested precision, the phase register resolves the corresponding binary integer with unit probability in ideal state-vector simulation. Non-binary phases produce the expected finite-precision distribution.

## API and boundaries

- `quantum_phase_estimation(precision_qubits, eigenphase)` returns a `Circuit`.
- `precision_qubits` is a positive integer, limited to 20 by this reference builder.
- `eigenphase` must be finite and in `[0, 1)`.
- The eigenphase is the parameter of the example eigenunitary, not a result inferred by the builder. This makes the controlled-unitary explicit and reproducible while keeping the circuit construction backend-neutral.
- The implementation uses the existing QFT and structural resource estimator.
- No backend, provider, hardware target, runtime, shot count, physical error budget or application-specific unitary is selected.
- The reference circuit does not accept arbitrary user-defined eigenstates or controlled-unitary subcircuits; that is a separate future extension.

## Validation

The focused tests verify an exactly representable phase, target-state preservation, structural resource reporting and invalid inputs. Full repository CI and tracker deployment are required before this milestone is marked verified.

This is mathematical/software simulation evidence only, not physical QPU validation.
