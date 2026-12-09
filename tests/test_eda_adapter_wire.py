import unittest

from idiot.eda.adapter_wire import (
    ADAPTER_WIRE_PROTOCOL, AdapterWireHandshake, decode_message,
    encode_error, encode_request, encode_response, evaluate_handshake_compatibility,
)
from idiot.eda.compatibility import UEIF_API_VERSION
from idiot.eda.contracts import ToolCapabilities


class AdapterWireTests(unittest.TestCase):
    def capabilities(self):
        return ToolCapabilities(
            adapter_id="sample.adapter",
            adapter_version="1.2.0",
            tool_name="Sample Tool",
            tool_version="2026.1",
            operations=("inspect", "export"),
            input_formats=("application/json",),
            output_formats=("application/json",),
        )

    def handshake(self):
        return AdapterWireHandshake(
            "sample.adapter", "1.2.0", "1.0.0", "1.4.0", self.capabilities()
        )

    def test_request_round_trip_and_method_allowlist(self):
        line = encode_request("req-1", "submit", {"operation": "inspect"})
        decoded = decode_message(line)
        self.assertEqual(decoded["protocol"], ADAPTER_WIRE_PROTOCOL)
        self.assertEqual(decoded["method"], "submit")
        self.assertEqual(decoded["params"]["operation"], "inspect")
        with self.assertRaises(ValueError):
            encode_request("req-2", "execute_shell", {})

    def test_response_and_error_round_trip(self):
        self.assertEqual(decode_message(encode_response("r1", {"job_id": "job-1"}))["result"]["job_id"], "job-1")
        error = decode_message(encode_error("r2", "provider_error", "failed"))
        self.assertEqual(error["error"]["code"], "provider_error")

    def test_rejects_duplicate_keys_and_unknown_fields(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            decode_message('{"protocol":"ueif.adapter.v1","protocol":"bad","kind":"request","id":"1","method":"status","params":{}}')
        with self.assertRaisesRegex(ValueError, "unsupported fields"):
            decode_message('{"protocol":"ueif.adapter.v1","kind":"request","id":"1","method":"status","params":{},"extra":true}')

    def test_rejects_unknown_protocol_method_and_non_finite_numbers(self):
        with self.assertRaisesRegex(ValueError, "protocol"):
            decode_message('{"protocol":"ueif.adapter.v2","kind":"request","id":"1","method":"status","params":{}}')
        with self.assertRaisesRegex(ValueError, "method"):
            decode_message('{"protocol":"ueif.adapter.v1","kind":"request","id":"1","method":"shell","params":{}}')
        with self.assertRaisesRegex(ValueError, "non-finite"):
            decode_message('{"protocol":"ueif.adapter.v1","kind":"response","id":"1","result":{"x":NaN}}')

    def test_rejects_invalid_utf8_and_oversized_messages(self):
        with self.assertRaisesRegex(ValueError, "UTF-8"):
            decode_message(b"\xff")
        with self.assertRaisesRegex(ValueError, "maximum size"):
            decode_message(" " * (1024 * 1024 + 1))

    def test_handshake_round_trip_and_compatibility(self):
        handshake = self.handshake()
        restored = AdapterWireHandshake.from_dict(handshake.as_dict())
        self.assertEqual(restored.as_dict(), handshake.as_dict())
        compatibility = evaluate_handshake_compatibility(restored)
        self.assertTrue(compatibility.compatible)
        self.assertEqual(compatibility.host_version.__str__(), UEIF_API_VERSION)

    def test_handshake_rejects_identity_mismatch_and_major_range(self):
        with self.assertRaisesRegex(ValueError, "adapter_id"):
            AdapterWireHandshake(
                "other.adapter", "1.2.0", "1.0.0", "1.4.0", self.capabilities()
            )
        with self.assertRaisesRegex(ValueError, "same-major"):
            AdapterWireHandshake(
                "sample.adapter", "1.2.0", "1.0.0", "2.0.0", self.capabilities()
            )

    def test_host_api_mismatch_is_reported_without_loading_code(self):
        compatibility = evaluate_handshake_compatibility(
            self.handshake(), host_api_version="2.0.0"
        )
        self.assertFalse(compatibility.compatible)
        self.assertIn("different major", compatibility.reason)


if __name__ == "__main__":
    unittest.main()
