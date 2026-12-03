# Creative Character Runtime and Host Contract

## Purpose

The Character Runtime is the provider-neutral execution boundary for presenting and
interacting with a Creative character in an authoring application. It connects the
existing Creative domain and persistence layer to host-provided visual surfaces and,
optionally, media-generation capabilities.

This contract is intentionally independent of a specific UI framework, image
provider, model vendor, or desktop/web application.

## Existing foundations

The runtime builds on the existing public Creative API:

- `Character` is the canonical domain identity and profile. Its identity and profile
  fields remain domain data; UI state and provider state do not belong on the model.
- `CreativeProject` owns project characters and media-asset metadata.
- `CreativeWorkspace` persists and reopens the project.
- `CharacterProfileStudio` manages reviewable profile proposals, previews,
  acceptance, rejection, version history, and restore operations.
- Creative asset storage owns imported media bytes; project assets retain metadata
  and associations.

The runtime must reuse these foundations rather than create a competing character,
project, or asset model.

## Responsibilities and boundaries

### Character runtime

The runtime coordinates a selected character's authoring session. It may:

- resolve the character from the active Creative project;
- expose a read-only snapshot suitable for a host surface;
- expose current profile/version state and pending proposals;
- request a profile proposal through CharacterProfileStudio;
- expose preview, accept, reject, and restore operations by proposal/version ID;
- report available capabilities and unavailable optional services.

It must not silently mutate canonical profile fields in response to a prompt.
Canonical profile changes continue to flow through the explicit proposal and
acceptance lifecycle.

### Host surface

A host surface is an application-owned presentation adapter. It is responsible for
rendering a character canvas, property panel, prompt input, comparison view, and
other interaction controls in the host's chosen UI technology.

The Python Creative domain package must not depend on a browser, Flutter, Qt,
Tk, or another UI toolkit. The host receives runtime snapshots and invokes runtime
operations; it owns layout, rendering, navigation, and user interaction.

When a character-creation workflow completes, the host may open or focus the
character surface automatically. That navigation behavior belongs to the host
integration, not to the `Character` model or persistence layer.

### Optional generation providers

Image, video, audio, and language-model providers are optional capabilities.
The runtime must remain usable for inspection and manual profile editing when no
provider is configured.

Provider adapters must be replaceable and capability-described. Core runtime
contracts must not expose vendor SDK types, credentials, or provider-specific
request/response objects. A missing provider must produce an explicit unavailable
capability/result, not prevent project loading or character inspection.

## Authoring lifecycle

The intended interaction is:

1. The host opens a character session using a character ID in an active project.
2. The runtime returns a stable snapshot of canonical profile data, version state,
   and available capabilities.
3. The user edits properties directly or enters a natural-language change request.
4. A prompt-driven request is interpreted by an optional provider or host-side
   service and converted into a validated profile proposal.
5. The host previews and compares the proposal with the canonical profile.
6. The user explicitly accepts or rejects the proposal.
7. On acceptance, CharacterProfileStudio updates canonical profile data and records
   version history; the workspace is saved by the owning application workflow.
8. Generated or uploaded media is registered through the existing asset lifecycle
   and associated with the character or relevant production entity.
9. Reopening the workspace restores canonical character data and accepted history.

A proposal is not an accepted profile. Previewing, generating, or displaying a
candidate must not alter canonical project data.

## Initial runtime contract

The first implementation should provide small, typed, provider-neutral contracts
for:

- a character-session snapshot (project/character identity, profile snapshot,
  current version, pending proposal summaries, and capability status);
- a runtime service that opens a session and delegates proposal lifecycle actions;
- a host adapter protocol that can receive session updates and capability changes;
- explicit result/error types for missing characters, unavailable capabilities,
  invalid proposals, and stale session state.

The Python package does not include a concrete graphical canvas or web server.
The host application implements those surfaces against the controller and
CharacterHostAdapter callbacks. Image-generation implementations and vendor SDKs
remain optional provider integrations.

## Consistency and safety

- Character IDs are the stable references; display names are not identifiers.
- A runtime session is scoped to one project and one character.
- Every proposal operation must use the existing CharacterProfileStudio validation
  and stale-revision protection.
- Runtime snapshots must not expose mutable references that allow callers to bypass
  the proposal lifecycle.
- Provider output is untrusted input and must be validated before proposal creation.
- A failed proposal or provider call must leave canonical character data unchanged.
- Persistence remains the responsibility of the CreativeWorkspace/application
  workflow; opening a runtime session must not unexpectedly write project files.
- No provider credentials or media binaries are stored in runtime snapshots.

## Delivery sequence

- **C2.1 — Runtime and host contract:** document and implement the provider-neutral
  session, capability, result, and host-adapter contracts with focused tests.
- **C2.2 — Character runtime service:** integrate project lookup and
  CharacterProfileStudio proposal lifecycle without bypassing canonical validation.
- **C2.3 — Host integration seam:** provide an application-facing controller for
  automatic character-session activation after creation and delegated authoring actions.
- **C2.4 — Provider adapter seam:** define optional generation request/result
  contracts and capability reporting without selecting a vendor.
- **C2.5 — Reliability and compatibility:** persistence, stale-session, unavailable
  provider, and Python 3.9–3.13 regression coverage.

The Python host-integration seam is implemented by CharacterWorkspaceController.
A concrete visual canvas remains an application-level deliverable; no graphical
frontend is included in this Python package.
