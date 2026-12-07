# Q6.8 — Integrated Compiler/QEC Release Gate

Status: Verified — PR #236 merged as `1dfe5b585931a19711cbf56cf0fdc5966f28c828`  
Scope: end-to-end software acceptance of Q6.1–Q6.7 compiler and QEC components.

## Integrated acceptance flow

The Q6.8 synthetic fixture runs a reproducible path through the already-implemented public APIs:

1. Build a small source circuit and convert it to the versioned compiler IR.
2. Serialize/deserialize the IR, verify its digest, and run an explicitly supplied identity pass with provenance.
3. Compile the resulting circuit for a caller-declared target profile.
4. Revalidate the compiled gate set, coupler connectivity and directed CX orientation.
5. Compare source and compiled statevectors using pure-state fidelity (global-phase insensitive).
6. Produce a schedule from caller-supplied gate durations and a declared time unit; verify the schedule against the target profile.
7. Compare source/candidate circuits using caller-supplied gate error rates and provenance.
8. Extract an ideal terminal syndrome from a synthetic bit-flip case, call an explicitly supplied fixture decoder, and validate its correction proposal.
9. Estimate logical resources using the explicit caller-calibrated Q6.6 model.
10. Assemble the component reports into deterministic canonical JSON evidence and verify repeatability.

## Acceptance evidence

- `tests/test_quenting_q6_8_release_gate.py` covers IR round-trip/pass provenance, target compatibility, semantic fidelity, deterministic scheduling, explicit noise-model provenance, syndrome/decoder integration, logical-resource model output, canonical evidence reproducibility and correction bounds.
- The fixture uses only synthetic data and caller-declared model inputs.
- PR CI [#47803174628](https://github.com/purple-idiot/purpleidiot/actions/runs/47803174628) passed all ten jobs across Python 3.9–3.13 and MPS optional extras, including unit tests and wheel/sdist packaging audits.
- Post-merge main CI [#47803408705](https://github.com/purple-idiot/purpleidiot/actions/runs/47803408705) passed all ten jobs.
- Quenting tracker deployment [#47803408656](https://github.com/purple-idiot/purpleidiot/actions/runs/47803408656) succeeded.
- Q6.8 acceptance is complete; this is the final numbered Q6 checkpoint. No Q6.9 is planned.

## Release boundary and non-claims

This gate establishes software integration and deterministic evidence for the tested APIs. It does not establish physical QPU execution, hardware calibration, decoder optimality, repeated-round/noisy syndrome performance, logical error suppression, a universal surface-code threshold, fault-tolerant operation, vendor compatibility or external qualification. No default target, gate duration, noise rate or code-model coefficient is inferred. The fixture decoder is intentionally synthetic and must not be treated as a production decoder.

## Exit criteria

Q6.1–Q6.8 are accepted only when the integrated tests and full CI/package matrix pass, documentation and tracker evidence are reconciled, and post-merge main CI plus tracker deployment succeed. Q6.8 is the final numbered Q6 checkpoint; no Q6.9 is planned.
