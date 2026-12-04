# Creative Completion Plan

Status: proposed plan for remaining work. The repository already contains substantial Creative foundations; this document distinguishes those foundations from incomplete end-to-end workflows.

## Objective

Complete Purple Idiot Creative as a developer-usable creative production environment. A developer must be able to create a project, design and inspect characters, launch a character in a live host, control it through Python, hear rendered dialogue, build scenes and storyboards, edit media, and export a production.

Creative remains Python-first and provider-neutral. Optional engines and external services must not become mandatory dependencies of the base package.

## Verified baseline

The repository already contains the M27–M34 foundations:

- Structured screenplay elements and Fountain export.
- Character relationships and scene-anchored continuity facts.
- Scene beats, shot design, and storyboard panel data.
- Project-scoped media assets, associations, and storage adapters.
- Non-destructive video/audio timelines.
- Deterministic audio mixing and optional FFmpeg audiovisual export.
- OpenTimelineIO interchange, portable production packages, and a manual DaVinci Resolve handoff.

The Character model already supports name, description, appearance, personality, background, role, behaviour, and stable ID. The repository also includes `CreativeWorkspace`, `FilmCatalog`, `CharacterProfileStudio`, `CharacterRuntime`, `CharacterWorkspaceController`, the local Studio host, Developer Console diagnostics, and a detachable Character Canvas. These are useful foundations, not proof that every end-to-end creator workflow is complete. M35 now adds provider-neutral image-generation contracts and validated generated-image asset handoff to Creative, but there is no concrete image provider or complete Character Studio visual preview/variation/approval workflow. Per-character voice assignment, speech/TTS rendering, and an integrated audio playback host remain outstanding.

## Definition of done

Creative is not complete until all of the following can be demonstrated from a clean installation:

1. A developer installs Purple Idiot and follows a working beginner tutorial.
2. A developer creates a project and a character with structured profile data.
3. The character has inspectable visual references that can be uploaded or generated through an explicitly configured provider.
4. A developer launches the character in a live host and can inspect and control its state through documented Python APIs.
5. The character can produce dialogue using an assigned voice through an explicitly configured speech provider.
6. Rendered speech can be previewed/listened to, saved as a project audio asset, and placed on the existing audio timeline.
7. Scene and storyboard workflows can reference character visual identity and preserve explicit continuity decisions.
8. A complete example can create, launch, control, speak, storyboard, edit, and export a small production.
9. Tests cover success, provider absence, provider failures, invalid state, persistence compatibility, and supported Python versions.
10. Public API docs, tutorials, examples, dependency notes, and the roadmap match the shipped behavior.

## Execution sequence

### C0 — Baseline audit and architecture contract

- Reconcile the existing public Creative APIs, tests, serialization versions, optional dependencies, and host boundaries against the current roadmap.
- Record exact implemented / partial / design-only / missing status for the remaining workflows; do not repeat completed baseline work.
- Define the contracts and boundaries for visual identity, character runtime, visual host, speech rendering, playback, and timeline integration.
- Decide which capabilities belong in Creative and which reusable provider contracts belong in AI.
- Preserve backward compatibility and the dependency-light core.

Acceptance: reviewed architecture contract and a traceable feature/test matrix. No feature is marked complete from a design document alone.

### C1 — Character Studio and visual identity

- Preserve the existing structured Character profile fields and backward-compatible constructors/IDs.
- Build on the M30 project asset lifecycle and the M35 image-generation contract/validated character-image handoff.
- Support explicit upload/import and configured image providers without making them mandatory dependencies.
- Implement Character Studio preview, variations, explicit approval/rejection, approved primary references, alternate views, expressions, costumes, and version history.
- Serialize and validate references without embedding binary image data or credentials in project JSON.

Acceptance: create, inspect, update, persist, reload, and export a character with visual references; tests prove legacy projects still load.

### C2 — Live Character Runtime and host

- Complete and verify the safe lifecycle using the existing `CharacterRuntime` and `CharacterWorkspaceController` foundations: create, launch, pause, resume, inspect, and stop.
- Complete typed state, commands, actions, events, and extension hooks where gaps remain.
- Integrate the Python developer API with the Studio host and Character Canvas so a developer can display the character and inspect/control runtime state.
- Keep model output and character scripts sandboxed by design: never execute arbitrary model-generated Python.
- Make runtime state and persistent story canon distinct; runtime actions must not silently rewrite project canon.

Acceptance: a runnable example launches a character, displays it in the host, changes state through Python, emits events, and shuts down cleanly.

### C3 — Character voice and rendered dialogue

- Define voice profiles and stable per-character voice assignment.
- Define a provider-neutral speech/TTS contract and at least one usable optional adapter.
- Support dialogue text, supported delivery/emotion controls, audio format metadata, and clear capability reporting.
- Store generated audio through the existing asset lifecycle.
- Add a preview/playback host interface and a direct path to place speech on the existing audio timeline.
- Keep speech generation optional; no network call occurs without explicit provider configuration.

Acceptance: launch a character, render a line, listen to the result in the supported host, save it as a project asset, and place it on the timeline.

### C4 — Visual scene and storyboard workflow

- Connect character visual references to scene breakdowns, shots, and storyboard panels.
- Define image-generation requests that carry approved references and explicit shot direction.
- Preserve generated outputs as project assets with provenance and user approval.
- Track costume, appearance, and continuity changes explicitly; never silently replace approved character identity.
- Provide deterministic fallbacks when no image provider is configured.

Acceptance: produce a storyboard sequence whose panels reference the intended character identity and can be reviewed and revised.

### C5 — End-to-end production and developer experience

- Integrate the existing workspace, Character Studio, runtime, Developer Console, and detachable Character Canvas foundations into a complete, tested example from project creation through character launch, dialogue audio, storyboard, timeline, and audiovisual export.
- Add Getting Started, Creative User Guide, Character Studio guide, Runtime SDK guide, Voice guide, storyboard guide, and a runnable cookbook.
- Test documented examples in CI where practical.
- Audit package exports, error messages, optional dependency installation, and Python 3.9–3.13 compatibility.
- Update README, API docs, architecture, changelog, and roadmap only after the corresponding behavior is verified.

Acceptance: an independent Python developer can complete the example from the documentation without undocumented setup or handholding.

## Engineering rules

- Work in small feature branches and reviewed pull requests.
- Each milestone has a design contract, implementation, tests, documentation, and closeout.
- Do not change project serialization without explicit versioning and migration tests.
- Do not add mandatory heavyweight media, image, audio, or UI dependencies to the base install.
- Do not claim visual generation, live display, TTS, or playback exists until a working integration test and developer example prove it.
- Preserve existing screenplay, media, timeline, rendering, and production-package behavior.


## Creator workspace interaction model

The Creative creator experience is a workspace with a task-appropriate live surface, not a fixed form-only UI.

### Character creation flow

1. The developer or creator defines a character through the `Creative.character` domain API: identity, appearance, personality, background, role, and behaviour.
2. A character-model/creation service turns that structured definition into a character representation. It may use configured AI or visual-generation providers, but provider use is explicit and optional.
3. The creator workspace opens the existing Character Canvas automatically as the live visual surface.
4. The canvas displays the current character representation and refreshes as approved profile or visual-reference changes are applied. The current host can display profile state; provider-backed visual generation and its preview workflow remain to be implemented.
5. A prompt/text input is docked at the bottom by default. It accepts creator instructions such as changing hairstyle, clothing, expression, pose, or visual direction. A split-screen layout may show structured character properties beside the canvas.
6. Profile text changes already use reviewable proposals and version history. Extend the same explicit compare, accept, reject, and restore model to visual-reference proposals; generation must never silently mutate canonical character data.

### Surface selection

The workspace selects the presentation surface according to the task:

- Character design and visual iteration: live canvas.
- Dialogue and voice preview: audio player with transcript and playback controls.
- Video or rendered production review: media player.
- Timeline editing: timeline/editor surface with preview.
- Writing and screenplay work: screenplay editor with contextual character/scene panels.

These are composable workspace surfaces backed by stable Creative APIs. The Python domain layer must not depend on a specific frontend framework or embed a browser canvas implementation.

### Architecture boundaries

- `Creative.character` owns the canonical character definition and stable identity.
- Character model/creation services transform structured definitions into visual or behavioural representations using explicitly configured providers.
- The creator workspace owns layout, text input, live preview, selection, and user approval.
- Canvas, audio player, and media player are host capabilities/adapters; they are not fields on the Character data model.
- Generated or uploaded media is registered through the existing project asset lifecycle and associated with the relevant character, scene, or production object.
- UI edits are typed commands/proposals against domain services. They must not mutate canonical state through hidden side effects.
- Provider failure or absence leaves the structured character editable and inspectable; the UI must explain which capability is unavailable.

### Layout behaviour

The default character workspace is a large canvas with a bottom prompt bar. On wider displays, creators may switch to a split layout with character properties on one side and the live canvas on the other. On narrow displays, the properties panel collapses into a drawer or tab. The layout is responsive and does not change the underlying project model.

### Acceptance scenario

A creator opens a new character, enters a structured definition, and sees the character workspace. They type a visual change into the bottom prompt bar. The configured character/visual service returns a proposed update; the canvas previews it. The creator accepts it, and the new visual reference is stored as a project asset and linked to the character. The creator can reload the project and see the same approved reference and profile.

This interaction model is the target for C1 and the creator-workspace foundations in C5. The same task-appropriate surface pattern is reused for audio and video work.
