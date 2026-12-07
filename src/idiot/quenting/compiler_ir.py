"""Typed, provider-neutral compiler IR and explicit pass pipeline."""
import hashlib
import json
import math
from dataclasses import dataclass
from typing import Protocol


COMPILER_IR_SCHEMA_VERSION = "1.0"
_GATE_SIGNATURES = {
    "x": (1, 0), "y": (1, 0), "z": (1, 0), "h": (1, 0),
    "s": (1, 0), "t": (1, 0), "rx": (1, 1), "ry": (1, 1),
    "rz": (1, 1), "cx": (2, 0), "cz": (2, 0), "swap": (2, 0),
}


@dataclass(frozen=True)
class IRInstruction:
    """One validated gate instruction with source-circuit provenance."""

    opcode: str
    targets: tuple
    params: tuple = ()
    origin_index: int = None

    def __post_init__(self):
        if not isinstance(self.opcode, str) or self.opcode not in _GATE_SIGNATURES:
            raise ValueError("opcode is not supported by the Quenting circuit IR")
        arity, parameter_count = _GATE_SIGNATURES[self.opcode]
        if not isinstance(self.targets, tuple) or len(self.targets) != arity:
            raise ValueError("instruction targets do not match opcode arity")
        if any(isinstance(q, bool) or not isinstance(q, int) or q < 0
               for q in self.targets):
            raise ValueError("instruction targets must be non-negative integer indices")
        if len(set(self.targets)) != len(self.targets):
            raise ValueError("an instruction cannot target the same qubit twice")
        if not isinstance(self.params, tuple) or len(self.params) != parameter_count:
            raise ValueError("instruction parameters do not match opcode signature")
        if any(isinstance(value, bool) or not isinstance(value, (int, float))
               or not math.isfinite(value) for value in self.params):
            raise ValueError("instruction parameters must be finite numbers")
        if self.origin_index is not None and (
            isinstance(self.origin_index, bool) or
            not isinstance(self.origin_index, int) or self.origin_index < 0
        ):
            raise ValueError("origin_index must be a non-negative integer or None")

    def as_dict(self):
        return {
            "opcode": self.opcode,
            "targets": list(self.targets),
            "params": list(self.params),
            "origin_index": self.origin_index,
        }


@dataclass(frozen=True)
class CircuitIR:
    """Immutable, versioned IR for the unitary gate subset of Circuit."""

    qubits: int
    instructions: tuple
    schema_version: str = COMPILER_IR_SCHEMA_VERSION

    def __post_init__(self):
        if self.schema_version != COMPILER_IR_SCHEMA_VERSION:
            raise ValueError("unsupported compiler IR schema version")
        if isinstance(self.qubits, bool) or not isinstance(self.qubits, int) or self.qubits < 1:
            raise ValueError("IR qubits must be a positive integer")
        if not isinstance(self.instructions, tuple):
            raise TypeError("IR instructions must be a tuple")
        for instruction in self.instructions:
            if not isinstance(instruction, IRInstruction):
                raise TypeError("IR instructions must contain IRInstruction values")
            if any(q >= self.qubits for q in instruction.targets):
                raise ValueError("IR instruction target is outside the declared circuit width")

    @classmethod
    def from_circuit(cls, circuit):
        from .circuit import Circuit
        if not isinstance(circuit, Circuit):
            raise TypeError("circuit must be a Circuit")
        instructions = tuple(
            IRInstruction(operation.name, tuple(operation.targets),
                          tuple(operation.params), index)
            for index, operation in enumerate(circuit.operations)
        )
        return cls(circuit.qubits, instructions)

    @classmethod
    def from_dict(cls, value):
        if not isinstance(value, dict):
            raise TypeError("IR document must be a mapping")
        expected = {"schema_version", "qubits", "instructions"}
        if set(value) != expected:
            raise ValueError("IR document fields do not match the schema")
        if not isinstance(value["instructions"], list):
            raise TypeError("IR instructions must be a list in serialized documents")
        instructions = []
        for item in value["instructions"]:
            if not isinstance(item, dict) or set(item) != {
                "opcode", "targets", "params", "origin_index"
            }:
                raise ValueError("serialized instruction fields do not match the schema")
            if not isinstance(item["targets"], list) or not isinstance(item["params"], list):
                raise TypeError("serialized targets and params must be lists")
            instructions.append(IRInstruction(
                item["opcode"], tuple(item["targets"]), tuple(item["params"]),
                item["origin_index"],
            ))
        return cls(value["qubits"], tuple(instructions), value["schema_version"])

    def to_circuit(self):
        from .circuit import Circuit, GateOperation
        circuit = Circuit(self.qubits)
        circuit.operations = [
            GateOperation(item.opcode, item.targets, item.params)
            for item in self.instructions
        ]
        return circuit

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "qubits": self.qubits,
            "instructions": [item.as_dict() for item in self.instructions],
        }

    def canonical_json(self):
        return json.dumps(self.as_dict(), sort_keys=True, separators=(",", ":"),
                          ensure_ascii=True, allow_nan=False)

    def digest(self):
        return hashlib.sha256(self.canonical_json().encode("utf-8")).hexdigest()


class CompilerPass(Protocol):
    """Structural contract for an explicitly supplied compiler pass."""

    name: str
    version: str

    def run(self, module: CircuitIR) -> CircuitIR:
        ...


@dataclass(frozen=True)
class CompilerPassRecord:
    pass_name: str
    pass_version: str
    input_digest: str
    output_digest: str
    input_instruction_count: int
    output_instruction_count: int

    def as_dict(self):
        return {
            "pass_name": self.pass_name,
            "pass_version": self.pass_version,
            "input_digest": self.input_digest,
            "output_digest": self.output_digest,
            "input_instruction_count": self.input_instruction_count,
            "output_instruction_count": self.output_instruction_count,
        }


@dataclass(frozen=True)
class CompilerPipelineResult:
    input_ir: CircuitIR
    output_ir: CircuitIR
    pass_records: tuple

    def as_dict(self):
        return {
            "schema_version": COMPILER_IR_SCHEMA_VERSION,
            "input_digest": self.input_ir.digest(),
            "output_digest": self.output_ir.digest(),
            "pass_records": [record.as_dict() for record in self.pass_records],
            "output_ir": self.output_ir.as_dict(),
        }


class CompilerPipeline:
    """Run only caller-supplied passes, in their declared order."""

    def __init__(self, passes=()):
        if not isinstance(passes, tuple):
            raise TypeError("passes must be an explicit tuple")
        names = []
        for compiler_pass in passes:
            name = getattr(compiler_pass, "name", None)
            version = getattr(compiler_pass, "version", None)
            runner = getattr(compiler_pass, "run", None)
            if not isinstance(name, str) or not name.strip():
                raise ValueError("each compiler pass must declare a non-empty name")
            if not isinstance(version, str) or not version.strip():
                raise ValueError("each compiler pass must declare a non-empty version")
            if not callable(runner):
                raise TypeError("each compiler pass must provide callable run(module)")
            if name in names:
                raise ValueError("compiler pass names must be unique within a pipeline")
            names.append(name)
        self.passes = passes

    def run(self, circuit_or_ir):
        from .circuit import Circuit
        if isinstance(circuit_or_ir, Circuit):
            current = CircuitIR.from_circuit(circuit_or_ir)
        elif isinstance(circuit_or_ir, CircuitIR):
            current = circuit_or_ir
        else:
            raise TypeError("pipeline input must be a Circuit or CircuitIR")
        original = current
        records = []
        for compiler_pass in self.passes:
            before = current
            result = compiler_pass.run(before)
            if not isinstance(result, CircuitIR):
                raise TypeError("compiler pass {!r} must return CircuitIR".format(
                    compiler_pass.name
                ))
            if result.qubits != before.qubits:
                raise ValueError("compiler passes may not change circuit qubit width")
            current = result
            records.append(CompilerPassRecord(
                compiler_pass.name, compiler_pass.version,
                before.digest(), current.digest(),
                len(before.instructions), len(current.instructions),
            ))
        return CompilerPipelineResult(original, current, tuple(records))
