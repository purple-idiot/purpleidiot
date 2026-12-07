"""Acceptance tests for Quenting Q8.5 security and audit contracts."""
import json
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

from idiot.quenting.security_audit import (
    CredentialAccessPolicy,
    CredentialBroker,
    CredentialGrant,
    CredentialLease,
    CredentialReference,
    CredentialRequest,
    CredentialResolutionError,
    SECURITY_AUDIT_SCHEMA_VERSION,
    SecurityAuditEvent,
    SecurityAuditError,
    SQLiteAuditLog,
    redact_sensitive,
)


def future(minutes=10):
    return (datetime.now(timezone.utc) + timedelta(minutes=minutes)).isoformat()


def grant(**overrides):
    values = dict(
        principal="operator:alice",
        provider_id="provider:ion",
        resource_id="device:qpu-1",
        operations=("execute",),
        scopes=("job:submit", "job:read"),
        authorization_id="auth-123",
        expires_at_utc=future(),
    )
    values.update(overrides)
    return CredentialGrant(**values)


def request(**overrides):
    values = dict(
        principal="operator:alice",
        provider_id="provider:ion",
        resource_id="device:qpu-1",
        operation="execute",
        required_scopes=("job:submit",),
        authorization_id="auth-123",
    )
    values.update(overrides)
    return CredentialRequest(**values)


class Resolver:
    def __init__(self, secret="super-secret"):
        self.secret = secret
        self.calls = 0

    def resolve(self, reference):
        self.calls += 1
        return self.secret


class FailingResolver:
    def resolve(self, reference):
        raise RuntimeError("provider secret leaked if surfaced")


class FailingAudit:
    def append(self, event):
        raise RuntimeError("disk failure")


class SecurityAuditTests(unittest.TestCase):
    def setUp(self):
        self.log = SQLiteAuditLog(":memory:")

    def tearDown(self):
        self.log.close()

    def test_schema_version(self):
        self.assertEqual(SECURITY_AUDIT_SCHEMA_VERSION, "1.0")

    def test_exact_grant_allows(self):
        self.assertTrue(CredentialAccessPolicy().authorize(grant(), request()))

    def test_principal_mismatch_denied(self):
        self.assertEqual(
            CredentialAccessPolicy().denial_reason(grant(), request(principal="operator:bob")),
            "principal_mismatch",
        )

    def test_provider_mismatch_denied(self):
        self.assertEqual(
            CredentialAccessPolicy().denial_reason(grant(), request(provider_id="provider:other")),
            "provider_mismatch",
        )

    def test_resource_mismatch_denied(self):
        self.assertEqual(
            CredentialAccessPolicy().denial_reason(grant(), request(resource_id="device:other")),
            "resource_mismatch",
        )

    def test_authorization_id_mismatch_denied(self):
        self.assertEqual(
            CredentialAccessPolicy().denial_reason(grant(), request(authorization_id="auth-other")),
            "authorization_mismatch",
        )

    def test_operation_not_granted_denied(self):
        self.assertEqual(
            CredentialAccessPolicy().denial_reason(grant(), request(operation="delete")),
            "operation_not_granted",
        )

    def test_missing_scope_denied(self):
        self.assertEqual(
            CredentialAccessPolicy().denial_reason(
                grant(scopes=("job:read",)), request()
            ),
            "scope_not_granted",
        )

    def test_expired_grant_denied(self):
        expired = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        self.assertEqual(
            CredentialAccessPolicy().denial_reason(
                grant(expires_at_utc=expired), request()
            ),
            "grant_expired",
        )

    def test_naive_expiry_rejected(self):
        with self.assertRaises(ValueError):
            grant(expires_at_utc="2030-01-01T00:00:00")

    def test_duplicate_scopes_rejected(self):
        with self.assertRaises(ValueError):
            grant(scopes=("read", "read"))

    def test_reference_provider_mismatch_fails_closed_before_resolve(self):
        resolver = Resolver()
        broker = CredentialBroker(resolver, self.log)
        with self.assertRaises(PermissionError):
            broker.acquire(
                CredentialReference("provider:other", "vault://secret/1"),
                grant(), request(), "corr-1"
            )
        self.assertEqual(resolver.calls, 0)
        self.assertEqual(self.log.read_events()[0]["event"]["reason_code"],
                         "credential_reference_provider_mismatch")

    def test_denied_grant_never_resolves_secret(self):
        resolver = Resolver()
        broker = CredentialBroker(resolver, self.log)
        with self.assertRaises(PermissionError):
            broker.acquire(
                CredentialReference("provider:ion", "vault://secret/1"),
                grant(operations=("read",)), request(), "corr-2"
            )
        self.assertEqual(resolver.calls, 0)
        self.assertEqual(self.log.read_events()[0]["event"]["decision"], "denied")

    def test_allowed_acquire_returns_redacted_lease(self):
        resolver = Resolver()
        broker = CredentialBroker(resolver, self.log)
        lease = broker.acquire(
            CredentialReference("provider:ion", "vault://secret/1"),
            grant(), request(), "corr-3"
        )
        self.assertEqual(lease.reveal(), "super-secret")
        self.assertNotIn("super-secret", repr(lease))
        self.assertNotIn("super-secret", str(lease))
        lease.close()
        with self.assertRaises(CredentialResolutionError):
            lease.reveal()

    def test_context_manager_closes_lease(self):
        lease = CredentialLease("vault://x", "private-value", future())
        with lease as active:
            self.assertEqual(active.reveal(), "private-value")
        with self.assertRaises(CredentialResolutionError):
            lease.reveal()

    def test_resolver_failure_is_sanitized(self):
        broker = CredentialBroker(FailingResolver(), self.log)
        with self.assertRaisesRegex(CredentialResolutionError, "host credential"):
            broker.acquire(
                CredentialReference("provider:ion", "vault://secret/1"),
                grant(), request(), "corr-4"
            )
        serialized = json.dumps(self.log.read_events())
        self.assertNotIn("provider secret leaked", serialized)

    def test_audit_failure_prevents_secret_resolution(self):
        resolver = Resolver()
        broker = CredentialBroker(resolver, FailingAudit())
        with self.assertRaises(SecurityAuditError):
            broker.acquire(
                CredentialReference("provider:ion", "vault://secret/1"),
                grant(), request(), "corr-5"
            )
        self.assertEqual(resolver.calls, 0)

    def test_sensitive_mapping_keys_redacted_recursively(self):
        result = redact_sensitive({
            "token": "top-secret",
            "nested": [{"api_key": "key-value", "safe": "ok"}],
        })
        self.assertEqual(result["token"], "[REDACTED]")
        self.assertEqual(result["nested"][0]["api_key"], "[REDACTED]")
        self.assertEqual(result["nested"][0]["safe"], "ok")

    def test_inline_bearer_and_assignment_redacted(self):
        value = redact_sensitive("Authorization: Bearer abc.def; token=secret123")
        self.assertNotIn("abc.def", value)
        self.assertNotIn("secret123", value)

    def test_private_key_block_redacted(self):
        value = redact_sensitive("-----BEGIN PRIVATE KEY-----\nabc\n-----END PRIVATE KEY-----")
        self.assertNotIn("\nabc\n", value)

    def test_non_finite_metadata_is_sanitized(self):
        event = SecurityAuditEvent(
            "alice", "test", "device", "allowed", "ok", "corr",
            metadata={"measurement": float("nan")}
        )
        self.assertEqual(event.metadata["measurement"], "[NON-FINITE]")

    def test_audit_chain_verifies(self):
        for index in range(3):
            self.log.append(SecurityAuditEvent(
                "alice", "test", "device", "allowed", "ok", "corr-{}".format(index)
            ))
        self.assertTrue(self.log.verify())
        self.assertEqual(len(self.log.read_events()), 3)

    def test_audit_triggers_reject_update_and_delete(self):
        self.log.append(SecurityAuditEvent("alice", "test", "device", "allowed", "ok", "corr"))
        with self.assertRaises(sqlite3.IntegrityError):
            self.log._connection.execute(
                "UPDATE security_audit_events SET event_json='{}' WHERE sequence=1"
            )
        with self.assertRaises(sqlite3.IntegrityError):
            self.log._connection.execute(
                "DELETE FROM security_audit_events WHERE sequence=1"
            )

    def test_audit_tampering_is_detected_and_append_fails_closed(self):
        self.log.append(SecurityAuditEvent("alice", "test", "device", "allowed", "ok", "corr"))
        self.log._connection.execute("DROP TRIGGER security_audit_no_update")
        self.log._connection.execute(
            "UPDATE security_audit_events SET event_json=? WHERE sequence=1",
            ('{"actor":"forged"}',)
        )
        self.assertFalse(self.log.verify())
        with self.assertRaises(SecurityAuditError):
            self.log.append(SecurityAuditEvent("alice", "test", "device", "allowed", "ok", "corr-2"))

    def test_audit_persists_and_verifies_after_reopen(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "audit.sqlite3")
            first = SQLiteAuditLog(path)
            first.append(SecurityAuditEvent("alice", "test", "device", "allowed", "ok", "corr"))
            first.close()
            second = SQLiteAuditLog(path)
            try:
                self.assertTrue(second.verify())
                self.assertEqual(len(second.read_events()), 1)
            finally:
                second.close()

    def test_audit_metadata_redacts_secrets_before_storage(self):
        self.log.append(SecurityAuditEvent(
            "alice", "test", "device", "allowed", "ok", "corr",
            metadata={"password": "do-not-store", "note": "token=abc123"}
        ))
        serialized = json.dumps(self.log.read_events())
        self.assertNotIn("do-not-store", serialized)
        self.assertNotIn("abc123", serialized)

    def test_closed_audit_log_rejects_append(self):
        closed = SQLiteAuditLog(":memory:")
        closed.close()
        with self.assertRaises(SecurityAuditError):
            closed.append(SecurityAuditEvent("alice", "test", "device", "allowed", "ok", "corr"))


if __name__ == "__main__":
    unittest.main()
