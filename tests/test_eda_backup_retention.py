import hashlib
import unittest

from idiot.eda.backup_retention import (
    BackupArtifact, WorkspaceBackupManifest, verify_workspace_backup,
    EvidenceRetentionPolicy, evaluate_evidence_retention,
)


NOW = "2026-12-09T12:00:00+00:00"


def artifact(name, payload, role="workspace"):
    return BackupArtifact(
        name, "object://workspace/" + name, role, "application/octet-stream",
        hashlib.sha256(payload).hexdigest(), len(payload),
    )


def manifest(backup_id, created_at, entries=None, workspace="workspace-a"):
    return WorkspaceBackupManifest(
        backup_id, workspace, created_at,
        tuple(entries or (artifact("workspace-data", b"snapshot"),)),
    )


class WorkspaceBackupVerificationTests(unittest.TestCase):
    def test_manifest_digest_is_deterministic_and_content_bound(self):
        first = manifest("backup-1", NOW)
        same = manifest("backup-1", NOW)
        changed = manifest("backup-1", NOW, (artifact("workspace-data", b"changed"),))
        self.assertEqual(first.digest(), same.digest())
        self.assertNotEqual(first.digest(), changed.digest())

    def test_exact_payload_verifies(self):
        item = artifact("workspace-data", b"snapshot")
        report = verify_workspace_backup(manifest("backup-1", NOW, (item,)), {
            "workspace-data": b"snapshot",
        })
        self.assertTrue(report.verified)
        self.assertEqual(report.verified_count, 1)

    def test_missing_tampered_and_unexpected_payloads_fail_closed(self):
        item = artifact("workspace-data", b"snapshot")
        backup = manifest("backup-1", NOW, (item,))
        missing = verify_workspace_backup(backup, {})
        tampered = verify_workspace_backup(backup, {"workspace-data": b"tampered"})
        extra = verify_workspace_backup(backup, {
            "workspace-data": b"snapshot", "surprise": b"unexpected",
        })
        self.assertFalse(missing.verified)
        self.assertEqual(missing.checks[0].status, "missing")
        self.assertFalse(tampered.verified)
        self.assertEqual(tampered.checks[0].status, "digest_mismatch")
        self.assertFalse(extra.verified)
        self.assertEqual(extra.unexpected_artifact_ids, ("surprise",))

    def test_size_and_digest_are_checked_independently(self):
        item = artifact("workspace-data", b"snapshot")
        backup = manifest("backup-1", NOW, (item,))
        report = verify_workspace_backup(backup, {"workspace-data": b"bad"})
        self.assertEqual(report.checks[0].status, "size_mismatch")
        # Same length but different bytes must fail the digest check.
        report = verify_workspace_backup(backup, {"workspace-data": b"12345678"})
        self.assertEqual(report.checks[0].status, "digest_mismatch")

    def test_non_bytes_are_rejected(self):
        backup = manifest("backup-1", NOW)
        with self.assertRaises(TypeError):
            verify_workspace_backup(backup, {"workspace-data": "not bytes"})

    def test_invalid_manifest_and_duplicate_ids_are_rejected(self):
        item = artifact("same", b"a")
        with self.assertRaises(ValueError):
            WorkspaceBackupManifest("backup-1", "workspace-a", NOW, (item, item))
        with self.assertRaises(ValueError):
            BackupArtifact("bad", "object://bad", "unknown", "application/octet-stream", "a" * 64, 1)


class EvidenceRetentionTests(unittest.TestCase):
    def setUp(self):
        self.policy = EvidenceRetentionPolicy(
            retention_days=30, keep_last_count=1,
            protected_roles=("evidence", "manifest"),
        )

    def test_old_unprotected_backup_becomes_only_eligible_not_deleted(self):
        old = manifest("old", "2026-10-01T00:00:00+00:00")
        latest = manifest("latest", "2026-12-01T00:00:00+00:00")
        decisions = evaluate_evidence_retention((old, latest), self.policy, NOW)
        old_decision = next(x for x in decisions if x.backup_id == "old")
        latest_decision = next(x for x in decisions if x.backup_id == "latest")
        self.assertEqual(old_decision.action, "eligible_for_deletion")
        self.assertEqual(old_decision.reason_code, "retention_period_elapsed")
        self.assertEqual(latest_decision.action, "retain")
        self.assertEqual(latest_decision.reason_code, "keep_last_count")

    def test_evidence_role_is_protected_even_after_retention(self):
        old = manifest("old", "2026-10-01T00:00:00+00:00", (
            artifact("workspace-data", b"data"),
            artifact("evidence-record", b"evidence", "evidence"),
        ))
        newest = manifest("newest", "2026-12-01T00:00:00+00:00")
        decisions = evaluate_evidence_retention((old, newest), self.policy, NOW)
        by_id = {item.artifact_id: item for item in decisions if item.backup_id == "old"}
        self.assertEqual(by_id["workspace-data"].action, "eligible_for_deletion")
        self.assertEqual(by_id["evidence-record"].reason_code, "protected_role")

    def test_legal_hold_overrides_age_and_keep_last(self):
        old = manifest("old", "2026-10-01T00:00:00+00:00")
        newest = manifest("newest", "2026-12-01T00:00:00+00:00")
        decisions = evaluate_evidence_retention(
            (old, newest), self.policy, NOW, legal_hold_backup_ids=("old",),
        )
        held = next(x for x in decisions if x.backup_id == "old")
        self.assertEqual(held.action, "retain")
        self.assertEqual(held.reason_code, "legal_hold")

    def test_latest_count_is_scoped_per_workspace(self):
        a_old = manifest("a-old", "2026-10-01T00:00:00+00:00", workspace="a")
        b_old = manifest("b-old", "2026-10-01T00:00:00+00:00", workspace="b")
        decisions = evaluate_evidence_retention((a_old, b_old), self.policy, NOW)
        self.assertTrue(all(x.action == "retain" for x in decisions))

    def test_future_backups_and_unknown_holds_are_rejected(self):
        future = manifest("future", "2026-12-10T00:00:00+00:00")
        with self.assertRaises(ValueError):
            evaluate_evidence_retention((future,), self.policy, NOW)
        old = manifest("old", "2026-10-01T00:00:00+00:00")
        with self.assertRaises(ValueError):
            evaluate_evidence_retention((old,), self.policy, NOW, ("missing",))

    def test_policy_rejects_invalid_bounds(self):
        with self.assertRaises(ValueError):
            EvidenceRetentionPolicy(retention_days=0)
        with self.assertRaises(ValueError):
            EvidenceRetentionPolicy(retention_days=30, keep_last_count=0)


if __name__ == "__main__":
    unittest.main()
