import unittest

from idiot.quenting import (
    DesignRule, DesignRuleDeck, GeometryExportArtifact, GeometryExportCapabilities,
    GeometryExportRequest, GeometryExportResult, GeometryExportRunner,
    GeometryLayerBinding, PDKManifest, QuantumChipLayout, TechnologyLayer,
    validate_layout_geometry,
)


def _pdk(units="um"):
    return PDKManifest(
        "synthetic-qpu", "rev-2", units,
        (TechnologyLayer("QUBIT", 10, 0, "device"),
         TechnologyLayer("ROUTE", 20, 0, "metal")),
        "synthetic Q7.6 fixture; not a foundry PDK",
    )


def _layout():
    layout = QuantumChipLayout(120, 100, min_spacing_um=5)
    layout.place_qubit("Q0", 25, 50, diameter_um=20, kind="transmon")
    layout.place_qubit("Q1", 95, 50, diameter_um=20, kind="transmon")
    layout.connect("C01", "Q0", "Q1", width_um=3)
    return layout


def _bindings():
    return (
        GeometryLayerBinding("qubit", "QUBIT", "device"),
        GeometryLayerBinding("coupler", "ROUTE", "metal"),
    )


def _report(layout=None, pdk=None, bindings=None):
    return validate_layout_geometry(
        "chip-a", "design-r3", layout or _layout(), pdk or _pdk(),
        _bindings() if bindings is None else bindings,
    )


def _sha(char):
    return char * 64


class _Adapter:
    capabilities = GeometryExportCapabilities(
        "fixture-exporter", "1.0", "synthetic-writer", "2026.1", ("gdsii", "oasis")
    )

    def __init__(self, status="exported", request_digest=None, adapter_id=None):
        self.status = status
        self.request_digest = request_digest
        self.adapter_id = adapter_id

    def run(self, request):
        return GeometryExportResult(
            request.output_format,
            self.adapter_id or self.capabilities.adapter_id,
            self.capabilities.adapter_version, self.capabilities.tool_name,
            self.capabilities.tool_version,
            self.request_digest or request.digest(), self.status,
            GeometryExportArtifact(
                "chip.gds" if request.output_format == "gdsii" else "chip.oas",
                "artifact://synthetic/chip",
                "application/octet-stream", _sha("a"),
            ) if self.status == "exported" else None,
            "synthetic fixture only",
        )


class Q76GeometryValidationTests(unittest.TestCase):
    def test_explicit_mapping_and_geometry_are_accepted(self):
        report = _report()
        self.assertTrue(report.passed)
        self.assertEqual(len(report.geometry), 3)
        self.assertEqual(report.pdk_manifest_digest, _pdk().digest())
        self.assertEqual({item["layer_name"] for item in report.geometry},
                         {"QUBIT", "ROUTE"})
        self.assertEqual(report.as_dict()["scope"],
                         "technology_layer_mapping_and_parametric_geometry_only")

    def test_missing_or_duplicate_geometry_mapping_fails(self):
        missing = _report(bindings=(GeometryLayerBinding("qubit", "QUBIT", "device"),))
        self.assertFalse(missing.passed)
        self.assertIn("missing_layer_mapping", {item.code for item in missing.errors})
        duplicate = _report(bindings=(
            GeometryLayerBinding("qubit", "QUBIT", "device"),
            GeometryLayerBinding("qubit", "ROUTE", "metal"),
        ))
        self.assertFalse(duplicate.passed)
        self.assertIn("duplicate_geometry_kind_mapping",
                      {item.code for item in duplicate.errors})

    def test_unknown_layer_and_purpose_mismatch_fail(self):
        report = _report(bindings=(
            GeometryLayerBinding("qubit", "MISSING", "device"),
            GeometryLayerBinding("coupler", "ROUTE", "device"),
        ))
        codes = {item.code for item in report.errors}
        self.assertIn("unknown_pdk_layer", codes)
        self.assertIn("layer_purpose_mismatch", codes)

    def test_unit_mismatch_fails_without_conversion(self):
        report = _report(pdk=_pdk("nm"))
        self.assertFalse(report.passed)
        self.assertIn("unit_mismatch", {item.code for item in report.errors})

    def test_coupler_width_outside_outline_fails(self):
        layout = QuantumChipLayout(100, 100)
        layout.place_qubit("Q0", 15, 50, diameter_um=10)
        layout.place_qubit("Q1", 95, 50, diameter_um=10)
        layout.connect("C01", "Q0", "Q1", width_um=20)
        report = _report(layout=layout)
        self.assertFalse(report.passed)
        self.assertIn("coupler_out_of_bounds", {item.code for item in report.errors})

    def test_optional_rule_deck_must_match_pdk_but_is_not_evaluated(self):
        pdk = _pdk()
        deck = DesignRuleDeck(
            "rules-a", "r1", pdk.pdk_id, pdk.revision, pdk.digest(),
            "caller-declared synthetic rules",
            (DesignRule("Q.MIN", "min_width", 1.0, "um", "layer", ("QUBIT",),
                        source_reference="fixture#Q.MIN"),),
        )
        report = validate_layout_geometry(
            "chip-a", "r3", _layout(), pdk, _bindings(), design_rule_deck=deck
        )
        self.assertTrue(report.passed)
        self.assertTrue(any("not evaluated" in item for item in report.warnings))
        wrong = DesignRuleDeck(
            "rules-b", "r1", "other-pdk", "r9", _sha("b"),
            "wrong binding",
            (DesignRule("Q.MIN", "min_width", 1.0, "um", "layer", ("QUBIT",),
                        source_reference="fixture#Q.MIN"),),
        )
        rejected = validate_layout_geometry(
            "chip-a", "r3", _layout(), pdk, _bindings(), design_rule_deck=wrong
        )
        self.assertFalse(rejected.passed)
        self.assertIn("invalid_design_rule_binding",
                      {item.code for item in rejected.errors})

    def test_geometry_digest_is_deterministic(self):
        first = _report()
        layout = QuantumChipLayout(120, 100, min_spacing_um=5)
        layout.place_qubit("Q1", 95, 50, diameter_um=20, kind="transmon")
        layout.place_qubit("Q0", 25, 50, diameter_um=20, kind="transmon")
        layout.connect("C01", "Q0", "Q1", width_um=3)
        second = _report(layout=layout, bindings=tuple(reversed(_bindings())))
        self.assertEqual(first.layout_digest, second.layout_digest)
        self.assertEqual(first.as_dict()["geometry"], second.as_dict()["geometry"])

    def test_export_request_requires_passed_validation_and_known_format(self):
        with self.assertRaises(ValueError):
            GeometryExportRequest("x", "gdsii", _report(pdk=_pdk("nm")))
        with self.assertRaises(ValueError):
            GeometryExportRequest("x", "dxf", _report())
        request = GeometryExportRequest("export-1", "gdsii", _report())
        self.assertEqual(len(request.digest()), 64)

    def test_explicit_adapter_export_is_accepted(self):
        request = GeometryExportRequest("export-1", "gdsii", _report())
        report = GeometryExportRunner().run(request, _Adapter())
        self.assertTrue(report.accepted)
        self.assertTrue(report.exported)
        self.assertEqual(report.status, "exported")
        self.assertEqual(report.artifact.media_type, "application/octet-stream")
        self.assertTrue(any("foundry mask set" in item for item in report.warnings))

    def test_unsupported_format_and_identity_mismatch_fail_closed(self):
        request = GeometryExportRequest("export-2", "oasis", _report())
        class GDSOnly:
            capabilities = GeometryExportCapabilities("gds", "1", "tool", "1", ("gdsii",))
            def run(self, request):
                raise AssertionError("must not run")
        unsupported = GeometryExportRunner().run(request, GDSOnly())
        self.assertFalse(unsupported.accepted)
        self.assertIn("unsupported_format", {item[0] for item in unsupported.errors})
        mismatch = GeometryExportRunner().run(request, _Adapter(adapter_id="other"))
        self.assertFalse(mismatch.accepted)
        self.assertIn("result_identity_mismatch", {item[0] for item in mismatch.errors})

    def test_adapter_exception_and_non_export_status_fail_closed(self):
        request = GeometryExportRequest("export-3", "gdsii", _report())
        class Broken:
            capabilities = _Adapter.capabilities
            def run(self, request):
                raise RuntimeError("writer unavailable")
        failed = GeometryExportRunner().run(request, Broken())
        self.assertFalse(failed.accepted)
        self.assertIn("adapter_execution_failed", {item[0] for item in failed.errors})
        unknown = GeometryExportRunner().run(
            request, _Adapter(status="unknown")
        )
        self.assertFalse(unknown.accepted)
        self.assertIn("export_not_completed", {item[0] for item in unknown.errors})

    def test_invalid_inputs_and_result_contracts_are_rejected(self):
        with self.assertRaises(ValueError):
            GeometryLayerBinding("mask", "M1", "metal")
        with self.assertRaises(TypeError):
            validate_layout_geometry("x", "r1", object(), _pdk(), ())
        with self.assertRaises(ValueError):
            GeometryExportCapabilities("a", "1", "tool", "1", ("gds",))
        with self.assertRaises(ValueError):
            GeometryExportResult("gdsii", "a", "1", "tool", "1", _sha("a"),
                                 "exported", None)
        with self.assertRaises(ValueError):
            GeometryExportArtifact("x", "uri:x", "application/octet-stream", "bad")


if __name__ == "__main__":
    unittest.main()
