# M31 Creative Editing Timeline — Design Contract

Status: M30 Media Asset Management and M31 Creative Editing Timeline complete (M31.1–M31.5).

## 1. Goal

Introduce a non-destructive editing timeline that assembles existing Creative media assets into editable sequences. A sequence contains ordered tracks; tracks contain clips that reference project assets and define source ranges and timeline placement.

M31 provides structured editing data and deterministic operations. It does not decode, transform, render, or export media bytes.

## 2. Existing foundation and boundaries

M31 builds on the completed Creative project, screenplay, character relationship, continuity, scene breakdown, storyboard, schema-v6 asset catalogue, provider-neutral storage protocol, and explicit asset lifecycle.

Timeline clips reference stable project asset IDs. They do not contain file paths, storage keys, URLs, or binary content. Existing scenes, screenplay elements, beats, shots, storyboard panels, Fountain export, asset metadata, storage behavior, and schema-v1–v7 imports remain compatible. Schema-v8 adds optional audio mix controls with neutral defaults.

The timeline is an editing/production view, not a replacement for screenplay scene order or storyboard shot order. AI remains optional and is not involved in deterministic editing operations.

## 3. Timeline model

The first version introduces four immutable records:

- TimelineTime: a non-negative rational number of seconds represented by integer numerator and positive integer denominator. Values normalize to lowest terms. Floating-point time is not persisted.
- Sequence: a named project-level edit sequence with a rational frame rate (frame_rate_numerator / frame_rate_denominator) and an ordered collection of tracks.
- Track: a named, typed (video or audio) ordered collection of clips.
- TimelineClip: a stable clip ID, project asset ID, non-negative timeline start, and source-in/source-out positions. The clip's timeline duration is derived from source_out - source_in; it is not independently mutable.

A sequence frame rate is rational so common fractional rates such as 30000/1001 can be represented exactly. Timeline and source positions use rational seconds to avoid floating-point drift and to allow audio and video sources to share a common timeline clock.

Tracks are ordered by their position in the sequence. Clips on a track are ordered by timeline start. Video clips on the same track must not overlap. Audio clips may overlap on the same track to support layering and crossfades; clip ordering remains deterministic by timeline start and stored order. This supports basic multi-track assembly while leaving transitions and compositing to later milestones.

Video tracks accept image and video assets. Audio tracks accept audio assets. A clip must reference a media asset in the same project and its category must be compatible with the track.

## 4. Editing operations

M31 exposes explicit deterministic operations:
- Create a sequence with a declared rational frame rate.
- Add a video or audio track.
- Insert a clip with an asset ID, source range, and timeline start.
- Move a clip to a new timeline start.
- Trim a clip by changing its source-in/source-out range.
- Remove a clip, track, or sequence only through an explicit operation.

Operations preserve stable IDs and track/sequence order. Invalid operations fail without partially mutating project state. No operation modifies the source asset. Ripple editing, transitions, effects, speed changes, and clip compositing are deferred.

## 5. Validation

Validation is deterministic and non-mutating. It reports:
- Invalid or duplicate sequence, track, and clip IDs.
- Invalid rational time values and frame rates.
- Missing asset references or assets outside the project.
- Incompatible asset category and track type.
- Negative positions, empty/reversed source ranges, and overlapping clips on one track.
- Malformed nested records and ordering violations.

The validator does not repair, reorder, delete, or infer edit decisions. It does not inspect binary media duration; source-out bounds cannot be verified until a separately reviewed media-probing capability exists.

## 6. Serialization and compatibility

The project schema advances from version 6 to version 7 when sequence models are implemented. Versions 1–6 remain importable and load with an empty sequence collection. Version-7 project documents require a sequences array.

Timeline serialization stores rational times as integer numerator/denominator pairs. It never stores floating-point timestamps, binary media, absolute paths, credentials, or temporary URLs.

## 7. Delivery plan

- M31.1: editing timeline model, rational timebase, operations, validation, compatibility, and non-goals design contract — complete.
- M31.2: immutable sequence/track/clip models, project integration, and schema-v7 serialization — complete.
- M31.3: deterministic non-destructive insert, move, trim, and remove operations — complete.
- M31.4: timeline integrity validation and asset-reference regression coverage — complete.
- M31.5: API documentation, full Creative regression review, and Python 3.9–3.13 CI closeout — complete.

Each stage uses a feature branch and reviewed pull request. No stage is complete until tests, CI, API documentation, and roadmap status are reconciled.

## 8. Non-goals

- Video/audio decoding, transcoding, proxy generation, thumbnails, waveforms, or metadata probing.
- Rendering, export jobs, compositing, transitions, effects, color grading, or animation.
- Audio mixing, automation, mastering, or synchronization to external timecode.
- Cloud storage, remote URL fetching, CDN delivery, or external production service integrations.
- Browser editing UI, collaboration, permissions database, or project scheduling.
- Automatic edit decisions, AI-generated cuts, or autonomous timeline mutation.
- Changes to screenplay canon, continuity facts, storyboard text, or M30 asset storage semantics.
