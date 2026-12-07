# Q6.7 — Syndrome Circuits and Decoder Contracts

Status: implementation submitted for CI verification  
Scope: ideal stabilizer measurement circuits, syndrome records and caller-supplied decoder interfaces.

## Design boundary

Q6.7 adds a provider-neutral software contract for constructing ideal ancilla-assisted measurement circuits from a set of mutually commuting stabilizer checks. It does not add noisy ancilla simulation, mid-circuit measurement, repeated measurement rounds, real-time feedback, a built-in decoder, or hardware execution. A simulator/backend performs terminal measurements; the caller explicitly supplies any decoder.

## Public API

- `SYNDROME_SCHEMA_VERSION`: version for serialized syndrome records.
- `StabilizerCheck(name, operators, sign=1)`: a named signed Pauli product. Each operator is an explicit `(data_qubit, "X" | "Z")` pair. Identity factors are omitted. Y factors are rejected in this first version.
- `build_syndrome_circuit(data_qubits, checks)`: validates check indices, unique names and pairwise commutation, then creates one ancilla per check.
- `SyndromeCircuit`: exposes the circuit, data-register size, check ordering, ancilla indices and `record(measurement_bitstring)`.
- `SyndromeRecord`: immutable ordered check names and binary outcomes; outcome 1 means the signed check eigenvalue is -1. `to_dict()` emits the versioned JSON-compatible record.
- `SyndromeDecoder`: typing protocol requiring `decode(record)`.
- `PauliCorrection` and `DecoderResult`: explicit decoder proposal and JSON-compatible metadata.
- `decode_syndrome(record, decoder, data_qubits)`: invokes the caller's decoder and validates its result and correction bounds.

## Circuit convention

Data qubits occupy indices `[0, data_qubits)`. One ancilla per check follows the data register. Each ancilla is prepared in |+>, controls the check's X factors using CX and Z factors using CZ, then receives H to return to the computational measurement basis. The ancilla's terminal Z measurement is converted into the signed check outcome. The generated circuit is unitary; `Circuit.measure_all()` remains the existing terminal-measurement marker/no-op, and the actual bitstring comes from the selected simulator/backend.

Checks must commute pairwise. The builder rejects unsupported Pauli factors, duplicate check names, repeated qubit factors, out-of-range data indices and anti-commuting check sets. No automatic check reordering or decoder selection occurs.

## Decoder contract

A decoder implements `decode(record)` and returns `DecoderResult`. Each correction names a data-qubit index and X/Y/Z Pauli. Corrections must be unique by qubit and remain inside the declared data register. Metadata must be finite JSON-compatible data. The library validates the proposal; it does not apply corrections or assert that a decoder is optimal or fault tolerant.

## Validation

Focused tests cover bit-flip and phase-flip syndrome extraction with the stabilizer simulator, signed checks, deterministic record serialization, invalid/non-commuting checks, malformed measurements, decoder contract validation, correction bounds and metadata constraints. Full Python 3.9–3.13 CI, optional MPS checks and wheel/sdist packaging remain required before acceptance.

## Limitations

- Ideal Clifford/unitary syndrome-circuit construction only.
- No measurement noise, ancilla reset, mid-circuit measurement or repeated rounds.
- X and Z factors only; Y factors are deliberately rejected.
- No built-in decoder, correction application, fault-tolerance proof or logical error-rate claim.
- Terminal bitstring bit ordering follows the existing simulator convention: the leftmost character is the most-significant qubit index; ancilla indices are decoded from the integer representation.
