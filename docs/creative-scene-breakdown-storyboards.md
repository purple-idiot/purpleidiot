# M29 Scene Breakdown, Shot Design, and Storyboards — Design Contract

Status: M29.3 scene breakdown validation implementation in review.

## 1. Goal

Extend the Creative module from screenplay scenes into structured scene breakdowns, shot design, and text-first storyboard planning.

M29 builds on the current Scene, ScreenplayElement, Character, Location, character-relationship, continuity-fact, and Fountain-export foundations. It must preserve the screenplay as the source narrative and add production-planning structure without turning Creative into a media-file manager or renderer.

## 2. Existing foundation

The current Creative module provides:

- Project, character, location, and scene models with stable IDs.
- Typed screenplay elements for action, character cues, dialogue, parentheticals, and transitions.
- Scene-anchored character references and continuity facts with explicit story order.
- A project-scoped character relationship graph and deterministic continuity validation.
- Version-4 JSON serialization with version-1 through version-3 import compatibility.
- Fountain text export that preserves legacy free-form scenes.
- Optional AI-assisted scene drafting; all project and production-planning data must remain usable without an AI provider.

The current Scene has screenplay heading/content and typed screenplay elements, but no first-class beat breakdown, shot list, or storyboard panel model.

## 3. Compatibility boundary

M29 must preserve:

- Existing public Creative imports and constructors.
- Existing project, character, location, scene, relationship, continuity-fact, and screenplay-element IDs.
- Existing version-1 through version-4 project imports.
- Existing Fountain output for both legacy and typed screenplay scenes.
- Existing AI-optional behavior and all current provider/runtime contracts.
- Existing continuity facts and story-order semantics.

The project JSON format advances to version 5 when beat, shot, and storyboard structures are introduced. Version-1 through version-4 documents remain importable; older scenes load with empty beat and shot collections.

## 4. Scene breakdown model

M29.2 introduces an immutable `SceneBeat` record nested in the owning Scene's ordered `beats` tuple.

Each beat contains:

- A stable beat ID.
- A concise, non-empty writer-authored description of the beat.
- Optional dramatic purpose/context.
- Optional project Character IDs participating in the beat.

The order of the tuple is authoritative. The model does not infer beats from screenplay paragraphs, dialogue, or AI output. Character references must belong to the owning project. Existing scene content and screenplay elements remain unchanged.

## 5. Shot design model

M29.2 introduces an immutable `Shot` record nested in the owning Scene's ordered `shots` tuple.

Each shot contains:

- A stable shot ID.
- A normalized shot type: `establishing`, `wide`, `medium`, `close_up`, `extreme_close_up`, `over_the_shoulder`, `point_of_view`, `insert`, `aerial`, or `other`.
- A non-empty visual/coverage description.
- Optional framing, camera angle, and camera movement notes.
- An optional reference to a SceneBeat in the same Scene.
- An ordered tuple of storyboard panels.

Shot and beat tuple order is authoritative. A shot's beat reference, when present, must resolve within the same scene. Shot design is descriptive planning data; it does not generate camera commands, lens metadata, production schedules, or rendered media.

## 6. Storyboard panel model

M29.2 introduces an immutable `StoryboardPanel` record nested in its owning Shot's ordered `storyboard_panels` tuple.

Each panel contains:

- A stable panel ID.
- A non-empty visual description of the frame.
- Optional director/artist notes.

Panels are text-first planning records. They do not contain image bytes, arbitrary local file paths, remote image URLs, generated image IDs, or asset-library references. M30 Media Asset Management owns asset identity, storage, and lifecycle. M29 may include an optional image-generation prompt field only if a later reviewed design explicitly establishes a safe, provider-neutral contract; it is not part of this initial scope.

## 7. Scene integration and validation

- Add optional `beats` and `shots` tuples to Scene, defaulting to empty.
- Append new fields to the end of existing Scene fields to preserve positional constructor compatibility.
- Validate element record types and unique IDs within each scene/shot.
- Validate beat character references against project characters.
- Validate shot-to-beat references within the same scene.
- Preserve tuple declaration order exactly.
- Do not impose story grammar such as requiring every beat to have a shot or every shot to have a storyboard panel.
- Fountain screenplay export remains focused on screenplay text and does not silently append production breakdown data.

## 8. Serialization and migration

- Advance project JSON exports to schema version 5.
- Version-5 scenes include ordered `beats` and `shots` arrays; each shot includes its ordered `storyboard_panels` array.
- Version-1 through version-4 project documents remain importable; missing breakdown collections default to empty.
- Preserve all existing IDs, relationships, continuity facts, screenplay elements, and scene content across round trips.
- Unknown schema versions, malformed records, duplicate IDs, and dangling references fail clearly; no silent dropping or rewriting.
- No database or external serialization dependency is introduced.

## 9. Delivery plan

- M29.1: scene breakdown, shot design, and storyboard design contract — complete.
- M29.2: immutable SceneBeat, Shot, and StoryboardPanel models; Scene integration; version-5 serialization and migration — complete.
- M29.3: project/service validation, shot-to-beat integrity, and stable ordering regression tests — in review.
- M29.4: API documentation, architecture updates, and full regression review — planned.
- M29.5: reliability and Python 3.9–3.13 CI closeout — planned.

Each stage uses a feature branch and reviewed pull request. No stage is complete until tests, CI, API documentation, and roadmap status are reconciled.

## 10. Non-goals

- Image generation or image-file storage.
- Media asset libraries, remote URLs, file paths, uploads, or asset lifecycle.
- PDF rendering, page layout, animatics, video editing, or production scheduling.
- Camera hardware control or automated lens/camera commands.
- AI-generated scene breakdowns or autonomous shot selection.
- Changes to screenplay text, Fountain output, character continuity, AI providers, memory, orchestration, or the core runtime.
