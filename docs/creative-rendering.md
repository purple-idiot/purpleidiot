# M32 Rendering and Export Workflows — Design Contract

Status: M30 Media Asset Management, M31 Creative Editing Timeline, and all M32 rendering stages (M32.1–M32.5) complete. The optional FFmpeg backend is available without adding a mandatory runtime dependency.

## 1. Goal

Introduce a backend-neutral render/export pipeline that turns an immutable snapshot of a Creative edit sequence into a new video asset. Rendering is an execution workflow, not a mutation of the source sequence or its media assets.

The first M32 release is video-only. Audio tracks remain preserved in the timeline and are reported as not included in the render; audio mixing and final audio output are reserved for M33.

## 2. Existing foundation and audit

The completed foundation includes:
- Project-scoped media asset metadata and associations (M30).
- Provider-neutral AssetStorage and a confined local filesystem implementation (M30).
- Non-destructive rational-time sequences, video/audio tracks, and clips (M31).
- Deterministic timeline validation and schema-v7 persistence (M31).

The repository now includes an optional FFmpeg render backend. The base package has no runtime dependencies and supports Python 3.9–3.13. FFmpeg remains a separately installed host prerequisite; importing the core package does not require or launch it. Rendering engines remain optional adapters, never mandatory core dependencies.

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
- queued → running, succeeded, failed, or cancelled (a fast backend may complete between polls)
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

- M32.1: render pipeline, immutable snapshot, backend/asset-reader contracts, job lifecycle, output handling, and non-goals design contract — complete.
- M32.2: immutable render profile/request/job/status/result records and backend protocols — complete.
- M32.3: timeline validation, snapshot creation, backend coordination, bounded job lifecycle, cancellation, and output registration — complete.
- M32.4: optional isolated local FFmpeg rendering adapter, including confined temporary output, process cancellation, and timing/state regression coverage — complete.
- M32.5: API documentation, integration/regression review, roadmap closeout, and Python 3.9–3.13 CI verification — complete.

## 8. Non-goals

- Audio mixing, mastering, audio effects, or final audio output (M33).
- Transitions, compositing, visual effects, animation, color grading, or proxy generation.
- Media probing, thumbnail generation, waveform extraction, or automatic source-duration discovery.
- Cloud rendering services, remote URL fetching, CDN delivery, or production platform integrations.
- Mandatory FFmpeg, MoviePy, OpenCV, or other media-processing dependencies in the base package.
- Mutating source assets or edit sequences during rendering.
- AI-generated edit decisions or autonomous project mutation.
