import os
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from idiot.creative import (
    DaVinciResolveAdapter,
    EditSequence,
    ResolveIntegrationError,
)


class DaVinciResolveAdapterTests(unittest.TestCase):
    def setUp(self):
        self.adapter = DaVinciResolveAdapter()

    def test_capabilities_are_reported_without_application_detection(self):
        with patch(
            "idiot.creative.resolve_adapter.OpenTimelineIOAdapter.is_available",
            return_value=True,
        ) as available:
            report = self.adapter.capabilities()
        available.assert_called_once_with()
        self.assertTrue(report.otio_handoff)
        self.assertIsNone(report.resolve_detected)
        self.assertIsNone(report.resolve_scripting)
        self.assertFalse(report.workflow_integration)

    def test_host_can_supply_explicit_detection_results(self):
        with patch(
            "idiot.creative.resolve_adapter.OpenTimelineIOAdapter.is_available",
            return_value=False,
        ):
            report = self.adapter.capabilities(
                resolve_detected=True,
                resolve_scripting=False,
            )
        self.assertFalse(report.otio_handoff)
        self.assertTrue(report.resolve_detected)
        self.assertFalse(report.resolve_scripting)

    def test_prepare_handoff_verifies_and_returns_package_paths(self):
        with tempfile.TemporaryDirectory() as directory:
            timeline = os.path.join(directory, "timeline.otio")
            with open(timeline, "w", encoding="utf-8") as stream:
                stream.write("placeholder")
            package = SimpleNamespace(
                root_path=directory,
                timeline_path=timeline,
            )
            with patch(
                "idiot.creative.resolve_adapter.verify_production_package",
                return_value=package,
            ) as verify:
                result = self.adapter.prepare_handoff(directory)
        verify.assert_called_once_with(directory)
        self.assertEqual(result.package, package)
        self.assertEqual(result.package_directory, os.path.realpath(directory))
        self.assertEqual(result.timeline_path, os.path.realpath(timeline))
        self.assertIn("not launched", result.instructions)

    def test_invalid_package_is_rejected_before_handoff(self):
        with patch(
            "idiot.creative.resolve_adapter.verify_production_package",
            side_effect=ValueError("tampered"),
        ):
            with self.assertRaises(ValueError):
                self.adapter.prepare_handoff("/not-a-real-package")

    def test_propose_import_returns_sequence_without_mutating_a_project(self):
        sequence = EditSequence(
            sequence_id="sequence-proposed",
            name="Resolve export",
            frame_rate_numerator=24,
        )
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "resolve-export.otio")
            with open(path, "w", encoding="utf-8") as stream:
                stream.write("placeholder")
            with patch.object(
                self.adapter._otio_adapter,
                "read_from_file",
                return_value=sequence,
            ) as read:
                proposal = self.adapter.propose_import(
                    path,
                    asset_resolver=lambda target: "resolved-asset",
                    fallback_frame_rate_numerator=24,
                )
        self.assertIs(proposal.sequence, sequence)
        self.assertEqual(proposal.source_path, os.path.realpath(path))
        self.assertTrue(proposal.notes)
        kwargs = read.call_args.kwargs
        self.assertEqual(kwargs["fallback_frame_rate_numerator"], 24)
        self.assertEqual(kwargs["fallback_frame_rate_denominator"], 1)
        self.assertTrue(callable(kwargs["asset_resolver"]))

    def test_import_requires_otio_extension_and_regular_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "timeline.txt")
            with open(path, "w", encoding="utf-8") as stream:
                stream.write("not otio")
            with self.assertRaises(ResolveIntegrationError):
                self.adapter.propose_import(path)

            otio_path = os.path.join(directory, "timeline.otio")
            with open(otio_path, "w", encoding="utf-8") as stream:
                stream.write("placeholder")
            with self.assertRaises(ResolveIntegrationError):
                self.adapter.propose_import(directory)

    def test_core_import_does_not_load_resolve_sdk_or_otio(self):
        code = (
            "import sys; import idiot.creative; "
            "assert 'DaVinciResolveScript' not in sys.modules; "
            "assert 'opentimelineio' not in sys.modules"
        )
        subprocess.run([sys.executable, "-c", code], check=True)


if __name__ == "__main__":
    unittest.main()
