"""Small reproducible QAOA/MaxCut hybrid workflow example."""
from idiot.quenting import (
    HybridBenchmarkCase, StateVectorBackend, compare_hybrid_to_classical,
    maxcut_hamiltonian, solve_maxcut_bruteforce,
)


def grid_optimizer(objective, initial):
    """Deterministic caller-supplied grid around initial gamma/beta angles."""
    deltas = (-0.15, 0.0, 0.15)
    layers = len(initial) // 2
    candidates = []
    for gamma_delta in deltas:
        for beta_delta in deltas:
            candidate = tuple(
                value + (gamma_delta if index < layers else beta_delta)
                for index, value in enumerate(initial)
            )
            candidates.append((objective(candidate), candidate))
    return min(candidates, key=lambda item: item[0])[1]


def main():
    edges = ((0, 1), (1, 2), (0, 2))
    cost = maxcut_hamiltonian(3, edges)
    classical = solve_maxcut_bruteforce(3, edges)
    case = HybridBenchmarkCase(
        case_id="triangle-maxcut-reference",
        cost_hamiltonian=cost,
        initial_gammas=(0.4,),
        initial_betas=(0.2,),
        optimizer=grid_optimizer,
        backend=StateVectorBackend(),
        shots=2048,
        seed=17,
        repetitions=2,
        sense="maximize",
    )
    report = case.run()
    for result in report.results:
        comparison = compare_hybrid_to_classical(result, classical.cut_value)
        print({
            "sampled_value": result.value,
            "best_sampled_value": result.best_sampled_value,
            "classical_optimum": classical.cut_value,
            "absolute_gap": comparison.absolute_gap,
            "backend": result.backend_name,
            "resource_estimate": result.resource_estimate,
        })


if __name__ == "__main__":
    main()
