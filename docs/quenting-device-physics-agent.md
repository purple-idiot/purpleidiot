# Quenting Device Physics Specialist — Agent Assignment

**Assignment ID:** `quenting-device-physics-001`  
**Status:** Queued — agent profile and task brief created; execution not dispatched.  
**Target branch:** `quenting/device-physics-engine` (must be created by the workstation controller for an isolated assignment).  
**Product boundary:** Quenting only. Do not modify TACTO, UEIF, or Purple Idiot core.

## Mission

Turn Quenting's current device-model and Hamiltonian foundations into a validated, useful device-physics capability, starting with superconducting transmon-family devices.

## First bounded task

1. Inspect `device_model.py`, `physics.py`, `platform_model.py`, `platform_registry.py`, `reference_data.py`, and existing tests.
2. Produce a gap map separating implemented equations, data contracts, synthetic assumptions, missing physics, and missing experimental validation.
3. Propose the smallest implementable first increment for a transmon model. Consider charging energy, Josephson energy, anharmonicity, frequency, and explicit units/provenance; do not silently infer missing parameters.
4. Add analytic/reference tests only for equations with authoritative, traceable references and clearly stated assumptions.
5. Do not claim a physically validated digital twin without comparison to measured or authoritative device data.

## Operating rules

- Prefer deterministic numerical code and analytic checks. An LLM is optional and is not a runtime requirement.
- No hardware access, network calls, foundry/PDK assumptions, or fabricated measurement data.
- Keep synthetic, published, user-supplied, and measured evidence explicitly distinct.
- Do not add broad dependencies or change public APIs without documenting compatibility.
- Work only in the isolated assignment worktree/branch. Never commit to `main`.
- Report exact files changed, tests run, numerical assumptions, limitations, and unresolved questions.
- Stop and request review before expanding beyond the first bounded increment.

## Acceptance for the first task

A reviewer can trace every proposed equation to a source, reproduce the calculations from explicit inputs, see units and assumptions, and distinguish software correctness from physical validation.

## Dispatch limitation

The current Agent Command Centre M3 supports planning and review, not worker dispatch. This assignment is therefore queued as a durable work brief; it is not represented as a running agent. Dispatch requires the workstation execution/supervision milestone.
