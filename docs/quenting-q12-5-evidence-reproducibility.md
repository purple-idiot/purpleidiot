# Quenting Q12.5 — Immutable End-to-End Evidence and Reproducibility

Status: verified. PR #288 is merged; latest-head CI #47973540800 and post-merge main CI #47973737261 passed all ten jobs across Python 3.9–3.13 and MPS optional extras. Q12.5 assembles the exact outputs of Q12.1–Q12.4 into a deterministic, locally verifiable evidence package.

## Public API

- \`ReferenceEvidenceArtifact\`: immutable artifact identifier, media type, content and SHA-256.
- \`ReferenceEvidenceStage\`: ordered stage status, evidence classification, input/output digests, artifact references and limitations.
- \`ReferenceEvidenceBundle\`: complete versioned bundle with design identity, upstream digests, calibration identity, explicit tool/environment declarations, artifacts, stages, blocked dependencies and overall digest.
- \`build_reference_evidence_bundle(baseline, reference_workflow, physical_handoff, characterization_dataset, characterization_workflow, calibration_lifecycle, tool_versions, environment)\`: verifies exact Q12.1–Q12.4 inputs and creates the deterministic bundle.
- \`verify_reference_evidence_bundle(bundle)\`: checks artifact digests, unique artifact IDs, stage-to-artifact links and the overall bundle digest.

## Included artifacts

The bundle contains canonical JSON for the Q12.1 baseline, Q12.2 workflow, Q12.3 handoff, Q12.4 characterization dataset and analysis, the exact Q9.3 calibration revision and its approval decisions. The Q12.3 SVG planning artifact is retained byte-for-byte. Each artifact has a media type and SHA-256 digest.

The manifest binds the baseline, compile workflow, physical handoff, characterization workflow, dataset and calibration revision digests. Ordered stages preserve each stage's evidence classification and limitations. Blocked vendor/foundry/PDK/instrument dependencies and unrun physical qualification are explicit.

## Reproducibility rules

- Tool versions and runtime environment are caller-declared, required inputs. The framework does not guess versions from the host or invent missing metadata.
- Bundle creation time is intentionally omitted. The same declared inputs produce the same canonical JSON and bundle digest.
- The Q9.3 calibration revision and latest approval are rechecked against the Q12.4 acquisition timestamp.
- Upstream digests are recomputed or checked against exact object content before bundling.
- Nested artifact snapshots are immutable after construction. Any changed artifact, stage link or manifest field changes the digest and fails verification.
- Evidence classifications are preserved; synthetic, measured, published and software-simulation evidence are not upgraded or merged.

## Boundaries

The verifier establishes local content integrity and declared provenance only. SHA-256 does not authenticate a source, signer, timestamp authority or external repository. No instrument acquisition, calibration execution, PDK evaluation, GDSII/OASIS generation, physical DRC/LVS, foundry sign-off, physical qualification or production authorization is performed or inferred.

## Acceptance coverage

Tests cover all four upstream stages, exact identity/digest binding, calibration snapshot and approval checks, deterministic canonical output, explicit environment metadata, evidence-classification preservation, immutable artifact snapshots, artifact and bundle tamper detection, missing stage references and blocked physical dependencies.
