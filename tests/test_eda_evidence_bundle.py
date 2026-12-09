import hashlib
import unittest

from idiot.eda import (
    ArtifactRef, ArtifactVerification, EvidenceBundleManifest,
    EvidenceToolVersion, NormalizedFinding, RevisionNodeRef,
    VerificationCheckRef, VerificationExecutionRecord,
    VerificationResultSet, build_evidence_bundle, verify_evidence_artifact,
)


class EvidenceBundleTests(unittest.TestCase):
    def setUp(self):
        self.revision = RevisionNodeRef(
            project_id="project-1", domain="tacto.product",
            object_kind="design", object_id="board-1", revision="rev-1",
            content_digest="a" * 64,
        )
        check = VerificationCheckRef(
            check_id="erc-1", domain="tacto.product", method="test",
            title="Electrical rule check", source_ref="tacto:erc",
            tool_ref="kicad", tool_version="9.0",
        )
        execution = VerificationExecutionRecord(
            execution_id="exec-1", check_ref=check,
            target_revision=self.revision, status="passed",
            recorded_at="2026-12-09T10:10:00+05:30",
            started_at="2026-12-09T10:00:00+05:30",
            completed_at="2026-12-09T10:05:00+05:30",
            evidence_digest="b" * 64,
        )
        finding = NormalizedFinding(
            finding_id="finding-1", execution=execution, code="clearance",
            severity="low", message="Clearance check passed",
            source_refs=("report://erc/1",),
        )
        self.result_set = VerificationResultSet(
            "result-set-1", execution, (finding,), (),
        )
        self.log_bytes = b"provider log"
        self.report_bytes = b"verification report"
        self.log = ArtifactRef(
            "log-1", "log", "text/plain", "host://logs/1",
            hashlib.sha256(self.log_bytes).hexdigest(), len(self.log_bytes),
        )
        self.report = ArtifactRef(
            "report-1", "report", "text/plain", "host://reports/1",
            hashlib.sha256(self.report_bytes).hexdigest(), len(self.report_bytes),
        )
        self.versions = (EvidenceToolVersion(
            "kicad-provider", "kicad-ipc", "1.2.0", "KiCad", "9.0",
        ),)

    def verification(self, artifact, data):
        return verify_evidence_artifact(artifact, data)

    def bundle(self):
        return build_evidence_bundle(
            "bundle-1", self.result_set, "c" * 64, "d" * 64,
            (self.report, self.log),
            (self.verification(self.report, self.report_bytes),
             self.verification(self.log, self.log_bytes)),
            self.versions, "2026-12-09T10:15:00+05:30",
            provenance_digests=("e" * 64,),
        )

    def test_bundle_binds_revision_execution_and_all_artifact_digests(self):
        bundle = self.bundle()
        data = bundle.as_dict()
        self.assertEqual(data["project_id"], "project-1")
        self.assertEqual(data["target_revision_digest"], self.revision.digest())
        self.assertEqual(data["execution_digest"], self.result_set.execution.digest())
        self.assertEqual(data["result_set_digest"], self.result_set.digest())
        self.assertEqual([item["artifact_id"] for item in data["artifacts"]], ["log-1", "report-1"])
        self.assertEqual(len(bundle.digest()), 64)

    def test_manifest_digest_is_independent_of_input_order(self):
        forward = self.bundle()
        reverse = build_evidence_bundle(
            "bundle-1", self.result_set, "c" * 64, "d" * 64,
            (self.log, self.report),
            (self.verification(self.log, self.log_bytes),
             self.verification(self.report, self.report_bytes)),
            self.versions, "2026-12-09T10:15:00+05:30",
            provenance_digests=("e" * 64,),
        )
        self.assertEqual(forward.digest(), reverse.digest())

    def test_rejects_missing_or_duplicate_artifact_verification(self):
        good = self.verification(self.log, self.log_bytes)
        with self.assertRaisesRegex(ValueError, "exactly one verification"):
            EvidenceBundleManifest(
                "bad", self.result_set, "c" * 64, "d" * 64,
                (self.log, self.report), (good,), self.versions,
                created_at="2026-12-09T10:15:00+05:30",
            )
        with self.assertRaisesRegex(ValueError, "unique"):
            EvidenceBundleManifest(
                "bad", self.result_set, "c" * 64, "d" * 64,
                (self.log,), (good, good), self.versions,
                created_at="2026-12-09T10:15:00+05:30",
            )

    def test_rejects_unverified_artifact_and_digest_mismatch(self):
        mismatch = ArtifactVerification(
            artifact_id=self.log.artifact_id, status="digest_mismatch",
            expected_sha256=self.log.sha256, actual_sha256="f" * 64,
            expected_size_bytes=self.log.size_bytes, actual_size_bytes=self.log.size_bytes,
        )
        with self.assertRaisesRegex(ValueError, "require verified"):
            EvidenceBundleManifest(
                "bad", self.result_set, "c" * 64, "d" * 64,
                (self.log,), (mismatch,), self.versions,
                created_at="2026-12-09T10:15:00+05:30",
            )
        wrong_reference = ArtifactVerification(
            artifact_id=self.log.artifact_id, status="verified",
            expected_sha256="f" * 64, actual_sha256="f" * 64,
            expected_size_bytes=self.log.size_bytes, actual_size_bytes=self.log.size_bytes,
        )
        with self.assertRaisesRegex(ValueError, "does not match"):
            EvidenceBundleManifest(
                "bad", self.result_set, "c" * 64, "d" * 64,
                (self.log,), (wrong_reference,), self.versions,
                created_at="2026-12-09T10:15:00+05:30",
            )

    def test_byte_verification_detects_tampering(self):
        outcome = self.verification(self.log, b"modified log")
        self.assertEqual(outcome.status, "digest_mismatch")

    def test_requires_tool_versions_and_provenance_digests(self):
        with self.assertRaisesRegex(ValueError, "tool_versions"):
            EvidenceBundleManifest(
                "bad", self.result_set, "c" * 64, "d" * 64,
                (self.log,), (self.verification(self.log, self.log_bytes),), (),
                created_at="2026-12-09T10:15:00+05:30",
            )
        with self.assertRaisesRegex(ValueError, "provenance_digest"):
            EvidenceBundleManifest(
                "bad", self.result_set, "c" * 64, "d" * 64,
                (self.log,), (self.verification(self.log, self.log_bytes),),
                self.versions, provenance_digests=("not-a-digest",),
                created_at="2026-12-09T10:15:00+05:30",
            )


if __name__ == "__main__":
    unittest.main()
