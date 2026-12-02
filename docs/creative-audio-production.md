# M33 Audio Production — Design Contract

Status: M33 Audio Production complete (M33.1–M33.5). M32 rendering and export is complete.

## 1. Goal

Add provider-neutral audio production to the Creative pipeline so a project can organize dialogue, music, ambience, and sound effects; edit audio non-destructively; mix supported tracks; and export a synchronized audiovisual master.

M33 builds on the existing project-scoped media catalogue (M30), rational-time edit timeline (M31), and render request/coordinator/backend boundary (M32). Audio remains optional: projects without audio continue to work, and importing the Creative package must not require an audio executable, codec library, or hosted service.

## 2. Existing foundation and constraints

The current model already supports:
- Audio as a MediaAsset category.
- Audio timeline tracks alongside video tracks.
- Audio clips with rational timeline start and source in/out times.
- Project-scoped storage references and explicit asset lifecycle operations.
- Video rendering through an optional FFmpeg backend.

M32 established the optional video-rendering foundation. M33 extends it with non-destructive audio editing, deterministic mixing, and synchronized audiovisual export while preserving explicit video-only rendering.

M33 must preserve Python 3.9–3.13 compatibility and the dependency-light core. FFmpeg may be used as an optional executable-backed adapter; it is not a mandatory Python dependency. No implicit network fetching, cloud storage, or media SDK installation is permitted.

## 3. Audio asset and metadata policy

Audio bytes remain in the existing M30 storage adapters. Creative owns metadata and project associations, not binary decoding or waveform bytes.

The existing MediaAsset fields remain the source of truth for stable identity, category, MIME type, size, checksum, provider, and opaque storage key. M33 may add validated audio-specific metadata only when it is useful and portable, such as declared duration, sample rate, channel count, and codec. Such metadata is descriptive until verified by an explicit probe operation; it must not be inferred from filenames or trusted as proof of file content.

No absolute paths, credentials, signed URLs, or embedded binary content may be added to project JSON.

## 4. Non-destructive audio editing model

Audio editing remains represented by immutable timeline records and replacement operations. Source assets are never modified by edits.

M33.2 extends the existing audio clip/track model with the minimum explicit controls required for deterministic mixing:
- Clip gain in a documented linear or decibel representation (choose one canonical stored representation).
- Track gain and mute state.
- Optional pan/balance only if it can be represented consistently across the initial renderer.
- Optional fade-in/fade-out envelopes with rational-time control points, bounded values, and deterministic interpolation.

All numeric values must reject booleans, NaN, infinity, out-of-range values, and malformed control-point ordering. Defaults must preserve current behavior (unity gain, unmuted, centered, no fades). Video timeline behavior and existing constructors/serialized projects must remain backward compatible.

M33 must define whether overlapping clips on one audio track are supported. The preferred behavior is to allow intentional overlaps for crossfades and layering, while preserving deterministic ordering by start time and stable ID. Audio clips on different tracks may overlap.

## 5. Mixing and synchronization semantics

M33.3 defines a deterministic audio mix plan from an immutable sequence snapshot:
- Resolve every referenced audio asset through the exact project asset manifest and registered storage provider.
- Trim source ranges using rational timeline times.
- Place clips against the same sequence time origin used by video.
- Apply clip/track gain, mute, pan (if supported), and fade envelopes in a documented order.
- Mix overlaps without changing the source timeline.
- Define channel layout, sample rate, sample format, peak/clipping behavior, and output duration policy.
- Keep audiovisual synchronization anchored to the sequence's rational timebase; avoid floating-point accumulation as the canonical timeline representation.

The initial implementation should explicitly document unsupported codecs, channel layouts, sample rates, and effects rather than silently approximating them. No automatic loudness normalization, noise reduction, equalization, compression, spatial audio, or AI voice processing is included unless added as a separately scoped milestone.

## 6. Audio render backend and output

M33.4 extends the M32 backend contract without breaking existing video-only RenderBackend implementations. Prefer a capability/versioned optional audio-render interface or an additive request/profile contract with safe defaults.

The render request must capture an immutable audio/video sequence snapshot and exact manifest for all source assets. The backend must not receive a CreativeProject object or arbitrary filesystem paths. Temporary files must be confined, process invocation must avoid shell execution, cancellation must be cooperative, and diagnostics must redact credentials and local paths.

The delivered audiovisual export uses the optional FFmpeg adapter. A video-only profile remains valid and must retain its current behavior. Audio-only export may be added only if it fits the same explicit profile and output registration model.

A successful export is registered as a new project asset through the existing M30 lifecycle. It never overwrites source media or mutates the source sequence.

## 7. Failure handling and validation

Validation must be deterministic and non-mutating. It should report:
- Missing, non-audio, or incompatible asset references on audio tracks.
- Invalid gain, pan, mute, fade, and envelope data.
- Unsupported source formats or channel layouts when known.
- Invalid source ranges or output duration constraints.
- Render profile/backend capability mismatches.

A failed or cancelled render must not register a successful-looking output asset. Diagnostics must be bounded and must not disclose credentials, local paths, or sensitive command-line arguments. Hosts retain responsibility for authorization, durable job persistence, scheduling, and retention.

## 8. Delivery plan

- M33.1: audio production design contract and compatibility boundaries — complete.
- M33.2: validated non-destructive audio clip/track controls and backward-compatible schema-v8 project serialization — complete.
- M33.3: deterministic audio mix planning, timeline validation, and regression coverage — complete.
- M33.4: optional FFmpeg audiovisual rendering, cancellation/failure handling, and output asset registration — complete.
- M33.5: API documentation, end-to-end integration tests, Python 3.9–3.13 CI, and Creative roadmap closeout — complete.

Each implementation stage must be independently reviewed and merged. M33 is complete: the integrated project-to-render-to-output-asset path is covered by regression tests, Python 3.9–3.13 CI, and the explicit video-only path remains available.

## 9. Non-goals

- Mandatory FFmpeg or audio-library dependency in the core package.
- Remote URL fetching, cloud rendering, CDN delivery, or hosted media processing.
- Destructive editing of source audio files.
- Automatic speech recognition, transcription, dialogue generation, voice cloning, or AI voice synthesis.
- Automatic loudness normalization, mastering chains, equalization, compression, denoising, or restoration.
- Surround/spatial audio, Dolby Atmos, advanced automation, external timecode synchronization, or broadcast delivery compliance.
- Production platform integrations (M34).

 
## 10. M33.3 deterministic mix plan

The provider-neutral `build_audio_mix_plan` function consumes an immutable `EditSequence` and the exact `RenderAssetReference` manifest. It never opens media bytes or mutates project/timeline records. Every referenced asset must be present exactly once and have a category compatible with its track.

The initial mix target is stereo planar floating-point (`fltp`) at 48 kHz by default; 44.1 kHz and 96 kHz are also accepted. Surround layouts and integer output sample formats are outside this stage. Muted audio tracks are omitted from the plan. Effective clip gain is track gain plus clip gain in dB. Effective pan is the sum of track and clip pan, clamped to [-1, 1]. Fades remain exact rational durations. Overlapping clips are retained as separate deterministic instructions ordered by timeline start, track ID, and clip ID.

The plan's duration is the exact end time of its final active audio clip, or zero when there are no active audio clips. It is not the final video export duration. M33.4 will align the mix to the render's video duration by applying its explicit end-padding/trimming policy without shifting timeline placements.

 
## 11. M33.4 optional FFmpeg audiovisual rendering

The local FFmpeg adapter consumes the M33.3 mix plan and stages audio inputs through the same host-provided asset reader used for video. It trims each source range, resamples to the profile rate, converts to stereo planar float, applies combined dB gain, linear stereo balance, rational fade durations, and exact timeline timestamp placement before mixing. Muted tracks are not staged. A silence input anchors the mix at sequence time zero; the mix is padded or trimmed to the video render duration, so late starts and short audio do not shift or shorten the picture.

The initial render profile defaults to AAC audio, 48 kHz, stereo. Supported sample rates are 44.1, 48, and 96 kHz. Set `audio_codec=None` for a video-only profile; an active audio mix with no audio codec is rejected. The existing video-only path continues to map no audio stream.

Pan is a linear stereo balance: negative values attenuate the right channel, positive values attenuate the left channel, and hard pan mutes the opposite channel. This first renderer does not add automatic loudness normalization, limiting, compression, EQ, denoising, or mastering. Mixed peaks can exceed 0 dBFS; the caller should manage track/clip gain to avoid clipping in the chosen encoder.

 
## 12. M33.5 integration and closeout

The end-to-end regression test creates a Creative project, imports video and audio assets into the registered local storage provider, places both on a shared rational-time sequence, submits through `RenderCoordinator`, verifies FFmpeg receives both sources and an audio mix graph, completes the job, and registers the resulting audiovisual master as a new video asset. Source assets remain unchanged. A backend that does not advertise audio support, or a profile with `audio_codec=None`, produces an explicit audio-omission warning. The optional FFmpeg backend advertises audio support; FFmpeg remains a host-installed executable, never a mandatory Python dependency.

The final CI matrix validates package build, wheel installation, compilation, the complete unit/integration suite, and public import smoke tests on Python 3.9–3.13.
