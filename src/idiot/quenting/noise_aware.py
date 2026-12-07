"""Explicit noise/cost model comparison for candidate compiled circuits."""
import math
from dataclasses import dataclass

from .circuit import Circuit


NOISE_COST_SCHEMA_VERSION = "1.0"


@dataclass(frozen=True)
class GateNoiseEstimate:
    gate: str
    count: int
    error_probability: float
    uncertainty: float
    expected_success: float

    def as_dict(self):
        return {
            "gate": self.gate, "count": self.count,
            "error_probability": self.error_probability,
            "uncertainty": self.uncertainty,
            "expected_success": self.expected_success,
        }


@dataclass(frozen=True)
class NoiseAwareCompilationReport:
    schema_version: str
    source_gate_count: int
    candidate_gate_count: int
    source_expected_success: float
    candidate_expected_success: float
    source_expected_error: float
    candidate_expected_error: float
    source_error_uncertainty: float
    candidate_error_uncertainty: float
    gate_costs: tuple
    provenance: str
    assumptions: tuple

    @property
    def expected_success_delta(self):
        return self.candidate_expected_success - self.source_expected_success

    @property
    def expected_error_delta(self):
        return self.candidate_expected_error - self.source_expected_error

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "source_gate_count": self.source_gate_count,
            "candidate_gate_count": self.candidate_gate_count,
            "source_expected_success": self.source_expected_success,
            "candidate_expected_success": self.candidate_expected_success,
            "source_expected_error": self.source_expected_error,
            "candidate_expected_error": self.candidate_expected_error,
            "source_error_uncertainty": self.source_error_uncertainty,
            "candidate_error_uncertainty": self.candidate_error_uncertainty,
            "expected_success_delta": self.expected_success_delta,
            "expected_error_delta": self.expected_error_delta,
            "gate_costs": [item.as_dict() for item in self.gate_costs],
            "provenance": self.provenance,
            "assumptions": list(self.assumptions),
        }


def _validate_model(gate_error_rates, gate_error_uncertainties, gate_costs):
    if not isinstance(gate_error_rates, dict) or not gate_error_rates:
        raise ValueError("gate_error_rates must be a non-empty mapping")
    uncertainties = {} if gate_error_uncertainties is None else gate_error_uncertainties
    costs = {} if gate_costs is None else gate_costs
    if not isinstance(uncertainties, dict) or not isinstance(costs, dict):
        raise TypeError("uncertainties and gate_costs must be mappings")
    normalized_rates = {}
    for gate, rate in gate_error_rates.items():
        if not isinstance(gate, str) or not gate.strip():
            raise ValueError("gate names must be non-empty strings")
        if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not math.isfinite(rate) or not 0 <= rate < 1:
            raise ValueError("gate error probabilities must be finite values in [0, 1)")
        normalized_rates[gate] = float(rate)
    normalized_uncertainties = {}
    for gate, value in uncertainties.items():
        if gate not in normalized_rates:
            raise ValueError("uncertainty supplied for a gate without an error rate")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("gate error uncertainties must be finite and non-negative")
        if value > min(normalized_rates[gate], 1.0 - normalized_rates[gate]):
            raise ValueError("gate error uncertainty exceeds its probability bounds")
        normalized_uncertainties[gate] = float(value)
    normalized_costs = {}
    for gate, value in costs.items():
        if gate not in normalized_rates:
            raise ValueError("cost supplied for a gate without an error rate")
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
            raise ValueError("gate costs must be finite and non-negative")
        normalized_costs[gate] = float(value)
    return normalized_rates, normalized_uncertainties, normalized_costs


def compare_compilation_noise(source_circuit, candidate_circuit, gate_error_rates,
                              gate_error_uncertainties=None, gate_costs=None,
                              provenance="caller-supplied model"):
    """Compare two circuits under one explicit independent-gate error model.

    Error probabilities, uncertainties and costs are caller inputs. Success is
    the product of per-gate survival probabilities. Uncertainty is propagated
    by first-order independent-error approximation; it is not a confidence
    interval. The function compares candidates and does not rewrite circuits.
    """
    if not isinstance(source_circuit, Circuit) or not isinstance(candidate_circuit, Circuit):
        raise TypeError("source_circuit and candidate_circuit must be Circuit values")
    if source_circuit.qubits != candidate_circuit.qubits:
        raise ValueError("source and candidate circuits must have equal qubit width")
    if not isinstance(provenance, str) or not provenance.strip():
        raise ValueError("provenance must be a non-empty description")
    rates, uncertainties, costs = _validate_model(
        gate_error_rates, gate_error_uncertainties, gate_costs
    )
    used = set(op.name for circuit in (source_circuit, candidate_circuit)
               for op in circuit.operations)
    missing = used - set(rates)
    if missing:
        raise ValueError("missing explicit error rates for gates: {}".format(", ".join(sorted(missing))))

    def evaluate(circuit):
        counts = circuit.count_ops()
        success = 1.0
        variance = 0.0
        estimates = []
        for gate in sorted(counts):
            count = counts[gate]
            rate = rates[gate]
            survival = 1.0 - rate
            success *= survival ** count
            sigma = uncertainties.get(gate, 0.0)
            if sigma and survival > 0:
                variance += (count * sigma / survival) ** 2
            estimates.append(GateNoiseEstimate(
                gate, count, rate, sigma, survival ** count
            ))
        return success, math.sqrt(variance), tuple(estimates)

    source_success, source_uncertainty, _ = evaluate(source_circuit)
    candidate_success, candidate_uncertainty, estimates = evaluate(candidate_circuit)
    return NoiseAwareCompilationReport(
        NOISE_COST_SCHEMA_VERSION,
        len(source_circuit.operations), len(candidate_circuit.operations),
        source_success, candidate_success,
        1.0 - source_success, 1.0 - candidate_success,
        source_uncertainty, candidate_uncertainty,
        estimates, provenance,
        ("independent gate errors", "multiplicative survival model",
         "first-order independent uncertainty propagation",
         "no physical improvement or hardware execution is implied"),
    )
