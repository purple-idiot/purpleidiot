# Q5.8 — Hybrid QAOA orchestration and benchmarks

## Purpose

Q5.8 connects the Q5.5 QAOA circuit builder with explicit backend sampling, caller-supplied classical optimization, reproducible benchmark repetitions and classical reference comparison. It is a software orchestration layer; it does not select providers or claim quantum advantage.

## Public API

    from idiot.quenting import HybridBenchmarkCase, StateVectorBackend
    from idiot.quenting import compare_hybrid_to_classical, optimize_qaoa

    result = optimize_qaoa(
        cost_hamiltonian,
        initial_gammas=(0.2,),
        initial_betas=(0.1,),
        optimizer=my_optimizer,
        backend=StateVectorBackend(),
        shots=2048,
        seed=17,
        sense="maximize",
    )

The optimizer receives a scalar objective and the flat parameter tuple (gammas followed by betas); it returns the same number of finite values. For maximization, the orchestration passes the negative sampled expectation to the minimizing optimizer while preserving the original sign in the result.

## Result and benchmark evidence

QAOAResult records optimized angles, final sampled expectation, best observed basis-state value/index, objective history, per-evaluation backend-call durations, backend identity, shots, seed, optimization sense and the backend's structural resource estimate.

HybridBenchmarkCase repeats a fully specified run in declared order. When a seed is supplied, repetitions use consecutive seed values and preserve each result separately. HybridBenchmarkReport.as_dict() produces a JSON-compatible versioned report. Timings are observations of the selected software backend and host environment, not predictive hardware latency or cross-machine performance guarantees.

compare_hybrid_to_classical compares the final sampled expectation with an explicit scalar reference. For MaxCut, callers can supply solve_maxcut_bruteforce(...).cut_value; the exact solver remains bounded to 20 vertices. The comparison reports the difference and absolute gap without claiming a speedup.

## Validation and boundaries

- Only diagonal I/Z Hamiltonians are accepted; all-qubit samples estimate the objective.
- Backend, optimizer, initial angles, shot count, seed and minimize/maximize sense are explicit.
- Backend count keys, bit ordering and total shots are validated. Qubit 0 is the least-significant bit.
- Resource estimates are structural/backend-reported; unknown memory estimates remain unknown.
- Repeated benchmark results and durations are retained individually; no confidence interval or statistical inference is invented.
- No automatic parameter optimizer, provider selection, QPU execution, noise mitigation, adaptive shots, wall-clock performance target or quantum-advantage claim is included.

## Example classical comparison

For a weighted MaxCut graph, build maxcut_hamiltonian(vertices, edges), run optimize_qaoa(..., sense="maximize"), and compare the sampled result with solve_maxcut_bruteforce(vertices, edges).cut_value. The classical exact result is a small-instance reference, not a scalable solver.
