import unittest

from idiot.ai import ProviderFailureKind, classify_provider_failure
from idiot.exceptions import (
    ProviderAuthenticationError, ProviderCapabilityError, ProviderCircuitOpenError, ProviderFailureError,
    ProviderInvalidRequestError, ProviderMalformedResponseError,
    ProviderNotConfiguredError, ProviderRateLimitError, ProviderRequestError,
    ProviderTimeoutError, ProviderTransportError, ProviderUnavailableError,
    StructuredOutputValidationError, ToolCallingProtocolError,
    provider_connection_error, provider_http_error,
)


class ProviderFailureClassificationTests(unittest.TestCase):
    def test_http_statuses_map_to_stable_typed_failures(self):
        cases = (
            (400, ProviderInvalidRequestError, ProviderFailureKind.INVALID_REQUEST),
            (401, ProviderAuthenticationError, ProviderFailureKind.AUTHENTICATION),
            (403, ProviderAuthenticationError, ProviderFailureKind.AUTHENTICATION),
            (408, ProviderTimeoutError, ProviderFailureKind.TIMEOUT),
            (429, ProviderRateLimitError, ProviderFailureKind.RATE_LIMITED),
            (500, ProviderUnavailableError, ProviderFailureKind.UNAVAILABLE),
            (503, ProviderUnavailableError, ProviderFailureKind.UNAVAILABLE),
            (504, ProviderTimeoutError, ProviderFailureKind.TIMEOUT),
        )
        for status, error_type, kind in cases:
            with self.subTest(status=status):
                error = provider_http_error(status)
                self.assertIsInstance(error, error_type)
                self.assertIsInstance(error, ProviderRequestError)
                self.assertEqual(error.status_code, status)
                self.assertIs(classify_provider_failure(error), kind)

    def test_transport_and_timeout_errors_are_distinguished(self):
        import socket
        from urllib.error import URLError
        timeout = provider_connection_error(URLError(socket.timeout("private detail")))
        transport = provider_connection_error(URLError("private detail"))
        self.assertIsInstance(timeout, ProviderTimeoutError)
        self.assertIsInstance(transport, ProviderTransportError)
        self.assertIs(classify_provider_failure(timeout), ProviderFailureKind.TIMEOUT)
        self.assertIs(classify_provider_failure(transport), ProviderFailureKind.TRANSPORT)
        self.assertNotIn("private detail", str(timeout))
        self.assertNotIn("private detail", str(transport))

    def test_service_and_provider_failure_families_are_classified(self):
        cases = (
            (ProviderNotConfiguredError("missing"), ProviderFailureKind.CONFIGURATION),
            (ProviderCircuitOpenError("all routes open"), ProviderFailureKind.CIRCUIT_OPEN),
            (ProviderCapabilityError("unsupported"), ProviderFailureKind.CAPABILITY),
            (ProviderAuthenticationError("auth"), ProviderFailureKind.AUTHENTICATION),
            (ProviderInvalidRequestError("invalid"), ProviderFailureKind.INVALID_REQUEST),
            (ProviderRateLimitError("limited"), ProviderFailureKind.RATE_LIMITED),
            (ProviderTimeoutError("timeout"), ProviderFailureKind.TIMEOUT),
            (ProviderTransportError("transport"), ProviderFailureKind.TRANSPORT),
            (ProviderUnavailableError("offline"), ProviderFailureKind.UNAVAILABLE),
            (ProviderMalformedResponseError("malformed"), ProviderFailureKind.MALFORMED_RESPONSE),
            (StructuredOutputValidationError("schema"), ProviderFailureKind.VALIDATION),
            (ToolCallingProtocolError("tool protocol"), ProviderFailureKind.TOOL_PROTOCOL),
            (ProviderRequestError("legacy generic error"), ProviderFailureKind.UNKNOWN),
            (RuntimeError("unrecognized"), ProviderFailureKind.UNKNOWN),
        )
        for error, expected in cases:
            with self.subTest(error=type(error).__name__):
                self.assertIs(classify_provider_failure(error), expected)

    def test_failure_base_preserves_legacy_exception_compatibility(self):
        error = ProviderFailureError("failure", status_code=502)
        self.assertIsInstance(error, ProviderRequestError)
        self.assertEqual(error.failure_kind, "unknown")
        self.assertEqual(error.status_code, 502)


if __name__ == "__main__":
    unittest.main()
