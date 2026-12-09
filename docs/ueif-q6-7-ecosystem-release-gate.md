# UEIF Q6.7 — Ecosystem Release Gate

**Status:** In progress  
**Scope:** repeatable adapter release acceptance, compatibility evidence and ecosystem release matrix.

## Release decision

Q6.7 introduces an evidence-based gate for an adapter distribution candidate. The gate joins existing Q6 evidence rather than creating a parallel plugin system:

1. Q6.1 typed adapter authoring contract and explicit registration.
2. Q6.2 disposable conformance report.
3. Q6.3 UEIF API compatibility range.
4. Q6.4 trusted wheel manifest and one-use administrator-controlled distribution plan.
5. Q6.5 language-neutral wire handshake where a foreign runtime is used.
6. CI evidence for the supported Python and MPS optional-extra matrix.
7. Recorded security and license/provenance review references.

A candidate is release-accepted only when every required check passes. Acceptance means the adapter distribution is eligible for the host's release process. It does not mean the EDA tool is installed, the adapter is active, a design has been executed, or engineering/physical sign-off has been achieved.

## Required matrix

| Evidence | Required coverage |
|---|---|
| Python build and test | 3.9, 3.10, 3.11, 3.12, 3.13 |
| MPS optional extras | 3.9, 3.10, 3.11, 3.12, 3.13 |
| UEIF API compatibility | Candidate handshake range includes the host API version and remains on one major line |
| Adapter conformance | Q6.2 report passes protocol, capabilities and lifecycle checks |
| Distribution | One-use plan matches adapter ID, distribution name/version, wheel filename and SHA-256 |
| Installation policy | Administrator required; no network/index access or dependency resolution |
| Security review | Trusted review reference recorded |
| License/provenance review | Trusted review reference recorded |
| CI run | CI run reference recorded |

The default Python matrix is the repository's supported 3.9–3.13 range. A future change to that support policy must update the gate defaults, workflow matrix and documentation together.

## Implementation

src/idiot/eda/release_gate.py provides:
- immutable AdapterReleaseCandidate evidence record;
- immutable per-check and aggregate report types;
- evaluate_adapter_release_gate for identity, compatibility, conformance, pinned distribution, review references and CI matrix evaluation.

The evaluator is deterministic and offline. It does not query GitHub or external review systems; a trusted release coordinator supplies the CI results and review references. Those references remain auditable inputs, not cryptographically verified attestations.

## Security and trust boundaries

- Candidate evidence must be assembled by trusted host/release tooling, never accepted directly from project metadata or an adapter message.
- A passing release gate does not grant installation permission. Q6.4 administrator authorization remains required.
- A passing release gate does not import, instantiate, register or execute an adapter.
- A passing wire handshake does not establish trust or conformance.
- CI success does not imply real EDA execution, correct electrical/physical results, foundry acceptance or product certification.
- Foreign-language process supervision and hard resource limits remain host responsibilities.
- No new runtime dependency, auto-discovery or automatic registration is introduced.

## Acceptance

- Every failed or missing required evidence item blocks release acceptance.
- Candidate identity, handshake, conformance report, distribution manifest and plan must agree.
- The UEIF API range must include the selected host API version.
- Both Python and MPS optional-extra matrices must pass all required versions.
- Security and license/provenance review references must be recorded.
- The report explicitly distinguishes release acceptance from engineering qualification.
