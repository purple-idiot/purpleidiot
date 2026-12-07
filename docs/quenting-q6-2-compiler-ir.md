# Q6.2 — Compiler intermediate representation and pass pipeline

## Purpose

Q6.2 introduces a versioned immutable intermediate representation for the unitary gate subset currently supported by `Circuit`. It establishes an explicit pass contract and deterministic provenance records. No optimization or hardware-specific lowering is enabled by default.

## Public API

- `IRInstruction`: validated opcode, target tuple, parameter tuple and optional source-operation index.
- `CircuitIR`: immutable qubit width and instruction tuple, with `from_circuit`, `to_circuit`, strict dictionary interchange, canonical JSON and SHA-256 content digest.
- `CompilerPass`: structural contract requiring a stable non-empty `name`, `version` and `run(module)` returning `CircuitIR`.
- `CompilerPipeline`: runs an explicitly supplied tuple of uniquely named passes in order. An empty tuple is a lossless import/export pipeline, not an implicit optimization.
- `CompilerPassRecord` and `CompilerPipelineResult`: deterministic input/output digests, instruction counts and output IR.

## Validation and invariants

- The IR validates opcode signatures, arity, finite numeric parameters, unique targets and qubit bounds.
- Serialized documents reject unknown/missing fields and unsupported schema versions.
- Pass outputs must be `CircuitIR` and must preserve the input qubit width.
- Every pass receives an immutable IR value. Passes are not loaded or discovered automatically.
- Source indices are retained on instructions imported from a `Circuit`; a transformation pass is responsible for assigning provenance to generated instructions.

## Scope boundaries

Q6.2 does not define optimization algorithms, basis translation, routing, placement, scheduling, noise models, target selection, QPU submission or measurement/classical-control IR. Those are separate milestones. The IR covers only the existing unitary `Circuit` gate subset; `measure_all()` remains a simulator/export behavior rather than an IR instruction.

The SHA-256 digest establishes deterministic content identity, not authenticity or semantic equivalence. Semantic-preservation testing is required for each future transforming pass.

## Acceptance checkpoint

The PR validation must include the Python 3.9–3.13 build/test and wheel/sdist audit matrix, plus all five MPS optional-extra jobs. Q6.1 is independently CI-verified by PR #227 (run `47761305146`); it remains unmerged until explicitly authorized.
