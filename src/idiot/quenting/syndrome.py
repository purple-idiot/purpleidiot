"""Ideal stabilizer measurement circuits and provider-neutral decoder contracts.

The generated circuits use one ancilla per commuting check and terminal
computational-basis measurement. Measurement sampling is delegated to an
existing simulator/backend; this module does not add mid-circuit measurement,
noise, repeated rounds or fault-tolerant guarantees.
"""
import json
from dataclasses import dataclass, field
from typing import Protocol, Tuple

from .circuit import Circuit


SYNDROME_SCHEMA_VERSION = "1.0"


@dataclass(frozen=True)
class StabilizerCheck:
    """A signed Pauli-product check over data-qubit indices.

    Operators are (qubit_index, "X" or "Z") pairs. Identity factors are
    omitted. Y factors are intentionally not accepted in this first contract.
    """
    name: str
    operators: tuple
    sign: int = 1

    def __post_init__(self):
        if not isinstance(self.name, str) or not self.name.strip():
            raise ValueError("check name must be a non-empty string")
        try:
            operators = tuple(tuple(item) for item in self.operators)
        except (TypeError, ValueError):
            raise ValueError("operators must contain (qubit, Pauli) pairs")
        if not operators:
            raise ValueError("a stabilizer check must contain at least one operator")
        if isinstance(self.sign, bool) or not isinstance(self.sign, int) or self.sign not in (-1, 1):
            raise ValueError("check sign must be +1 or -1")
        seen = set()
        normalized = []
        for item in operators:
            if len(item) != 2:
                raise ValueError("each operator must be a (qubit, Pauli) pair")
            qubit, pauli = item
            if isinstance(qubit, bool) or not isinstance(qubit, int) or qubit < 0:
                raise ValueError("operator qubit must be a non-negative integer")
            if pauli not in ("X", "Z"):
                raise ValueError("only X and Z Pauli factors are supported")
            if qubit in seen:
                raise ValueError("a check cannot address one qubit more than once")
            seen.add(qubit)
            normalized.append((qubit, pauli))
        object.__setattr__(self, "operators", tuple(normalized))


@dataclass(frozen=True)
class SyndromeCircuit:
    """Circuit and explicit mapping from terminal measurement bits to checks."""
    circuit: Circuit
    data_qubit_count: int
    checks: tuple
    ancilla_qubits: tuple

    @property
    def measurement_qubits(self):
        """Ancilla qubits whose terminal Z measurements encode the checks."""
        return self.ancilla_qubits

    def record(self, measurement_bitstring):
        """Convert a simulator's full-register bitstring into a syndrome record."""
        if not isinstance(measurement_bitstring, str):
            raise TypeError("measurement_bitstring must be a string")
        if (len(measurement_bitstring) != self.circuit.qubits
                or any(bit not in "01" for bit in measurement_bitstring)):
            raise ValueError("measurement bitstring must contain one 0/1 bit per circuit qubit")
        basis_index = int(measurement_bitstring, 2)
        outcomes = []
        for check, ancilla in zip(self.checks, self.ancilla_qubits):
            raw_bit = (basis_index >> ancilla) & 1
            outcomes.append(raw_bit ^ (1 if check.sign == -1 else 0))
        return SyndromeRecord(tuple(check.name for check in self.checks), tuple(outcomes))


@dataclass(frozen=True)
class SyndromeRecord:
    """One terminal measurement's check outcomes (1 means eigenvalue -1)."""
    check_names: tuple
    outcomes: tuple
    schema_version: str = SYNDROME_SCHEMA_VERSION

    def __post_init__(self):
        names = tuple(self.check_names)
        outcomes = tuple(self.outcomes)
        if not names or len(names) != len(outcomes):
            raise ValueError("check_names and outcomes must have the same non-zero length")
        if any(not isinstance(name, str) or not name.strip() for name in names):
            raise ValueError("check names must be non-empty strings")
        if len(set(names)) != len(names):
            raise ValueError("check names must be unique")
        if any(isinstance(bit, bool) or not isinstance(bit, int) or bit not in (0, 1) for bit in outcomes):
            raise ValueError("syndrome outcomes must be integer bits (0 or 1)")
        if self.schema_version != SYNDROME_SCHEMA_VERSION:
            raise ValueError("unsupported syndrome schema version")
        object.__setattr__(self, "check_names", names)
        object.__setattr__(self, "outcomes", outcomes)

    @property
    def bits(self):
        return self.outcomes

    def to_dict(self):
        return {
            "schema_version": self.schema_version,
            "check_names": list(self.check_names),
            "outcomes": list(self.outcomes),
        }


@dataclass(frozen=True)
class PauliCorrection:
    """One explicitly requested single-qubit Pauli correction."""
    qubit: int
    pauli: str

    def __post_init__(self):
        if isinstance(self.qubit, bool) or not isinstance(self.qubit, int) or self.qubit < 0:
            raise ValueError("correction qubit must be a non-negative integer")
        if self.pauli not in ("X", "Y", "Z"):
            raise ValueError("correction Pauli must be X, Y or Z")


@dataclass(frozen=True)
class DecoderResult:
    """Decoder output; Quenting validates but does not infer the correction."""
    decoder_id: str
    corrections: tuple = ()
    metadata: dict = field(default_factory=dict)

    def __post_init__(self):
        if not isinstance(self.decoder_id, str) or not self.decoder_id.strip():
            raise ValueError("decoder_id must be a non-empty string")
        corrections = tuple(self.corrections)
        if any(not isinstance(item, PauliCorrection) for item in corrections):
            raise TypeError("corrections must contain PauliCorrection values")
        if len({item.qubit for item in corrections}) != len(corrections):
            raise ValueError("decoder result cannot contain duplicate correction qubits")
        if not isinstance(self.metadata, dict):
            raise TypeError("decoder metadata must be a dictionary")
        try:
            metadata = json.loads(json.dumps(self.metadata, sort_keys=True, allow_nan=False))
        except (TypeError, ValueError):
            raise ValueError("decoder metadata must be finite JSON-compatible data")
        object.__setattr__(self, "corrections", corrections)
        object.__setattr__(self, "metadata", metadata)

    def to_dict(self):
        return {
            "decoder_id": self.decoder_id,
            "corrections": [
                {"qubit": item.qubit, "pauli": item.pauli}
                for item in self.corrections
            ],
            "metadata": dict(self.metadata),
        }


class SyndromeDecoder(Protocol):
    """Caller-implemented decoder contract."""

    def decode(self, record: SyndromeRecord) -> DecoderResult:
        """Return an explicit, validated correction proposal."""
        ...


def build_syndrome_circuit(data_qubits, checks):
    """Build ideal ancilla circuits for a mutually commuting set of X/Z checks.

    Data qubits occupy [0, data_qubits); one ancilla per check follows them.
    Each ancilla is prepared in |+>, controls the check's X/Z factors, and is
    returned to the Z measurement basis. All ancillas are measured terminally.
    """
    if (isinstance(data_qubits, bool) or not isinstance(data_qubits, int)
            or data_qubits < 1):
        raise ValueError("data_qubits must be a positive integer")
    try:
        checks = tuple(checks)
    except TypeError:
        raise TypeError("checks must be an iterable of StabilizerCheck values")
    if not checks:
        raise ValueError("at least one stabilizer check is required")
    if any(not isinstance(check, StabilizerCheck) for check in checks):
        raise TypeError("checks must contain StabilizerCheck values")
    names = [check.name for check in checks]
    if len(set(names)) != len(names):
        raise ValueError("stabilizer check names must be unique")
    for check in checks:
        if any(qubit >= data_qubits for qubit, _ in check.operators):
            raise ValueError("stabilizer check addresses a qubit outside the data register")

    # Two Pauli products commute iff their symplectic overlap is even.
    for first_index, first in enumerate(checks):
        first_ops = dict(first.operators)
        for second in checks[first_index + 1:]:
            second_ops = dict(second.operators)
            anti_commuting = sum(
                first_ops[q] != second_ops[q]
                for q in set(first_ops).intersection(second_ops)
            )
            if anti_commuting % 2:
                raise ValueError("stabilizer checks must commute")

    ancillas = tuple(data_qubits + index for index in range(len(checks)))
    circuit = Circuit(data_qubits + len(checks))
    for check, ancilla in zip(checks, ancillas):
        circuit.h(ancilla)
        for qubit, pauli in check.operators:
            if pauli == "X":
                circuit.cnot(ancilla, qubit)
            else:
                circuit.cz(ancilla, qubit)
        circuit.h(ancilla)
    return SyndromeCircuit(circuit, data_qubits, checks, ancillas)


def decode_syndrome(record, decoder, data_qubits):
    """Invoke a caller decoder and validate its proposed data-qubit corrections."""
    if not isinstance(record, SyndromeRecord):
        raise TypeError("record must be a SyndromeRecord")
    if not callable(getattr(decoder, "decode", None)):
        raise TypeError("decoder must provide a callable decode(record) method")
    if (isinstance(data_qubits, bool) or not isinstance(data_qubits, int)
            or data_qubits < 1):
        raise ValueError("data_qubits must be a positive integer")
    result = decoder.decode(record)
    if not isinstance(result, DecoderResult):
        raise TypeError("decoder.decode must return a DecoderResult")
    if any(item.qubit >= data_qubits for item in result.corrections):
        raise ValueError("decoder correction addresses a qubit outside the data register")
    return result
