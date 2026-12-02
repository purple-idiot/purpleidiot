# M28 Character Relationships and Continuity — Design Contract

Status: M28.5 reliability and compatibility closeout in review.

## 1. Goal

Extend the Creative module with an explicit character relationship graph and a reliable, scene-anchored continuity timeline. The feature must help writers record canon and inspect consistency without silently inventing story facts or inferring chronology from screenplay order.

M28 builds on the existing CreativeProject, Character, Scene, ScreenplayElement, version-2 JSON serialization, and optional AI drafting. It is a domain-model extension, not a rewrite of Creative.

## 2. Existing foundation

The current Creative module provides:

- Project-scoped Character and Location records with stable IDs.
- Scenes with project-validated location and character references.
- Immutable typed screenplay elements for action, character cues, dialogue, parentheticals, and transitions.
- Version-2 JSON exports and version-1 import compatibility.
- Fountain text export for typed and legacy scenes.
- Optional AI-assisted scene drafting through the provider-neutral AI service.

The current Character model has a name, description, and ID. It does not represent relationships between characters or a structured timeline of character facts across scenes.

## 3. Compatibility boundary

M28 must preserve:

- Existing public Creative imports and constructor calls.
- Existing Character, Location, Scene, ScreenplayElement, and CreativeProject IDs and semantics.
- Existing version-1 and version-2 project imports.
- Existing free-form scene content and Fountain export output.
- Optional AI integration; project management and continuity records must work without an AI provider.
- Existing AI providers, runtime, memory, orchestration, and module contracts unchanged.

The project JSON format advances to version 3 for relationship records and version 4 for continuity facts. Version-1, version-2, and version-3 files remain importable; older files load with empty collections for fields they predate.

## 4. Character relationship graph

M28.2 will introduce an immutable `CharacterRelationship` record with:

- A stable relationship ID.
- Source and target character IDs.
- A normalized relationship category: `family`, `romantic`, `friendship`, `professional`, `adversarial`, or `other`.
- A writer-authored label for the specific relationship (for example, sister, mentor, former partner, or rival).
- Optional descriptive context.
- Explicit directionality: directed or mutual.

Relationships are project-scoped edges. Self-relationships and references to characters outside the project are invalid. A mutual relationship is one record whose meaning applies in both directions; a directed relationship describes the source character's relation to the target. The system does not silently create reciprocal edges.

Duplicate relationship edges are rejected deterministically. For mutual edges, the character pair is treated as unordered when checking duplicates; directed edges retain source/target order. Different labels or categories may represent distinct relationships between the same two characters.

Relationships describe the current canonical relationship. Historical changes (such as becoming estranged or reconciling) are represented by continuity facts and explicit story order, not by silently mutating the original edge.

## 5. Character continuity timeline

M28.3 will introduce immutable `CharacterContinuityFact` records anchored to both a project Character and a Scene. Each record contains:

- A stable fact ID.
- Character ID and scene ID.
- A non-empty fact key (for example, `injury.left_hand`, `knows.secret_identity`, or `has_key`).
- A writer-authored string value.
- An explicit non-negative `story_order` integer.

Story order is deliberately explicit and independent of the order in which scenes appear in the screenplay. Flashbacks, parallel timelines, dream sequences, and nonlinear edits make scene-list order an unreliable chronology source. The library must never infer story order from scene position, scene heading, or AI output.

Multiple values for the same character and fact key at different story-order positions represent state changes. Records at the same story-order position with conflicting values are retained as source data and reported by the deterministic continuity validator; the system must not silently choose one.

A continuity fact must reference a Character and Scene belonging to the same project. The system does not infer a character's state in scenes where no fact is recorded.

## 6. Deterministic continuity validation

M28.4 will add a host-invoked validator that reports structured issues without rewriting project data.

Initial checks:

- Conflicting values for the same character and fact key at the same story-order position.
- Dangling character or scene references in imported or manually modified data.
- Duplicate IDs or malformed relationship/fact records.
- Invalid relationship directionality and self-links.

Issues must identify the affected character, scene/fact references, and stable issue code. Validation is deterministic and does not call an AI provider. It does not decide whether a story choice is artistically plausible, infer causality, or flag a changed value at a later story order as a contradiction.

The host remains responsible for presenting issues and allowing the writer to resolve them. Validation never edits or deletes source facts.

## 7. Service and serialization boundary

- Add explicit CreativeService methods to create relationships, add continuity facts, and run continuity validation.
- Keep relationship/fact records project-scoped and validate ownership before insertion.
- M28.2 advances JSON serialization to schema version 3 and adds the relationships array.
- M28.3 advances JSON serialization to schema version 4 and adds the continuity-facts array.
- Version-1 through version-3 imports remain supported and default fields absent from older versions to empty collections.
- Preserve all existing IDs and scene/character references through round trips.
- Unknown schema versions and malformed records fail clearly; no silent dropping or best-effort rewriting.
- No database, external dependency, or new persistence backend is introduced.

## 8. Delivery plan

- M28.1: relationship graph and continuity timeline design contract — complete.
- M28.2: immutable relationship model, project/service integration, validation, and version-3 relationship serialization — complete.
- M28.3: scene-anchored continuity facts with explicit story order and version-4 serialization migration — complete.
- M28.4: deterministic continuity issue reporting, regression tests, and API documentation — complete.
- M28.5: reliability, full regression suite, and Python 3.9–3.13 CI review — in review.

Each stage uses a feature branch and reviewed pull request. No stage is complete until its tests, CI, API documentation, and roadmap status are reconciled.

## 9. Non-goals

- AI-generated relationship graphs or automatic story-canon extraction.
- Automatic story chronology inference from scene order, headings, or dialogue.
- Automatic rewriting, deletion, or resolution of conflicting facts.
- Character arcs, psychology, personality scoring, or plot-quality judgments.
- Scene breakdowns, shot lists, storyboards, media asset management, editing, rendering, or production scheduling.
- Changes to AI provider contracts, Agent behavior, memory, or the core runtime.
