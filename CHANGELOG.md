# Changelog

All notable changes to Purple Idiot are documented here.

## 0.2.0 — Alpha

This is the first planned public release of the unified `purple-idiot` distribution. It remains alpha software; APIs may evolve.

### Core
- Python-first modular runtime and module lifecycle foundations.
- Shared core interfaces for building and coordinating framework modules.

### AI
- Optional AI layer with provider-oriented integration boundaries.
- Agent, memory, and retrieval capabilities kept separate from the base runtime.

### Creative
- End-to-end production workflow spanning concept, story, screenplay, characters, scenes, storyboards, assets, editing, audio, rendering, and production handoff.
- Non-destructive editing and deterministic audio mix planning.
- Optional audiovisual rendering through an externally installed FFmpeg executable.
- Optional OpenTimelineIO interchange through the `otio` extra.
- Portable production packages with manifest and checksum verification.
- DaVinci Resolve manual OTIO handoff and import proposals; direct Resolve scripting/control is not included.

### Installation and compatibility
- Distribution name: `purple-idiot`; Python import namespace: `idiot`.
- Python 3.9–3.13 validated in CI.
- No required base runtime dependencies.
- Install optional OTIO support with `pip install "purple-idiot[otio]"`.

### Alpha limitations
- This release is alpha and is not a promise of API stability.
- FFmpeg must be installed separately to use FFmpeg-backed rendering.
- Resolve integration is a manual handoff, not live application control.
- Core, AI, and Creative ship together in one distribution; they are not separate PyPI packages.
