import hashlib
import unittest

from idiot.eda import (
    ArtifactConversionRecord,
    ArtifactRef,
    DesignRef,
    MemoryArtifactRegistry,
    NativeArtifactRecord,
    export_artifact_bytes,
    intake_artifact_bytes,
)


class NativeArtifactRegistryTests(unittest.TestCase):
    def setUp(self):
        self.registry = MemoryArtifactRegistry()
        self.design = DesignRef("tacto.electronics", "board-1", "rev-4")

    def record(self, artifact_id, content, origin_kind="native", conversion_id=""):
        data = bytes(content)
        return NativeArtifactRecord(
            artifact_ref=ArtifactRef(
                artifact_id, "input", "application/vnd.kicad.pcb",
                "workspace://{}".format(artifact_id),
                hashlib.sha256(data).hexdigest(), len(data),
            ),
            project_id="project-1",
            design_ref=self.design,
            source_tool="KiCad",
            source_tool_version="9.0",
            format_name="KiCad PCB",
            format_version="20240108",
            recorded_at="2026-12-09T00:00:00Z",
            origin_kind=origin_kind,
            conversion_id=conversion_id,
        )

    def test_intake_verifies_bytes_before_registration(self):
        data = b"native-board"
        record = self.record("board-native", data)
        result = intake_artifact_bytes(self.registry, record, data)
        self.assertEqual(result.status, "verified")
        self.assertEqual(self.registry.get("board-native"), record)
        self.assertEqual(self.registry.list_for_design(self.design), (record,))

    def test_digest_mismatch_is_rejected_without_registration(self):
        record = self.record("board-native", b"expected")
        with self.assertRaisesRegex(ValueError, "failed integrity verification"):
            intake_artifact_bytes(self.registry, record, b"tampered")
        with self.assertRaises(KeyError):
            self.registry.get("board-native")

    def test_registry_rejects_duplicate_ids_and_nonrecords(self):
        record = self.record("board-native", b"data")
        self.registry.register(record)
        with self.assertRaisesRegex(ValueError, "already registered"):
            self.registry.register(record)
        with self.assertRaises(TypeError):
            self.registry.register(object())

    def test_export_uses_host_reader_and_reverifies_bytes(self):
        data = b"native-layout"
        record = self.record("layout-native", data)
        intake_artifact_bytes(self.registry, record, data)
        seen = []

        def reader(ref):
            seen.append(ref.artifact_id)
            return data

        self.assertEqual(export_artifact_bytes(self.registry, "layout-native", reader), data)
        self.assertEqual(seen, ["layout-native"])

    def test_export_rejects_tampered_host_bytes(self):
        record = self.record("layout-native", b"trusted")
        self.registry.register(record)
        with self.assertRaisesRegex(ValueError, "failed integrity verification"):
            export_artifact_bytes(self.registry, "layout-native", lambda ref: b"tampered")

    def test_converted_artifact_requires_review_record_and_approval(self):
        source_data = b"source"
        output_data = b"converted"
        source = self.record("source-native", source_data)
        output = self.record("output-converted", output_data, "converted", "conv-1")
        intake_artifact_bytes(self.registry, source, source_data)
        intake_artifact_bytes(self.registry, output, output_data)
        pending = ArtifactConversionRecord(
            "conv-1", "source-native", "output-converted",
            "KLayout", "0.29", "GDS-to-OASIS",
            "pending",
        )
        self.registry.record_conversion(pending)
        with self.assertRaisesRegex(PermissionError, "not approved"):
            export_artifact_bytes(self.registry, "output-converted", lambda ref: output_data)

    def test_approved_conversion_can_be_exported(self):
        source_data = b"source"
        output_data = b"converted"
        source = self.record("source-native", source_data)
        output = self.record("output-converted", output_data, "converted", "conv-approved")
        intake_artifact_bytes(self.registry, source, source_data)
        intake_artifact_bytes(self.registry, output, output_data)
        conversion = ArtifactConversionRecord(
            "conv-approved", "source-native", "output-converted",
            "KLayout", "0.29", "GDS-to-OASIS",
            "approved", "reviewer/eda-lead", "2026-12-09T01:00:00Z",
        )
        self.registry.record_conversion(conversion)
        self.assertEqual(
            export_artifact_bytes(self.registry, "output-converted", lambda ref: output_data),
            output_data,
        )

    def test_conversion_requires_same_design_and_matching_output_link(self):
        source_data = b"source"
        output_data = b"converted"
        source = self.record("source-native", source_data)
        output = self.record("output-converted", output_data, "converted", "conv-1")
        intake_artifact_bytes(self.registry, source, source_data)
        intake_artifact_bytes(self.registry, output, output_data)
        wrong = ArtifactConversionRecord(
            "conv-2", "source-native", "output-converted",
            "KLayout", "0.29", "GDS-to-OASIS",
            "approved", "reviewer/eda-lead", "2026-12-09T01:00:00Z",
        )
        with self.assertRaisesRegex(ValueError, "reference this conversion"):
            self.registry.record_conversion(wrong)


    def test_conversion_rejects_artifacts_from_different_projects(self):
        source_data = b"source"
        output_data = b"converted"
        source = self.record("source-native", source_data)
        output = NativeArtifactRecord(
            artifact_ref=ArtifactRef(
                "output-converted", "input", "application/octet-stream",
                "workspace://output-converted",
                hashlib.sha256(output_data).hexdigest(), len(output_data),
            ),
            project_id="another-project",
            design_ref=self.design,
            source_tool="KLayout",
            source_tool_version="0.29",
            format_name="OASIS",
            format_version="1.0",
            recorded_at="2026-12-09T00:00:00Z",
            origin_kind="converted",
            conversion_id="conv-project",
        )
        intake_artifact_bytes(self.registry, source, source_data)
        intake_artifact_bytes(self.registry, output, output_data)
        conversion = ArtifactConversionRecord(
            "conv-project", "source-native", "output-converted",
            "KLayout", "0.29", "GDS-to-OASIS",
            "approved", "reviewer/eda-lead", "2026-12-09T01:00:00Z",
        )
        with self.assertRaisesRegex(ValueError, "same project"):
            self.registry.record_conversion(conversion)

    def test_approved_conversion_requires_reviewer_and_time(self):
        with self.assertRaisesRegex(ValueError, "reviewer_ref and reviewed_at"):
            ArtifactConversionRecord(
                "conv-1", "source", "output", "tool", "1.0", "convert", "approved"
            )


if __name__ == "__main__":
    unittest.main()
