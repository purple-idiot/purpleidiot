# UEIF Q2.6.4 — Cross-Domain Isolation and Lifecycle Regression

**Status:** Regression tests implemented in branch `ueif/q2-6-4-isolation-lifecycle-regression`; CI verification pending.

## Domain separation

UEIF remains domain-neutral. TACTO owns product requirements, product revisions and source records. Quenting owns quantum/physical design identity, logical netlists and geometry-export records. The Studio bridges create separate UEIF projects with their own domain and immutable design references.

The new Studio integration test creates one TACTO project and one Quenting project, then deliberately uses the same artifact ID in both manifests with different bytes. It verifies:
- the project IDs and domain identities remain distinct;
- an artifact registered only to TACTO cannot be selected from the Quenting project;
- the same artifact ID can refer to different immutable content in each project without cross-reading;
- each provider validation receives the digest belonging to the selected project's artifact;
- both project manifests and artifact bytes remain independently readable after Studio restart.

This proves project-scoped manifest ownership and selection, not a shared global artifact namespace.

## Wrong-domain and integrity rejection

Additional tests mutate a stored TACTO manifest so its top-level domain disagrees with its design_ref.domain. The Studio validation path must reject the manifest before calling the adapter.

A native artifact tamper test overwrites the content-addressed object after attachment. Both direct artifact reading and adapter validation must fail the SHA-256/size integrity check. The adapter must not receive the invalid artifact.

## Lifecycle coverage already present

The existing engineering-loop tests cover:
- proposal-only start and human approval before provider dispatch;
- rejection without provider side effects;
- restart recovery of an approved proposal with host re-authorization;
- fail-closed behavior when the host authorizer is missing or trusted action policy changes;
- provider/dispatch failure stopping without an AI assessment;
- correction requiring a new immutable revision and content digest;
- rejection of correction across project domain or design identity;
- correction on a new immutable project snapshot for the same design;
- exact request/result digest matching and evidence reference validation;
- SQLite persistence of request, assessment, result lineage and append-only audit events across restart;
- owner-scope isolation and tamper detection of durable loop snapshots.

The Studio integration suite also covers engineering-loop execution, review evidence and restart persistence.

## Boundaries and remaining acceptance

These are deterministic software regression tests using fake adapters and synthetic fixture bytes. They are not real provider smoke tests, native file-format validation, PDK qualification, foundry sign-off or fabrication approval.

Q2.6.1 still needs actual TACTO-owned native bytes connected from its authoritative product/CAD store. Q2.6.2 still needs a real Quenting GDSII/OASIS writer and compatible PDK/tool validation. Q2.6.3 still needs the host-side executable preflight and actual native-input smoke runs on the target EDA host.

The Q2.6.4 exit decision must therefore distinguish software regression coverage from live-tool qualification and record unavailable tools/dependencies as Blocked.
