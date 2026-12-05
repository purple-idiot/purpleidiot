# Changelog

All notable changes to Purple Idiot are documented here.

## 0.2.0 — Alpha

### TACTO
- Completed and merged the initial local product-engineering workflow: Phases 1–9 and Studio UI.1–UI.3.5 (PRs #157, #159, #160 and #161). Post-merge main CI run #47536612643 passed on Python 3.9–3.13.
- Added local CRM contacts, reusable BOM supplier links and append-only inventory movement reporting (UI.3.1–UI.3.4).
- Added supplier quotation records and same-currency quote comparisons, plus draft/issue/cancel purchase-order workflows and partial/final goods receipts (UI.3.5, merged in PR #161; post-merge Python 3.9–3.13 CI passed in run #47536612643).
- Purchase orders and receipts update derived incoming/on-hand stock ledger balances. These are local records, not external supplier commitments or ERP integrations.
- Procurement remains single-user and manually maintained; no tax/freight, invoice/accounting, stock valuation, multi-level MRP or external ERP synchronization is included.

This is the first planned public release of the unified `purple-idiot` distribution. It remains alpha software; APIs may evolve.

### Core
- Python-first modular runtime and module lifecycle foundations.
- Shared core interfaces for building and coordinating framework modules.

### AI
- Provider-neutral text-generation, structured-generation, embedding, and native tool-calling contracts with hosted/local provider adapters.
- Bounded agent orchestration, owner/workspace-scoped memory, explicit review-gated memory writes, and retrieval-augmented generation.
- M35 provider-neutral image-generation request/response contracts, explicit image-provider registration, and a bounded image-generation service.
- Image responses are validated for supported MIME signatures, output count, dimensions, and configured response-byte limits. Image decoding and Creative asset handoff use the optional `images` extra.

### FRS
- Provider-neutral RTSP camera configuration, normalized face-detection and face-match contracts, and a pluggable backend lifecycle boundary.
- No concrete camera capture/RTSP decoder, face inference, tracking, enrollment, biometric storage, retention system, or access-control policy is included.

### Creative
- Creative project, screenplay, character, scene, continuity, storyboard, asset-management, and non-destructive editing foundations.
- Deterministic audio mix planning and optional audiovisual rendering through an externally installed FFmpeg executable.
- Optional OpenTimelineIO interchange through the `otio` extra.
- Portable production packages with manifest and checksum verification.
- DaVinci Resolve manual OTIO handoff and import proposals; direct Resolve scripting/control is not included.
- Validated generated-image bytes can be stored as Creative media assets and associated with a character. This is an asset handoff foundation, not a completed Character Studio visual-generation workflow or end-to-end creator experience.

### Installation and compatibility
- Distribution name: `purple-idiot`; Python import namespace: `idiot`.
- Python 3.9–3.13 validated in CI.
- No required base runtime dependencies.
- Install optional OTIO support with `pip install "purple-idiot[otio]"`.
- Install optional Studio support with `pip install "purple-idiot[studio]"`.
- Install image decoding/validation support with `pip install "purple-idiot[images]"`.

### Alpha limitations
- This release is alpha and is not a promise of API stability.
- FFmpeg must be installed separately to use FFmpeg-backed rendering.
- No concrete image-generation provider is bundled; Character Studio preview, variation, and explicit approval workflow remain incomplete.
- FRS requires a separately supplied backend and explicit biometric data, retention, and access-control policies before live recognition can be deployed.
- Resolve integration is a manual handoff, not live application control.
- Core, AI, Creative, and FRS ship together in one distribution; they are not separate PyPI packages.


### TACTO documentation
- Added dedicated TACTO User Guide, Product Details Document and Detailed Project Report.
- Reconciled the repository README and architecture overview with the merged TACTO baseline and linked the dedicated documents.
