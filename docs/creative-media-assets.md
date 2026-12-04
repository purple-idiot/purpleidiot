# M30 Media Asset Management — Design Contract

Status: M30 Media Asset Management complete (M30.1–M30.5).

## 1. Goal

Introduce a project-scoped media asset library for Creative. The library gives media files stable identities, descriptive metadata, explicit links to creative entities, and a controlled storage lifecycle.

M30 builds on the existing project, character, location, scene, screenplay, continuity, beat, shot, and storyboard foundations. It must let a project reference reusable media without putting binary content into screenplay models or project JSON.

## 2. Existing foundation and boundaries

The current Creative module provides project-scoped characters, locations, scenes, typed screenplay elements, character relationships, continuity facts, scene beats, shots, storyboard panels, validation, and version-5 JSON serialization.

M29 storyboard panels are intentionally text-first. M30 adds a separate asset library and explicit associations; it does not turn storyboard panels into file containers. Existing constructors, IDs, ordering, Fountain output, schema-v1–v5 imports, and AI-optional behavior remain compatible.

The core asset library remains dependency-light. Generated-image decoding is an optional capability supplied by the Pillow-backed images extra; importing Creative without that extra remains supported.

## 3. Asset identity and metadata

M30 introduces an immutable, stable-ID asset record owned by a Creative project.

The first version records:
- Stable asset ID.
- Human-readable display name.
- Media category: image, audio, video, document, or other.
- Optional descriptive text and tags.
- Optional declared MIME type, byte size, and SHA-256 checksum.
- Optional provider identifier and opaque storage key when the asset is managed by a storage adapter.

Metadata validation must reject malformed values, negative sizes, invalid checksums, empty identifiers, and unsupported media categories. A declared MIME type is descriptive metadata, not proof that the file content is safe or matches the declaration.

The asset record must not contain binary data, arbitrary filesystem paths, credentials, signed URLs, or expiring access URLs. Storage keys are opaque provider-owned identifiers, not paths to be interpreted by Creative.

## 4. Project-scoped asset associations

Assets live in a project-level library and may be linked to supported Creative entities through explicit association records.

The initial association targets are:
- Project
- Character
- Location
- Scene
- Scene beat
- Shot
- Storyboard panel

An association records the asset ID, target type, target ID, and an optional descriptive purpose/label. Multiple assets may be associated with one target, and one asset may be reused by multiple targets in the same project. Association order is preserved where the API accepts an ordered collection.

All associations must resolve within the same project. Validation reports dangling asset IDs and dangling target references without silently repairing, dropping, or reordering records. The design does not impose automatic role inference (for example, it must not assume every image linked to a panel is its final frame).

## 5. Storage boundary

Creative owns asset identity, metadata, associations, and lifecycle policy. A storage adapter owns binary bytes and provider-specific operations.

The adapter contract is provider-neutral and must not require a cloud vendor, database, web framework, or external SDK. The first implementation target is a local filesystem adapter configured with an explicit application-managed root directory.

Filesystem safety requirements:
- The configured root is trusted host configuration, never supplied by an asset record.
- Resolve and confine every operation beneath that root; reject traversal and symlink escapes.
- Generate or validate opaque storage keys; never concatenate untrusted display names into filesystem paths.
- Do not overwrite an existing object implicitly.
- Stream or bounded-read file content; avoid loading arbitrarily large media into memory.
- Keep credentials and host authorization outside the Creative module.

No network URL fetching is part of the first storage adapter. This avoids implicit remote access and SSRF exposure.

## 6. Import and retrieval lifecycle

The host application explicitly chooses a source stream/path and invokes the storage adapter. Creative does not scan arbitrary directories, crawl URLs, or upload files automatically.

The initial lifecycle supports:
- Registering metadata for a stored asset.
- Importing content through an explicitly selected adapter.
- Retrieving content through an adapter using an opaque storage key.
- Replacing content only through an explicit operation with clear overwrite semantics.
- Removing an association independently of the asset.
- Removing an asset record explicitly.

Metadata registration and binary storage must have clear failure behavior. A failed import must not leave a successful-looking library entry. Partial writes must be cleaned up where safely possible, and failures must be surfaced rather than hidden.

Deleting an asset record must not silently delete the underlying binary object. Physical deletion is a separate explicit adapter operation so hosts can enforce retention, backup, and shared-reference policies. The implementation must prevent accidental deletion of an object still referenced by another asset record or report the dependency clearly.


CreativeService lifecycle operations:
- \`import_asset(project, storage, source, ...)\` stores bytes first, then registers metadata; failed metadata registration attempts to remove the newly written object.
- \`open_asset(project, storage, asset_id)\` returns a caller-owned binary stream and verifies the provider identity.
- \`replace_asset_content(...)\` writes a new object and atomically swaps the project metadata record, returning both the new and previous records. The previous object is retained until explicitly cleaned up.
- \`delete_asset(...)\` requires associations to be detached, rejects storage objects shared by another project asset, deletes the binary object, and then removes the metadata record.
- \`delete_unreferenced_storage_object(...)\` is the explicit cleanup path for an old or orphaned object and refuses deletion while the project still references it.
- \`remove_asset_record(...)\` remains metadata-only and never deletes binary content.

The host owns stream opening/closing and authorization. Cross-project sharing must be coordinated by the host because project-local reference checks cannot see other projects.

## 7. Serialization and portability

Project JSON stores asset metadata, stable IDs, associations, and opaque storage references only. It never embeds binary bytes, local absolute paths, credentials, or signed/temporary URLs.

The project schema advances to version 6 alongside the asset models. Versions 1–5 remain importable; older projects load with empty asset and association collections. Version-6 documents require both asset and association arrays.

Exporting a project does not package or copy media bytes. Importing a project with storage references must preserve those references as metadata and must not claim the referenced bytes are available until the configured adapter can resolve them. A future portable project bundle is a separate capability and is not part of M30.

## 8. Security, trust, and operational requirements

- Treat file names, MIME declarations, tags, descriptions, and imported metadata as untrusted input.
- Enforce host-level authorization before reads, writes, replacement, or deletion.
- Do not execute, render, or parse imported media as part of registration.
- Do not fetch remote URLs or follow redirects in M30.
- Avoid logging file contents, credentials, or sensitive absolute paths.
- Use checksums for integrity verification, not as proof of safety.
- Keep storage failures typed and actionable without exposing secrets.
- Preserve deterministic metadata serialization and stable association ordering.

## 9. Delivery plan

- M30.1: asset identity, metadata, association, storage, lifecycle, compatibility, and security design contract — complete.
- M30.2: immutable project-scoped asset metadata and association models, project integration, schema-v6 serialization, and validation — complete.
- M30.3: provider-neutral storage adapter contract and confined local filesystem backend — complete.
- M30.4: explicit import, retrieval, replacement, association removal, and asset deletion lifecycle — complete.
- M30.5: API documentation, full regression review, and Python 3.9–3.13 CI closeout — complete.

Each stage uses a feature branch and reviewed pull request. No stage is complete until tests, CI, API documentation, and roadmap status are reconciled.

## 10. Generated image handoff (M35.3)

`validate_generated_image` requires the optional Pillow dependency, checks the declared MIME type against the decoded format, bounds byte size and dimensions, verifies the file structure, and fully decodes the pixels before storage. `GeneratedImageAssetService.register_character_image` then stores the bytes through the existing `CreativeService.import_asset` lifecycle and creates a `character_reference` association. If association creation fails, it removes the just-created asset and stored object. This service does not mutate the canonical character profile, invoke a provider, or expose image URLs. Install the optional dependency with `pip install "purple-idiot[images]"`.

## 11. Non-goals

- Image/audio/video generation or AI-driven asset selection.
- Image manipulation, transcoding, thumbnails, waveform generation, or metadata extraction by media codecs.
- Video editing, rendering, animatics, or production scheduling.
- CDN delivery, cloud-provider SDKs, remote URL crawling, or automatic synchronization.
- A browser UI, authentication system, permissions database, or multi-user collaboration layer.
- Automatic physical deletion when a project or association is removed.
- Changes to core runtime, AI providers, agent orchestration, memory, screenplay formatting, continuity, or M29 storyboard semantics.
