# M27 Creative Screenplay Structure and Formatting — Design Contract

Status: M27 Creative Screenplay Structure and Formatting — complete.

## 1. Goal

Extend the existing Creative module from project/scene storage and basic Fountain export into a structured screenplay authoring model with predictable, standards-oriented Fountain output.

M27 begins with screenplay structure and formatting. It must build on the current CreativeProject, Character, Location, Scene, CreativeService, JSON serialization, and optional AI drafting foundations. It is not a rewrite of the Creative module.

## 2. Existing foundation

The current Creative module already provides:

- `CreativeProject` with title, format, project ID, scenes, characters, and locations.
- Immutable `Character`, `Location`, and `Scene` records.
- Scene-to-project validation for location and character references.
- `CreativeService` operations for project, character, location, scene creation, and optional AI-assisted scene drafting.
- Version-1 JSON project serialization and import/export.
- Basic Fountain export through `export_fountain()`.
- Runtime integration that connects Creative to the AI service only when the AI module is available.

The current Scene model stores a single free-form `content` string. The current Fountain exporter writes the project title, scene headings, and scene content as plain text. M27 adds typed screenplay elements without removing that existing representation.

## 3. Compatibility boundary

M27 must preserve:

- Existing imports and public names in `idiot.creative`.
- Existing `CreativeProject`, `Character`, `Location`, and `Scene` constructor calls.
- Existing project/scene IDs and character/location references.
- Existing `CreativeService` methods and optional AI integration.
- The ability to load every existing version-1 project JSON document.
- Existing scene content exactly as stored; no automatic parsing or rewriting of legacy scene text.
- The existing default Fountain export behavior for scenes that do not use typed screenplay elements.

No changes to the core runtime, AI provider contracts, AI routing, memory, orchestration, or OpenAI/Anthropic adapters are in scope.

## 4. Screenplay element model

M27.2 will add an immutable `ScreenplayElement` value model and a string-backed element type enum. The initial supported element kinds are:

- `action`: descriptive/action text.
- `character`: a character cue preceding dialogue.
- `dialogue`: spoken dialogue.
- `parenthetical`: a parenthetical performance direction.
- `transition`: a screenplay transition such as CUT TO:.

Scene headings remain represented by the existing `Scene.heading` field and are not duplicated as body elements.

Each element stores its kind and text. Character cues may optionally carry a `character_id` reference to a project Character. A cue may use its text directly (for unregistered characters) or resolve its display name from the referenced Character when text is omitted. A character reference on any non-character element is invalid.

Elements are ordered exactly as supplied. The model validates element types, non-empty meaningful text (or a character reference for a cue), and reference ownership when the Scene is added to a project. It does not impose brittle sequence rules such as requiring every character cue to be followed by dialogue; unusual but legitimate screenplay constructions must remain representable.

## 5. Scene integration and legacy content

M27.2 adds an optional `elements` tuple to `Scene`, defaulting to empty. The new field is appended to the existing dataclass fields so current positional and keyword construction remains compatible.

- `Scene.content` remains available and required for backward compatibility.
- Existing scenes with no elements remain legacy free-form scenes.
- When elements are present, they are the structured source for screenplay formatting; the legacy content field is preserved and is not silently parsed, discarded, or rewritten.
- `CreativeService.add_scene()` gains an optional elements argument without changing existing call behavior.
- AI-assisted `draft_scene()` remains unchanged in M27. It continues to create a legacy free-form scene unless the host explicitly supplies structured elements through a separate API.

## 6. Fountain formatting

M27.3 extends `export_fountain()` to format typed elements using Fountain-compatible conventions:

- Scene headings are emitted in uppercase.
- Action and dialogue text preserve authored casing and line breaks.
- Character cues are emitted in uppercase.
- Parentheticals are rendered as parenthetical lines.
- Transitions are emitted in uppercase with Fountain transition alignment syntax.
- Elements remain in their declared order with appropriate blank-line separation.
- Scenes without typed elements retain the existing legacy content rendering.

An optional title-page export mode may be added without changing the existing default output. The initial default remains compatible with current callers and tests. Fountain export is text serialization, not pagination or PDF rendering.

M27 does not introduce a Fountain parser or promise round-trip import from arbitrary third-party Fountain files.

## 7. Serialization and migration

M27.2 introduces Creative project JSON schema version 2 to serialize typed scene elements.

- New exports write schema version 2.
- Imports continue to accept version 1 and version 2.
- Version-1 scenes load with an empty elements tuple and preserve their original content.
- Version-2 scenes serialize element kind, text, and optional character reference.
- Unknown schema versions and malformed element records fail clearly; no silent data loss or best-effort dropping of unknown elements.
- IDs and existing references remain stable across save/load round trips.

No database or external serialization dependency is introduced.

## 8. Validation and testing

- Unit-test each element kind and invalid field combination.
- Test character-reference resolution and rejection of cross-project character references.
- Test mixed structured scenes and legacy free-form scenes in one project.
- Test exact Fountain output for action, cue, dialogue, parenthetical, transition, and multiple scenes.
- Test version-1 import compatibility and version-2 round trips.
- Keep AI optional and verify Creative project operations still work without an AI provider.
- Run the complete repository suite and Python 3.9–3.13 CI matrix.

## 9. Delivery plan

- M27.1: screenplay structure and formatting design contract — complete.
- M27.2: typed screenplay element model, backward-compatible Scene/CreativeService integration, version-2 JSON serialization, and version-1 import compatibility — complete.
- M27.3: Fountain formatting for typed screenplay elements — complete.
- M27.4: validation, documentation, full regression suite, and Python 3.9–3.13 CI review — complete.

Each stage will use a feature branch and reviewed pull request. No stage is complete until tests, CI, API documentation, and roadmap status are reconciled.

## 10. Non-goals

- Character relationships, arcs, or continuity tracking (a later Creative milestone).
- Scene breakdowns, shot lists, storyboards, or camera/lens design.
- Media asset management, image/audio/video generation, or asset pipelines.
- Editing, rendering, PDF pagination, production scheduling, or external production integrations.
- A general-purpose Fountain parser or import of arbitrary Fountain documents.
- Mandatory AI, automatic rewriting of legacy scenes, or provider-specific creative logic.
- Changes to the core runtime or AI provider contracts.
