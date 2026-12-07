import json
import unittest

from idiot.quenting import (
    PDKManifest,
    TechnologyLayer,
    import_pdk_manifest,
    validate_pdk_manifest,
)


def _manifest():
    return PDKManifest(
        "demo-pdk",
        "rev-2026.1",
        "um",
        (
            TechnologyLayer("M1", 10, 0, "metal", "first routing metal",
                            {"thickness_um": 0.2}),
            TechnologyLayer("V1", 11, 0, "via", "via between M1 and M2"),
            TechnologyLayer("M2", 12, 0, "metal", "second routing metal"),
        ),
        "synthetic fixture: docs/pdk/demo-pdk/rev-2026.1",
        foundry="Example Foundry (caller-declared)",
        metadata={"fixture": True, "process_family": "synthetic"},
    )


class PDKManifestImportTests(unittest.TestCase):
    def test_valid_manifest_imports_and_reports_declared_layers(self):
        result = import_pdk_manifest(_manifest().as_dict())
        self.assertTrue(result.report.passed)
        self.assertEqual(result.report.pdk_id, "demo-pdk")
        self.assertEqual(result.report.revision, "rev-2026.1")
        self.assertEqual(result.report.layer_count, 3)
        self.assertEqual(result.manifest.units, "um")
        self.assertTrue(any("not independently authenticated" in warning
                            for warning in result.report.warnings))
        self.assertTrue(any("not a DRC/LVS rule deck" in warning
                            for warning in result.report.warnings))

    def test_json_import_schema_roundtrip_and_digest_are_stable(self):
        manifest = _manifest()
        encoded = manifest.canonical_json()
        result = import_pdk_manifest(encoded)
        self.assertEqual(result.manifest.canonical_json(), encoded)
        self.assertEqual(result.manifest.digest(), manifest.digest())
        self.assertEqual(len(manifest.digest()), 64)
        self.assertEqual(result.as_dict()["manifest_digest"], manifest.digest())

    def test_layer_order_does_not_change_canonical_manifest_identity(self):
        first = _manifest()
        second = PDKManifest(
            first.pdk_id, first.revision, first.units,
            tuple(reversed(first.layers)), first.source_provenance,
            first.foundry, first.metadata,
        )
        self.assertEqual(first.canonical_json(), second.canonical_json())
        self.assertEqual(first.digest(), second.digest())

    def test_duplicate_layer_names_and_numeric_mappings_fail_validation(self):
        manifest = PDKManifest(
            "duplicate-pdk", "r1", "nm",
            (
                TechnologyLayer("M1", 1, 0, "metal"),
                TechnologyLayer("M1", 2, 0, "metal"),
                TechnologyLayer("V1", 1, 0, "via"),
            ),
            "synthetic duplicate fixture",
        )
        report = validate_pdk_manifest(manifest)
        self.assertFalse(report.passed)
        codes = {issue.code for issue in report.errors}
        self.assertIn("duplicate_layer_name", codes)
        self.assertIn("duplicate_layer_mapping", codes)

    def test_empty_layer_map_is_rejected_by_validation(self):
        manifest = PDKManifest("empty", "r1", "um", (), "empty test fixture")
        report = validate_pdk_manifest(manifest)
        self.assertFalse(report.passed)
        self.assertIn("empty_layer_map", {item.code for item in report.errors})

    def test_schema_units_numeric_fields_and_metadata_fail_closed(self):
        with self.assertRaises(ValueError):
            TechnologyLayer("M1", True, 0, "metal")
        with self.assertRaises(ValueError):
            TechnologyLayer("M1", 1, -1, "metal")
        with self.assertRaises(ValueError):
            TechnologyLayer("M1", 1, 0, "")
        with self.assertRaises(ValueError):
            TechnologyLayer("M1", 1, 0, "metal", metadata={"nan": float("nan")})
        with self.assertRaises(ValueError):
            PDKManifest("pdk", "r1", "inch", (), "provenance")
        with self.assertRaises(ValueError):
            PDKManifest("pdk", "r1", "um", (), "")
        with self.assertRaises(ValueError):
            PDKManifest("pdk", "r1", "um", (), "source", schema_version="99.0")

    def test_unknown_missing_and_malformed_schema_documents_are_rejected(self):
        payload = _manifest().as_dict()
        with self.assertRaises(ValueError):
            PDKManifest.from_dict({"pdk_id": "missing"})
        altered = dict(payload)
        altered["unexpected"] = True
        with self.assertRaises(ValueError):
            PDKManifest.from_dict(altered)
        altered = dict(payload)
        altered["layers"] = [dict(payload["layers"][0], extra=True)]
        with self.assertRaises(ValueError):
            PDKManifest.from_dict(altered)
        with self.assertRaisesRegex(ValueError, "valid JSON"):
            import_pdk_manifest("{not-json")

    def test_non_mapping_import_input_is_rejected(self):
        with self.assertRaises(TypeError):
            import_pdk_manifest(42)


if __name__ == "__main__":
    unittest.main()
