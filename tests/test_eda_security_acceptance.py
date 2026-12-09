import hashlib
import unittest
from datetime import datetime, timezone

from idiot.eda import (
    BackupArtifact,
    HostAuthenticatedRemoteRunnerIdentity,
    MemoryIdempotencyStore,
    RemoteRunnerDeployment,
    RemoteRunnerTrustPolicy,
    ResourceQuota,
    ResourceUsage,
    SecretProviderBoundary,
    SecretReference,
    TelemetryEvent,
    WorkspaceBackupManifest,
    authorize_remote_runner,
    evaluate_resource_quota,
    verify_workspace_backup,
)


NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
NOW_TEXT = "2026-12-09T12:00:00+00:00"
REQUEST_DIGEST = "a" * 64


class FakeSecretProvider:
    def __init__(self):
        self.calls = []

    def get_secret(self, secret_id, version=None):
        self.calls.append((secret_id, version))
        return b"must-not-be-read"


class UEIFSecurityOperationalAcceptanceTests(unittest.TestCase):
    """Cross-milestone regression checks for the Q5 security boundary."""

    def test_local_execution_profile_rejects_path_traversal(self):
        from idiot.eda import LocalExecutable

        with self.assertRaisesRegex(ValueError, "traversal"):
            LocalExecutable("tool", "/opt/eda/../bin/tool")

    def test_remote_runner_is_disabled_until_host_policy_enables_it(self):
        deployment = RemoteRunnerDeployment(
            "production", "https://runner.example.com", ("runner-a",)
        )
        policy = RemoteRunnerTrustPolicy(
            "production-policy",
            "ueif-remote-runner",
            ("https://identity.example.com",),
            (deployment,),
            ("eda.submit",),
        )
        identity = HostAuthenticatedRemoteRunnerIdentity(
            issuer="https://identity.example.com",
            subject="service:eda-runner",
            audience="ueif-remote-runner",
            deployment_id="production",
            runner_id="runner-a",
            scopes=("eda.submit",),
            issued_at="2026-12-09T11:00:00Z",
            expires_at="2026-12-09T13:00:00Z",
        )
        with self.assertRaisesRegex(PermissionError, "disabled"):
            authorize_remote_runner(policy, identity, NOW)

    def test_secret_authorization_denial_precedes_provider_access(self):
        provider = FakeSecretProvider()
        boundary = SecretProviderBoundary(
            {"vault": provider}, lambda reference, purpose: False
        )
        reference = SecretReference("vault", "eda/provider/license", allowed_purposes=("license",))
        with self.assertRaises(PermissionError):
            boundary.resolve(reference, "license")
        self.assertEqual(provider.calls, [])

    def test_quota_excess_is_reported_for_host_enforcement(self):
        quota = ResourceQuota(
            wall_time_seconds=60,
            memory_bytes=1024,
            disk_bytes=2048,
            output_bytes=128,
            concurrency=2,
            cancellation_grace_seconds=5,
        )
        usage = ResourceUsage(
            elapsed_seconds=10,
            memory_bytes=512,
            disk_bytes=512,
            output_bytes=129,
            active_jobs=1,
        )
        decision = evaluate_resource_quota(quota, usage)
        self.assertEqual(decision.exceeded_limits, ("output_bytes",))
        self.assertTrue(decision.terminate_execution)

    def test_telemetry_redacts_secret_material_before_serialization(self):
        event = TelemetryEvent.create(
            "provider.failed",
            NOW_TEXT,
            "error",
            "eda.provider",
            {"password": "do-not-leak", "message": "Bearer abc.def.ghi"},
        )
        serialized = str(event.as_dict())
        self.assertNotIn("do-not-leak", serialized)
        self.assertNotIn("abc.def.ghi", serialized)
        self.assertIn("[REDACTED]", serialized)

    def test_idempotency_reuse_never_authorizes_second_dispatch(self):
        store = MemoryIdempotencyStore()
        first = store.claim("request-key-1", REQUEST_DIGEST, "adapter.test", "job-1", NOW_TEXT)
        second = store.claim("request-key-1", REQUEST_DIGEST, "adapter.test", "job-2", NOW_TEXT)
        self.assertEqual(first.action, "execute")
        self.assertEqual(second.action, "reconcile_existing")
        self.assertEqual(second.record.job_id, "job-1")

    def test_backup_verification_rejects_tampered_bytes(self):
        original = b"verified evidence"
        artifact = BackupArtifact(
            "artifact-1",
            "host-store://workspace/backup/artifact-1",
            "evidence",
            "application/octet-stream",
            hashlib.sha256(original).hexdigest(),
            len(original),
        )
        manifest = WorkspaceBackupManifest(
            "backup-1", "workspace-1", NOW_TEXT, (artifact,)
        )
        report = verify_workspace_backup(manifest, {"artifact-1": b"tampered evidence"})
        self.assertFalse(report.verified)
        self.assertEqual(report.checks[0].status, "digest_mismatch")


if __name__ == "__main__":
    unittest.main()
