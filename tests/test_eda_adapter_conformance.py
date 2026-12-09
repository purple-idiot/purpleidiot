import hashlib
import unittest

from idiot.eda import (
    AdapterBase,
    AdapterConformanceCheck,
    AdapterConformanceReport,
    ArtifactRef,
    DesignRef,
    EDARequest,
    ToolCapabilities,
    check_adapter_conformance,
)


def make_request():
    payload = b"{}"
    return EDARequest(
        request_id="conformance-request",
        project_id="conformance-project",
        design_ref=DesignRef("synthetic", "design-1", "revision-1"),
        operation="inspect",
        input_artifacts=(ArtifactRef(
            "input-1", "input", "application/json", "test://input",
            hashlib.sha256(payload).hexdigest(), len(payload),
        ),),
    )


class GoodAdapter(AdapterBase):
    def __init__(self):
        super().__init__(ToolCapabilities(
            "test.good", "1.0.0", "Synthetic", "1",
            ("inspect",), ("application/json",), ("application/json",),
        ))
        self.calls = []

    def submit(self, request):
        self.calls.append("submit")
        return "provider-job-1"

    def status(self, job_id):
        self.calls.append("status")
        return "queued"

    def cancel(self, job_id):
        self.calls.append("cancel")
        return True


class BadAdapter(GoodAdapter):
    def submit(self, request):
        return ""


class TimeoutAdapter(GoodAdapter):
    def submit(self, request):
        raise TimeoutError("provider timeout; api_key=top-secret")


class SecretFailureAdapter(GoodAdapter):
    def submit(self, request):
        raise RuntimeError("authorization: Bearer top.secret.token")


class AdapterConformanceSuiteTests(unittest.TestCase):
    def test_successful_adapter_passes_all_contract_checks(self):
        adapter = GoodAdapter()
        report = check_adapter_conformance(adapter, make_request())
        self.assertTrue(report.passed)
        self.assertEqual(report.failed_checks, ())
        self.assertEqual(
            [check.name for check in report.checks],
            ["protocol", "capabilities", "validate", "submit", "status", "cancel"],
        )
        self.assertEqual(adapter.calls, ["submit", "status", "cancel"])

    def test_malformed_provider_job_id_fails_closed(self):
        report = check_adapter_conformance(BadAdapter(), make_request())
        self.assertFalse(report.passed)
        self.assertEqual(report.failed_checks, ("submit",))
        self.assertEqual(
            [item.status for item in report.checks[-2:]],
            ["skipped", "skipped"],
        )

    def test_invalid_status_and_cancellation_output_are_reported(self):
        class MalformedLifecycleAdapter(GoodAdapter):
            def status(self, job_id):
                return {"state": "queued"}

            def cancel(self, job_id):
                return 1

        report = check_adapter_conformance(MalformedLifecycleAdapter(), make_request())
        self.assertFalse(report.passed)
        self.assertEqual(report.failed_checks, ("status", "cancel"))

    def test_timeout_exception_is_reported_without_claiming_enforcement(self):
        report = check_adapter_conformance(TimeoutAdapter(), make_request())
        self.assertFalse(report.passed)
        submit = next(item for item in report.checks if item.name == "submit")
        self.assertEqual(submit.error_code, "adapter_error")
        self.assertIn("provider timeout", submit.message)
        self.assertNotIn("top-secret", submit.message)
        self.assertEqual(report.checks[-1].status, "skipped")

    def test_provider_exception_secrets_are_redacted(self):
        report = check_adapter_conformance(SecretFailureAdapter(), make_request())
        submit = next(item for item in report.checks if item.name == "submit")
        self.assertEqual(submit.status, "failed")
        self.assertNotIn("top.secret.token", submit.message)
        self.assertIn("[REDACTED]", submit.message)

    def test_invalid_adapter_protocol_is_rejected_without_calls(self):
        report = check_adapter_conformance(object(), make_request())
        self.assertFalse(report.passed)
        self.assertEqual(report.failed_checks, ("protocol",))

    def test_invalid_request_is_rejected_before_provider_methods(self):
        adapter = GoodAdapter()
        report = check_adapter_conformance(adapter, {})
        self.assertFalse(report.passed)
        self.assertEqual(report.failed_checks, ("request",))
        self.assertEqual(adapter.calls, [])

    def test_report_is_immutable_and_serializable(self):
        report = check_adapter_conformance(GoodAdapter(), make_request())
        payload = report.as_dict()
        self.assertTrue(payload["passed"])
        self.assertEqual(payload["adapter_id"], "test.good")
        with self.assertRaises((AttributeError, TypeError)):
            report.checks[0].status = "failed"

    def test_check_value_rejects_unknown_status(self):
        with self.assertRaisesRegex(ValueError, "status"):
            AdapterConformanceCheck("test", "green")

    def test_report_rejects_untyped_checks(self):
        with self.assertRaisesRegex(TypeError, "AdapterConformanceCheck"):
            AdapterConformanceReport("test.adapter", ("passed",))


if __name__ == "__main__":
    unittest.main()
