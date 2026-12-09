import pickle
import unittest

from idiot.eda.secrets import (
    SecretLease,
    SecretProviderBoundary,
    SecretReference,
)


class FakeSecretProvider:
    def __init__(self, value=b"unit-test-secret"):
        self.value = value
        self.calls = []

    def get_secret(self, secret_id, version=None):
        self.calls.append((secret_id, version))
        return self.value


class SecretProviderBoundaryTests(unittest.TestCase):
    def test_public_exports_and_immutable_reference(self):
        from idiot.eda import SECRET_PROVIDER_SCHEMA_VERSION, SecretProviderBoundary as PublicBoundary
        self.assertEqual(SECRET_PROVIDER_SCHEMA_VERSION, "1.0")
        self.assertIs(PublicBoundary, SecretProviderBoundary)
        reference = SecretReference("vault_a", "key")
        with self.assertRaises(AttributeError):
            reference.secret_id = "changed"

    def test_reference_contains_only_opaque_metadata(self):
        reference = SecretReference(
            "vault_a", "eda/provider/kicad", "v3", ("signing", "license")
        )
        self.assertEqual(reference.as_dict(), {
            "provider_id": "vault_a",
            "secret_id": "eda/provider/kicad",
            "version": "v3",
            "allowed_purposes": ["signing", "license"],
        })
        self.assertNotIn("unit-test-secret", repr(reference))

    def test_rejects_invalid_reference_metadata(self):
        with self.assertRaises(ValueError):
            SecretReference("../vault", "key")
        with self.assertRaises(ValueError):
            SecretReference("vault", "key", allowed_purposes=("signing", "signing"))
        with self.assertRaises(ValueError):
            SecretReference("vault", "key\nsecret")

    def test_requires_host_configured_provider_and_authorizer(self):
        with self.assertRaises(ValueError):
            SecretProviderBoundary({}, lambda reference, purpose: True)
        with self.assertRaises(TypeError):
            SecretProviderBoundary({"vault": object()}, lambda reference, purpose: True)
        with self.assertRaises(TypeError):
            SecretProviderBoundary({"vault": FakeSecretProvider()}, None)

    def test_resolves_only_after_host_authorization(self):
        provider = FakeSecretProvider()
        decisions = []
        boundary = SecretProviderBoundary(
            {"vault_a": provider},
            lambda reference, purpose: decisions.append((reference.secret_id, purpose)) or True,
        )
        reference = SecretReference("vault_a", "kicad-license", allowed_purposes=("license",))
        with boundary.resolve(reference, "license") as secret:
            self.assertEqual(bytes(secret), b"unit-test-secret")
        self.assertEqual(decisions, [("kicad-license", "license")])
        self.assertEqual(provider.calls, [("kicad-license", None)])

    def test_denies_disallowed_purpose_without_provider_call(self):
        provider = FakeSecretProvider()
        boundary = SecretProviderBoundary({"vault_a": provider}, lambda ref, purpose: True)
        reference = SecretReference("vault_a", "key", allowed_purposes=("signing",))
        with self.assertRaises(PermissionError):
            boundary.resolve(reference, "license")
        self.assertEqual(provider.calls, [])

    def test_denies_missing_or_failed_host_authorization(self):
        reference = SecretReference("vault_a", "key")
        for authorizer in (lambda ref, purpose: False,
                           lambda ref, purpose: (_ for _ in ()).throw(ValueError("sensitive"))):
            boundary = SecretProviderBoundary({"vault_a": FakeSecretProvider()}, authorizer)
            with self.assertRaises(PermissionError) as caught:
                boundary.resolve(reference, "license")
            self.assertNotIn("sensitive", str(caught.exception))

    def test_provider_errors_are_sanitized(self):
        class BrokenProvider:
            def get_secret(self, secret_id, version=None):
                raise RuntimeError("unit-test-secret leaked by provider")
        boundary = SecretProviderBoundary({"vault_a": BrokenProvider()}, lambda ref, purpose: True)
        with self.assertRaises(RuntimeError) as caught:
            boundary.resolve(SecretReference("vault_a", "key"), "license")
        self.assertNotIn("unit-test-secret", str(caught.exception))
        self.assertNotIn("unit-test-secret", repr(caught.exception.__cause__))

    def test_lease_closes_and_cannot_be_serialized(self):
        reference = SecretReference("vault_a", "key")
        lease = SecretLease(reference, b"unit-test-secret")
        view = lease.__enter__()
        self.assertEqual(bytes(view), b"unit-test-secret")
        with self.assertRaises(TypeError):
            pickle.dumps(lease)
        lease.close()
        self.assertTrue(lease.closed)
        self.assertEqual(bytes(lease._buffer), b"\x00" * len(b"unit-test-secret"))
        with self.assertRaises(ValueError):
            bytes(view)
        with self.assertRaises(RuntimeError):
            lease.__enter__()

    def test_text_and_bytearray_provider_values_are_supported(self):
        for value, expected in (("hello", b"hello"), (bytearray(b"hello"), b"hello")):
            boundary = SecretProviderBoundary(
                {"vault_a": FakeSecretProvider(value)}, lambda ref, purpose: True
            )
            with boundary.resolve(SecretReference("vault_a", "key"), "license") as secret:
                self.assertEqual(bytes(secret), expected)

    def test_rejects_empty_or_non_byte_provider_values(self):
        for value in (b"", 42, None):
            boundary = SecretProviderBoundary(
                {"vault_a": FakeSecretProvider(value)}, lambda ref, purpose: True
            )
            with self.assertRaises(RuntimeError):
                boundary.resolve(SecretReference("vault_a", "key"), "license")


if __name__ == "__main__":
    unittest.main()
