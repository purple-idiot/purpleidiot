# Q7.5 — DRC/LVS Adapter Contracts

Status: Verified — PR #247 merged as `9f9bbefe7157d4718968e6416fd881d407e11c5e`.  
Scope: explicit provider-neutral DRC/LVS execution requests, result validation and reproducible evidence references.

## Public API

- `EDAArtifact`: immutable report/log reference with media type, location and SHA-256 digest.
- `EDARunRequest`: explicit DRC or LVS request bound to a design revision, exact PDK manifest digest, layout digest, optional/required netlist digest, DRC rule-deck digest and caller options.
- `EDAAdapterCapabilities`: explicit adapter ID/version, underlying tool name/version and supported operations.
- `EDAAdapter`: provider protocol exposing capabilities and `run(request)`.
- `EDARunResult`: provider-reported status, violation count, tool identity, request digest, report/log artifacts and metadata.
- `EDARunner`: invokes only the supplied adapter and validates the result against the request and declared capabilities.
- `EDARunReport`: stable acceptance/pass distinction, request/result digests, evidence references and fail-closed errors.

## Contract and status semantics

- DRC requires a non-empty, valid design-rule deck bound to the exact supplied PDK manifest. LVS requires explicit layout and netlist digests. Both require a validated PDK manifest and explicit design identity/revision.
- No adapter is discovered, installed, selected or substituted implicitly. The caller supplies exactly one adapter instance.
- Adapter and tool identity/version, supported operation, request digest and operation must match exactly.
- Statuses are `passed`, `violations`, `failed`, `cancelled` and `unknown`. A `violations` result is accepted as a valid execution report but is never a pass. Failed, cancelled and unknown statuses are never passes.
- Completed pass/violation results require a report artifact; every provider result requires at least one log artifact. Artifacts carry caller/provider-supplied locations and SHA-256 digests.
- A provider exception, unsupported operation, malformed result or identity/digest mismatch fails closed. No fallback adapter or inferred success is allowed.

## Reproducibility and trust boundary

The request digest covers operation, design identity/revision, PDK manifest digest, layout/netlist digests, rule-deck digest and canonical caller options. The result digest covers the provider identity, status, violation count, summaries, metadata and artifact references. These hashes make declared records stable and tamper-evident after capture; they do not authenticate the provider, verify artifact bytes or prove that the named tool actually ran.

## Explicit limitations

This is a software adapter contract only. It does not ship a DRC/LVS engine, parse vendor report formats, launch subprocesses, access a foundry PDK, verify geometry/electrical rules, authenticate artifacts, or provide foundry sign-off/manufacturing qualification. A provider-reported pass remains provider-reported evidence.

## Tests

`tests/test_quenting_q7_5_eda_adapters.py` covers explicit DRC/LVS paths, PDK/deck binding, missing LVS netlist, status semantics, unsupported operations, request-digest mismatch, provider exceptions, required report/log evidence and malformed artifacts.


## Acceptance evidence

- PR CI [#47812315724](https://github.com/purple-idiot/purpleidiot/actions/runs/47812315724) passed all ten jobs.
- Post-merge main CI [#47812531553](https://github.com/purple-idiot/purpleidiot/actions/runs/47812531553) passed all ten jobs across Python 3.9–3.13 and MPS optional extras.
- Quenting tracker deployment [#47812531583](https://github.com/purple-idiot/purpleidiot/actions/runs/47812531583) succeeded.
