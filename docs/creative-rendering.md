# M32 Rendering and Export Workflows — Design Contract

Status: M30 Media Asset Management, M31 Creative Editing Timeline, and M32.1–M32.2 rendering design/contracts complete; M32.3 coordinator implementation in review.

## 1. Goal

Introduce a backend-neutral render/export pipeline that turns an immutable snapshot of a Creative edit sequence into a new video asset. Rendering is an execution workflow, not a mutation of the source sequence or its media assets.

The first M32 release is video-only. Audio tracks remain preserved in the timeline and are reported as not included in the render; audio mixing and final audio output are reserved for M33.

## 2. Existing foundation and audit

The completed foundation includes:
- Project-scoped media asset metadata and associations (M30).
- Provider-neutral AssetStorage and a confined local filesystem implementation (M30).
- Non-destructive rational-time sequences, video/audio tracks, and clips (M31).
- Deterministic timeline validation and schema-v7 persistence (M31).

The repository currently has no render backend, FFmpeg integration, media decoding library, or runtime media-processing dependency. The base package has no runtime dependencies and supports Python 3.9–3.13. M32 must preserve that property: rendering engines are optional adapters, never mandatory core dependencies.

## 3. Render request and snapshot

A render request is an immutable snapshot containing:
- The selected edit sequence, including its rational frame rate and ordered tracks/clips.
- A render profile with output container, video codec, width, height, and optional rational output frame-rate override.
- An immutable manifest for every referenced source asset: asset ID, storage provider ID, opaque storage key, checksum, byte size, and MIME type where known.

The coordinator validates the sequence before submission and captures the manifest at submission time. Later timeline edits or asset replacement must not silently change an already-submitted render. The previous M30 asset object remains available until explicit cleanup, allowing a host resolver to open the captured storage reference.

No absolute paths, credentials, temporary URLs, or binary bytes are embedded in the request.

## 4. Backend and asset access contracts

M32 defines a RenderBackend protocol with:
- submit(request, asset_reader) returning an opaque backend handle.
- get_status(handle) returning a normalized job state, progress, and optional diagnostic.
- cancel(handle) requesting cooperative cancellation.
- open_output(handle) returning a caller-owned binary stream only after successful completion.

The AssetReader contract opens a captured asset reference using provider ID and opaque storage key. A backend never receives a CreativeProject object, arbitrary filesystem paths, or direct access to project mutation APIs.

The host owns provider resolution and authorization. The backend owns its temporary files and execution environment. The coordinator registers a successful output as a new video asset through the M30 asset lifecycle; source assets are never overwritten.

## 5. Job lifecycle

Normalized states are queued, running, succeeded, failed, and cancelled.

Allowed transitions:
- queued → running or cancelled
- running → succeeded, failed, or cancelled
- terminal states do not transition

Progress is optional, bounded to 0–100, and monotonic while a job is running. Cancellation is cooperative; a backend must report the terminal state it actually reached. Failure diagnostics are bounded and must not expose credentials or local paths.

Render job state is operational metadata, not canonical Creative project content. M32 does not advance the project schema for job status. Hosts may persist job records in a separate job store.

A retry is a new job with a new request/handle. The coordinator does not replay a partially completed backend job or assume rollback of external side effects.

## 6. Output handling

A successful backend output is exposed as a binary stream. The host registers it as a new video MediaAsset using CreativeService.import_asset, allowing the existing storage adapter to calculate size and SHA-256 and preserve project-scoped metadata.

The output is a separate asset with a new ID. It is not automatically associated with a scene or storyboard panel, and it does not replace source assets. Hosts may explicitly associate the output with a sequence/project after registration.

M32 video-only output must report that audio tracks were not rendered. It must not silently imply that audio is present.

## 7. Delivery plan

- M32.1: render pipeline, immutable snapshot, backend/asset-reader contracts, job lifecycle, output handling, and non-goals design contract — in review.
- M32.2: immutable render profile/request/job/status/result records and backend protocols — complete.
- M32.3: timeline validation, snapshot creation, backend coordination, and bounded job lifecycle — implementation in review.
- M32.4: optional isolated local rendering adapter, only if a supported executable/runtime can be detected and safely configured; no base dependency.
- M32.5: API documentation, integration/regression review, and Python 3.9–3.13 CI closeout.

## 8. Non-goals

- Audio mixing, mastering, audio effects, or final audio output (M33).
- Transitions, compositing, visual effects, animation, color grading, or proxy generation.
- Media probing, thumbnail generation, waveform extraction, or automatic source-duration discovery.
- Cloud rendering services, remote URL fetching, CDN delivery, or production platform integrations.
- Mandatory FFmpeg, MoviePy, OpenCV, or other media-processing dependencies in the base package.
- Mutating source assets or edit sequences during rendering.
- AI-generated edit decisions or autonomous project mutation.


## 9. M32.3 coordinator implementation

The default `RenderCoordinator` now provides an in-memory orchestration layer over the M32.2 contracts:

- `build_request` validates the project timeline, selects one sequence, and captures an immutable asset manifest from its referenced project assets.
- Assets without captured storage provider/key references are rejected before backend submission.
- Audio clips are retained in the captured sequence and surfaced as an explicit video-only render warning; the backend remains responsible for ignoring audio during M32.
- `submit` creates a queued job and binds it to the immutable request and opaque backend handle.
- `refresh` normalizes backend status, enforces the documented state transitions and monotonic progress, and bounds/sanitizes diagnostics.
- `cancel` requests cooperative backend cancellation and then reads the backend's authoritative state.
- `finalize` is allowed only after success and imports the backend output as a new video asset through `CreativeService.import_asset`. Repeated finalization within the same coordinator returns the same result.

The coordinator's default job/request/result registry is process-local and is not a durable queue. Hosts requiring restart recovery must persist operational job records in a separate job store and rehydrate them under their own authorization boundary. No render engine, scheduler, database, or new runtime dependency is introduced by M32.3.
