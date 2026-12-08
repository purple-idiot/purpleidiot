import hashlib
import unittest

from idiot.eda import (
    ArtifactRef,
    ArtifactVerification,
    DesignRef,
    EDAJob,
    EDARequest,
    EDAResult,
    MemoryProvenanceStore,
    PayloadRef,
    ProjectManifest,
    build_provenance_record,
    mark_artifact_unavailable,
    verify_artifact_bytes,
)


def ref_for(artifact_id, role, data):
    data = bytes(data)
    return ArtifactRef(
        artifact_id, role, "application/octet-stream",
        "workspace://{}".format(artifact_id),
        hashlib.sha256(data).hexdigest(), len(data),
    )


def make_chain():
    input_bytes = b"source-netlist"
    output_bytes = b"provider-report"
    input_ref = ref_for("input-1", "input", input_bytes)
    output_ref = ref_for("report-1", "report", output_bytes)
    design = DesignRef("tacto.electronics", "board-1", "rev-2")
    manifest = ProjectManifest(
        "project-1", "Board", design,
        PayloadRef("domain-native", "workspace://board/source"),
        (input_ref,),
    )
    request = EDARequest(
        "request-1", "project-1", design, "drc", (input_ref,),
    )
    result = EDAResult(
        request.digest(), "adapter.test", "1.0", "Test EDA", "2026.1",
        "succeeded", "DRC completed", (output_ref,),
    )
    job = EDAJob(
        "job-1", request.request_id, request.digest(), "adapter.test",
        "succeeded", "2026-12-08T10:00:00+00:00",
        "2026-12-08T10:00:05+00:00", "provider-job-1",
    )
    return manifest, request, result, job, input_ref, output_ref, input_bytes, output_bytes


class ArtifactIntegrityTests(unittest.TestCase):
    def test_matching_bytes_are_verified(self):
        artifact = ref_for("artifact-1", "input", b"payload")
        report = verify_artifact_bytes(artifact, b"payload")
        self.assertEqual(report.status, "verified")
        self.assertEqual(report.actual_sha256, artifact.sha256)
        self.assertEqual(report.actual_size_bytes, 7)

    def test_digest_and_size_mismatches_are_distinguished(self):
        artifact = ref_for("artifact-1", "input", b"payload")
        digest_mismatch = verify_artifact_bytes(artifact, b"payload!")
        self.assertEqual(digest_mismatch.status, "size_mismatch")
        wrong_digest = ArtifactRef(
            "artifact-2", "input", "application/octet-stream",
            "workspace://artifact-2", "0" * 64, 7,
        )
        self.assertEqual(verify_artifact_bytes(wrong_digest, b"payload").status, "digest_mismatch")

    def test_unavailable_reference_does_not_claim_verification(self):
        artifact = ref_for("artifact-1", "input", b"payload")
        report = mark_artifact_unavailable(artifact)
        self.assertEqual(report.status, "unavailable")
        self.assertEqual(report.actual_sha256, "")
        self.assertIsNone(report.actual_size_bytes)

    def test_verifier_requires_bytes_like_input(self):
        artifact = ref_for("artifact-1", "input", b"payload")
        with self.assertRaisesRegex(TypeError, "bytes-like"):
            verify_artifact_bytes(artifact, "payload")


class ProvenanceRecordTests(unittest.TestCase):
    def test_builds_complete_chain_and_marks_unavailable_artifacts(self):
        manifest, request, result, job, input_ref, output_ref, input_bytes, output_bytes = make_chain()
        verified_input = verify_artifact_bytes(input_ref, input_bytes)
        record = build_provenance_record(
            manifest, request, result, job, "provenance-1",
            verifications=(verified_input,),
            metadata={"host": "test-runner"},
        )
        self.assertEqual(record.status, "succeeded")
        self.assertEqual(record.project_digest, manifest.digest())
        self.assertEqual(record.request_digest, request.digest())
        self.assertEqual(record.result_digest, result.digest())
        self.assertEqual([item.status for item in record.verifications], ["verified", "unavailable"])
        self.assertEqual(record.digest(), record.digest())

    def test_verifies_all_artifacts_when_bytes_are_available(self):
        manifest, request, result, job, input_ref, output_ref, input_bytes, output_bytes = make_chain()
        record = build_provenance_record(
            manifest, request, result, job, "provenance-1",
            verifications=(
                verify_artifact_bytes(input_ref, input_bytes),
                verify_artifact_bytes(output_ref, output_bytes),
            ),
        )
        self.assertEqual([item.status for item in record.verifications], ["verified", "verified"])

    def test_rejects_project_request_result_and_job_identity_mismatches(self):
        manifest, request, result, job, *_ = make_chain()
        wrong_request = EDARequest(
            "request-2", "other-project", request.design_ref, "drc",
        )
        with self.assertRaisesRegex(ValueError, "project_id"):
            build_provenance_record(manifest, wrong_request, result, job, "p-1")
        wrong_job = EDAJob(
            "job-2", request.request_id, request.digest(), "adapter.other",
            "succeeded", job.created_at, job.updated_at,
        )
        with self.assertRaisesRegex(ValueError, "adapter_id"):
            build_provenance_record(manifest, request, result, wrong_job, "p-2")

    def test_requires_terminal_job_matching_result_status(self):
        manifest, request, result, job, *_ = make_chain()
        queued = EDAJob(
            "job-queued", request.request_id, request.digest(), "adapter.test",
            "queued", job.created_at, job.updated_at,
        )
        with self.assertRaisesRegex(ValueError, "terminal"):
            build_provenance_record(manifest, request, result, queued, "p-1")

    def test_store_is_explicit_and_rejects_duplicate_ids(self):
        manifest, request, result, job, *_ = make_chain()
        record = build_provenance_record(manifest, request, result, job, "p-1")
        store = MemoryProvenanceStore()
        self.assertIs(store.create(record), record)
        self.assertIs(store.get("p-1"), record)
        with self.assertRaisesRegex(ValueError, "already stored"):
            store.create(record)

    def test_verification_must_match_artifact_reference(self):
        manifest, request, result, job, input_ref, *_ = make_chain()
        with self.assertRaisesRegex(ValueError, "verified status"):
            ArtifactVerification(
                input_ref.artifact_id, "verified", input_ref.sha256,
                "0" * 64, input_ref.size_bytes, input_ref.size_bytes,
            )
        wrong_digest = ArtifactVerification(
            input_ref.artifact_id, "digest_mismatch", input_ref.sha256,
            "0" * 64, input_ref.size_bytes, input_ref.size_bytes,
        )
        with self.assertRaisesRegex(ValueError, "does not match"):
            build_provenance_record(
                manifest, request, result, job, "p-1", verifications=(wrong_digest,)
            )


if __name__ == "__main__":
    unittest.main()
