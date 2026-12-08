# UEIF Q2.5.7 — Bounded AI Design / Verify / Correct Orchestration

**Status:** Complete — PR #321 merged  
**Merge commit:** `fb6c1b270037b68b81809fdf51b07aee01b05e18`  
**Scope:** deterministic, bounded orchestration core; durable Studio integration is tracked in Q2.5.8.

## Purpose

Q2.5.7 adds the bounded controller that connects AI-generated engineering proposals to the existing typed AI-to-UEIF gate, registered EDA adapters, job lifecycle and revision-bound evidence.

The AI/host layer may interpret findings and propose a correction. The coordinator enforces the workflow; it does not directly edit design files, run tools, choose executables or approve its own proposals.

## Implemented architecture

```text
AI engineering host
  | typed EDARequest / structured assessment
  v
EngineeringLoopCoordinator
  | revision digest + policy + budget checks
  v
EngineeringActionRegistry
  | human approval for every iteration
  v
EDAService -> explicitly registered adapter -> EDA tool
  |
  v
job state + EDAResult + evidence artifacts
  |
  v
digest-bound EngineeringAssessment
  | pass / correction / blocked / inconclusive
  +--> completed
  +--> new immutable revision -> new proposal -> human approval
  +--> stopped
```

## Public API

The new `idiot.ai.engineering_loop` module provides:

- `EngineeringLoopPolicy`: trusted caps for iterations, jobs and findings per assessment.
- `EngineeringFinding`: normalized severity/code/message with links only to evidence artifacts present in the exact request/result.
- `EngineeringAssessment`: structured outcome tied to exact request and result SHA-256 digests.
- `EngineeringLoopStep` and `EngineeringLoopRun`: immutable-revision iteration history.
- `EngineeringLoopStore` / `MemoryEngineeringLoopStore`: host persistence boundary and an explicitly ephemeral reference store. `SQLiteEngineeringLoopStore` is the durable Studio implementation delivered under Q2.5.8.
- `EngineeringLoopCoordinator`: proposal, approval, dispatch, refresh, assessment, correction, review-package generation and stop-condition enforcement.

The API is re-exported from `idiot.ai`.

## Workflow and gates

1. **Start:** accept a typed `EDARequest` for a design revision with a non-empty immutable content digest. Create a proposal only; do not submit a provider job.
2. **Approve / reject:** require the existing trusted `EngineeringActionRegistry` reviewer authorization. Every loop iteration must use a policy that requires approval.
3. **Execute:** dispatch only through the exact same `AdapterRegistry` and `EDAService` used by the action registry.
4. **Refresh:** rely on the canonical UEIF job lifecycle. Failed, cancelled or unknown provider states stop the loop; success waits for assessment.
5. **Assess:** accept only an `EDAResult` and assessment matching the exact request digest and result digest for the successful job. Evidence references must resolve to the request inputs or provider result outputs.
6. **Converge:** a `pass` completes the loop. A `blocked` or `inconclusive` assessment stops for human action.
7. **Correct:** `needs_correction` permits a new proposal only when the next request stays within the same domain-owned design identity, but has a different revision and content digest. Studio may represent each immutable revision as a distinct project snapshot ID. It is a new approval-gated iteration; previous revisions and results remain unchanged.
8. **Stop:** enforce iteration/job/finding budgets, approval rejection, provider failure, stale/mismatched evidence, repeated revision identity and invalid correction scope.

## Safety and integrity guarantees

- The model cannot approve, execute or bypass the trusted operation registry.
- No direct provider calls, arbitrary shell/Tcl/scripts, executable paths, endpoints, credentials or filesystem paths are accepted by the coordinator.
- Each iteration is bound to one immutable design revision, request digest, proposal, job, result digest and assessment digest.
- A correction never overwrites the prior design revision.
- Provider success means only that the configured provider reported success for the exact request; an AI assessment is not physical sign-off, certification, foundry approval or release authorization.
- Unsupported or unavailable provider state fails closed.
- The default loop policy requires a content digest and caps iterations at 3, jobs at 3 and findings at 100 per assessment.

## Current limitations / next acceptance work

- `MemoryEngineeringLoopStore` is intentionally ephemeral. Q2.5.8 supplies `SQLiteEngineeringLoopStore` and Studio integration; the reference memory store remains useful for tests and embedded hosts.
- The coordinator accepts a typed assessment from the AI/host layer; it does not itself call a model or infer findings from raw reports. The host must ground assessments in provider-native reports and preserve their provenance.
- The core can build a digest-bound review package from host-supplied terminal results, retaining structured findings, revision lineage and artifact digest references. It does not read artifact bytes; byte-level verification must be taken from the host provenance record. Studio presentation and durable audit are Q2.5.8 scope.
- Real KiCad, KLayout, ngspice and OpenROAD tool smoke tests remain separately pending as documented in their adapter milestones.

## Test coverage

The focused test module covers proposal-only start, human approval, dispatch through UEIF, successful convergence, digest-bound review-package generation, correction to a new immutable project snapshot, digest mismatch, evidence-link validation, provider failure, rejection, approval-policy enforcement, restart proposal rehydration, iteration budget and domain boundary enforcement.

Fake adapters validate orchestration behavior only. They do not establish real EDA engine correctness.
