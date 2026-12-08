import math
import unittest

from idiot.eda import (
    ArtifactRef,
    DesignRef,
    EDARequest,
    EDAResult,
    PayloadRef,
    ProjectManifest,
    ToolCapabilities,
    UEIF_PROJECT_FORMAT,
)


SHA = "a" * 64


def make_design():
    return DesignRef("tacto.electronics", "controller-1", "rev-2")


def make_input():
    return ArtifactRef("source-1", "input", "application/json", "workspace://source", SHA, 128)


class EDAContractTests(unittest.TestCase):
    def test_project_manifest_round_trip_and_stable_digest(self):
        manifest = ProjectManifest(
            "project-1",
            "Controller board",
            make_design(),
            PayloadRef("domain-native", "workspace://controller/source"),
            (make_input(),),
            {"owner": "engineering", "tags": ["pcb", "prototype"]},
        )
        restored = ProjectManifest.from_dict(manifest.as_dict())
        self.assertEqual(restored, manifest)
        self.assertEqual(restored.digest(), manifest.digest())
        self.assertEqual(manifest.as_dict()["format"], UEIF_PROJECT_FORMAT)
        self.assertEqual(manifest.as_dict()["domain"], "tacto.electronics")

    def test_project_manifest_rejects_domain_mismatch_and_unknown_version(self):
        data = ProjectManifest(
            "project-1", "Board", make_design(),
            PayloadRef("domain-native", "workspace://source")
        ).as_dict()
        data["domain"] = "quenting.quantum"
        with self.assertRaisesRegex(ValueError, "domain"):
            ProjectManifest.from_dict(data)
        data["domain"] = "tacto.electronics"
        data["schema_version"] = "2.0"
        with self.assertRaisesRegex(ValueError, "schema"):
            ProjectManifest.from_dict(data)

    def test_artifact_digest_role_and_size_validation(self):
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            ArtifactRef("a", "input", "text/plain", "file://a", "bad")
        with self.assertRaisesRegex(ValueError, "role"):
            ArtifactRef("a", "source", "text/plain", "file://a", SHA)
        with self.assertRaisesRegex(ValueError, "size_bytes"):
            ArtifactRef("a", "input", "text/plain", "file://a", SHA, -1)
        with self.assertRaisesRegex(ValueError, "size_bytes"):
            ArtifactRef("a", "input", "text/plain", "file://a", SHA, True)

    def test_project_rejects_duplicate_artifact_ids(self):
        artifact = make_input()
        with self.assertRaisesRegex(ValueError, "unique"):
            ProjectManifest(
                "project-1", "Board", make_design(),
                PayloadRef("domain-native", "workspace://source"),
                (artifact, artifact),
            )

    def test_capabilities_require_unique_operations_and_are_deterministic(self):
        capabilities = ToolCapabilities(
            "adapter.local", "1.0", "Example EDA", "2026.1",
            ("drc", "export"), ("application/json",), ("application/gds",),
            {"max_jobs": 2}, {"provider_claim": True},
        )
        self.assertEqual(capabilities.digest(), capabilities.digest())
        with self.assertRaisesRegex(ValueError, "duplicates"):
            ToolCapabilities("a", "1", "tool", "1", ("drc", "drc"))
        with self.assertRaisesRegex(TypeError, "sequence"):
            ToolCapabilities("a", "1", "tool", "1", "drc")

    def test_request_is_immutable_envelope_with_canonical_digest(self):
        request = EDARequest(
            "request-1", "project-1", make_design(), "drc",
            (make_input(),), {"strict": True}, "idem-1",
        )
        self.assertEqual(len(request.digest()), 64)
        self.assertEqual(request.as_dict()["operation"], "drc")
        with self.assertRaisesRegex(ValueError, "input-role"):
            EDARequest(
                "request-2", "project-1", make_design(), "drc",
                (ArtifactRef("report", "report", "text/plain", "file://r", SHA),),
            )

    def test_result_binds_request_and_requires_failure_code(self):
        request = EDARequest("request-1", "project-1", make_design(), "drc")
        result = EDAResult(
            request.digest(), "adapter.local", "1.0", "Example EDA", "2026.1",
            "succeeded", "DRC completed",
            (ArtifactRef("report-1", "report", "text/plain", "file://report", SHA),),
        )
        self.assertEqual(len(result.digest()), 64)
        self.assertEqual(result.as_dict()["request_digest"], request.digest())
        with self.assertRaisesRegex(ValueError, "error_code"):
            EDAResult(
                request.digest(), "adapter.local", "1.0", "Example EDA", "2026.1",
                "failed", "Provider failed",
            )

    def test_contract_metadata_rejects_non_json_and_non_finite_values(self):
        with self.assertRaisesRegex(ValueError, "finite JSON"):
            ProjectManifest(
                "project-1", "Board", make_design(),
                PayloadRef("domain-native", "workspace://source"),
                metadata={"bad": math.nan},
            )
        with self.assertRaisesRegex(ValueError, "finite JSON"):
            EDARequest("r", "p", make_design(), "export", options={"bad": float("inf")})


if __name__ == "__main__":
    unittest.main()
