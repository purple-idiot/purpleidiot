"""Caller-controlled hybrid QAOA orchestration and reproducible benchmarks."""
import math
import time
from dataclasses import dataclass

from .physics import Hamiltonian
from .qaoa import quantum_approximate_optimization


@dataclass(frozen=True)
class QAOAResult:
    gammas: tuple
    betas: tuple
    value: float
    best_sampled_value: float
    best_sampled_basis_index: int
    evaluations: int
    objective_history: tuple
    evaluation_durations_seconds: tuple
    backend_name: str
    shots: int
    seed: object
    resource_estimate: object
    sense: str


@dataclass(frozen=True)
class HybridClassicalComparison:
    quantum_value: float
    classical_reference_value: float
    difference: float
    absolute_gap: float
    sense: str

    def as_dict(self):
        return {
            "quantum_value": self.quantum_value,
            "classical_reference_value": self.classical_reference_value,
            "difference": self.difference,
            "absolute_gap": self.absolute_gap,
            "sense": self.sense,
        }


@dataclass(frozen=True)
class HybridBenchmarkCase:
    case_id: str
    cost_hamiltonian: Hamiltonian
    initial_gammas: tuple
    initial_betas: tuple
    optimizer: object
    backend: object
    shots: int = 1024
    seed: object = None
    repetitions: int = 1
    sense: str = "minimize"

    def __post_init__(self):
        if not isinstance(self.case_id, str) or not self.case_id.strip():
            raise ValueError("case_id must be a non-empty string")
        if not isinstance(self.cost_hamiltonian, Hamiltonian):
            raise TypeError("cost_hamiltonian must be a Hamiltonian")
        if not callable(self.optimizer):
            raise TypeError("optimizer must be callable")
        if isinstance(self.repetitions, bool) or not isinstance(self.repetitions, int) or self.repetitions < 1:
            raise ValueError("repetitions must be a positive integer")
        _validate_sense(self.sense)
        _validate_shots_seed(self.shots, self.seed)
        gammas = _finite_parameters(self.initial_gammas, "initial_gammas")
        betas = _finite_parameters(self.initial_betas, "initial_betas")
        if len(gammas) != len(betas):
            raise ValueError("initial_gammas and initial_betas must have equal lengths")
        object.__setattr__(self, "initial_gammas", gammas)
        object.__setattr__(self, "initial_betas", betas)

    def run(self):
        results = []
        for index in range(self.repetitions):
            run_seed = None if self.seed is None else self.seed + index
            results.append(optimize_qaoa(
                self.cost_hamiltonian, self.initial_gammas, self.initial_betas,
                self.optimizer, self.backend, shots=self.shots, seed=run_seed,
                sense=self.sense,
            ))
        return HybridBenchmarkReport(
            case_id=self.case_id, repetitions=self.repetitions,
            results=tuple(results), seeds=tuple(item.seed for item in results),
        )


@dataclass(frozen=True)
class HybridBenchmarkReport:
    case_id: str
    repetitions: int
    results: tuple
    seeds: tuple

    def as_dict(self):
        return {
            "schema_version": "1.0",
            "case_id": self.case_id,
            "repetitions": self.repetitions,
            "seeds": list(self.seeds),
            "results": [{
                "gammas": list(item.gammas),
                "betas": list(item.betas),
                "value": item.value,
                "best_sampled_value": item.best_sampled_value,
                "best_sampled_basis_index": item.best_sampled_basis_index,
                "evaluations": item.evaluations,
                "objective_history": list(item.objective_history),
                "evaluation_durations_seconds": list(item.evaluation_durations_seconds),
                "backend_name": item.backend_name,
                "shots": item.shots,
                "seed": item.seed,
                "sense": item.sense,
                "resource_estimate": {
                    field: getattr(item.resource_estimate, field, None)
                    for field in (
                        "backend_name", "simulator_kind", "qubits",
                        "operation_count", "circuit_depth", "state_elements",
                        "theoretical_payload_bytes", "memory_limit_bytes",
                        "estimate_kind",
                    )
                },
            } for item in self.results],
        }


def _validate_sense(sense):
    if sense not in ("minimize", "maximize"):
        raise ValueError("sense must be 'minimize' or 'maximize'")


def _validate_shots_seed(shots, seed):
    if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
        raise ValueError("shots must be a positive integer")
    if seed is not None and (isinstance(seed, bool) or not isinstance(seed, int) or seed < 0):
        raise ValueError("seed must be a non-negative integer or None")


def _finite_parameters(values, name):
    if isinstance(values, (str, bytes)):
        raise TypeError("{} must be a non-empty iterable of finite real numbers".format(name))
    try:
        result = tuple(values)
    except TypeError:
        raise TypeError("{} must be a non-empty iterable of finite real numbers".format(name))
    if not result:
        raise ValueError("{} must not be empty".format(name))
    normalized = []
    for value in result:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise ValueError("{} must contain only finite real numbers".format(name))
        normalized.append(float(value))
    return tuple(normalized)


def _diagonal_value(hamiltonian, basis_index):
    value = 0.0
    for term in hamiltonian.terms:
        sign = 1.0
        for qubit, axis in term.operators:
            if axis != "Z":
                raise ValueError("cost Hamiltonian must contain only I/Z operators")
            if basis_index & (1 << qubit):
                sign = -sign
        value += term.coefficient * sign
    return float(value)


def _sampled_cost(counts, qubits, hamiltonian, shots, sense):
    if not hasattr(counts, "items"):
        raise TypeError("backend result must expose a counts mapping")
    total, weighted = 0, 0.0
    best_value, best_index = None, None
    for bitstring, count in counts.items():
        if not isinstance(bitstring, str) or len(bitstring) != qubits or any(bit not in "01" for bit in bitstring):
            raise ValueError("backend returned an invalid measurement bitstring")
        if isinstance(count, bool) or not isinstance(count, int) or count < 0:
            raise ValueError("backend returned an invalid measurement count")
        if count == 0:
            continue
        basis_index = int(bitstring, 2)
        value = _diagonal_value(hamiltonian, basis_index)
        total += count
        weighted += value * count
        if best_value is None or (sense == "minimize" and value < best_value) or (sense == "maximize" and value > best_value):
            best_value, best_index = value, basis_index
    if total != shots:
        raise ValueError("backend count total must equal the requested shots")
    return weighted / float(total), best_value, best_index


def optimize_qaoa(cost_hamiltonian, initial_gammas, initial_betas,
                  optimizer, backend, shots=1024, seed=None, sense="minimize"):
    """Optimize a diagonal-Z QAOA objective with explicit caller components.

    The optimizer receives a scalar objective and a flat initial tuple
    containing gammas followed by betas. It must return the same number of
    finite parameters. For maximization the optimizer receives the negative
    sampled expectation; the result retains the original cost sign.
    """
    if not isinstance(cost_hamiltonian, Hamiltonian):
        raise TypeError("cost_hamiltonian must be a Hamiltonian")
    if not cost_hamiltonian.terms:
        raise ValueError("cost_hamiltonian must contain at least one term")
    for term in cost_hamiltonian.terms:
        if any(axis != "Z" for _qubit, axis in term.operators):
            raise ValueError("cost_hamiltonian must contain only I/Z operators")
    gammas = _finite_parameters(initial_gammas, "initial_gammas")
    betas = _finite_parameters(initial_betas, "initial_betas")
    if len(gammas) != len(betas):
        raise ValueError("initial_gammas and initial_betas must have equal lengths")
    if not callable(optimizer):
        raise TypeError("optimizer must be callable")
    _validate_shots_seed(shots, seed)
    _validate_sense(sense)

    run = getattr(backend, "run", None)
    capabilities = getattr(backend, "capabilities", None)
    estimate_resources = getattr(backend, "estimate_resources", None)
    if not callable(run) or capabilities is None or not callable(estimate_resources):
        raise TypeError("backend must expose capabilities, run(), and estimate_resources()")
    backend_name = getattr(capabilities, "name", None)
    max_qubits = getattr(capabilities, "max_qubits", None)
    if not isinstance(backend_name, str) or not backend_name:
        raise TypeError("backend capabilities must expose a non-empty name")
    if isinstance(max_qubits, bool) or not isinstance(max_qubits, int) or max_qubits < cost_hamiltonian.qubits:
        raise ValueError("backend capability limit is smaller than the cost Hamiltonian")

    history, durations = [], []
    best_value, best_index = None, None

    def objective(parameters):
        nonlocal best_value, best_index
        values = _finite_parameters(parameters, "optimizer parameters")
        if len(values) != 2 * len(gammas):
            raise ValueError("optimizer must return exactly one gamma and beta per layer")
        circuit = quantum_approximate_optimization(
            cost_hamiltonian, values[:len(gammas)], values[len(gammas):]
        )
        evaluation_seed = None if seed is None else seed + len(history)
        started = time.perf_counter()
        result = run(circuit, shots=shots, seed=evaluation_seed)
        durations.append(time.perf_counter() - started)
        sampled, local_best, local_index = _sampled_cost(
            getattr(result, "counts", None), cost_hamiltonian.qubits,
            cost_hamiltonian, shots, sense,
        )
        history.append(sampled)
        if local_best is not None and (
            best_value is None
            or (sense == "minimize" and local_best < best_value)
            or (sense == "maximize" and local_best > best_value)
        ):
            best_value, best_index = local_best, local_index
        return sampled if sense == "minimize" else -sampled

    optimized = _finite_parameters(optimizer(objective, gammas + betas), "optimizer result")
    if len(optimized) != 2 * len(gammas):
        raise ValueError("optimizer result must contain one gamma and beta per layer")
    objective(optimized)
    final_circuit = quantum_approximate_optimization(
        cost_hamiltonian, optimized[:len(gammas)], optimized[len(gammas):]
    )
    resource_estimate = estimate_resources(final_circuit)
    return QAOAResult(
        gammas=optimized[:len(gammas)], betas=optimized[len(gammas):],
        value=history[-1], best_sampled_value=best_value,
        best_sampled_basis_index=best_index, evaluations=len(history),
        objective_history=tuple(history), evaluation_durations_seconds=tuple(durations),
        backend_name=backend_name, shots=shots, seed=seed,
        resource_estimate=resource_estimate, sense=sense,
    )


def compare_hybrid_to_classical(result, classical_reference_value):
    if not isinstance(result, QAOAResult):
        raise TypeError("result must be a QAOAResult")
    if isinstance(classical_reference_value, bool) or not isinstance(classical_reference_value, (int, float)) or not math.isfinite(classical_reference_value):
        raise ValueError("classical_reference_value must be finite")
    reference = float(classical_reference_value)
    difference = result.value - reference
    return HybridClassicalComparison(
        quantum_value=result.value, classical_reference_value=reference,
        difference=difference, absolute_gap=abs(difference), sense=result.sense,
    )
