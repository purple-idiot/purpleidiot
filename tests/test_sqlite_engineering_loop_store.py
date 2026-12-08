import hashlib
import sqlite3
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path

from idiot.ai.engineering_loop import (
    EngineeringAssessment, EngineeringLoopRun, EngineeringLoopStep,
    EngineeringLoopPolicy,
)
from idiot.ai.sqlite_engineering_loop_store import SQLiteEngineeringLoopStore
from idiot.eda import ArtifactRef, DesignRef, EDARequest


def make_run(run_id="run-1"):
    request = EDARequest(
        "request-1", "project-1",
        DesignRef("tacto.electronics", "design-1", "rev-1", "a" * 64),
        "drc",
        (ArtifactRef(
            "input-1", "input", "application/json", "workspace://input",
            "b" * 64, 10,
        ),),
        {"strict": True},
    )
    step = EngineeringLoopStep(
        1, run_id + "-i1", "adapter.test", request, request.digest(),
        action_policy_digest="e" * 64,
    )
    return EngineeringLoopRun(
        run_id, "project-1", "tacto.electronics",
        EngineeringLoopPolicy().digest(), "pending_approval",
        "2026-12-08T10:00:00+00:00", "2026-12-08T10:00:00+00:00",
        (step,),
    )


class SQLiteEngineeringLoopStoreTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database = Path(self.temporary_directory.name) / "engineering-loops.sqlite3"
        self.store = SQLiteEngineeringLoopStore(self.database, owner_id="workspace-a")

    def tearDown(self):
        self.store.close()
        self.temporary_directory.cleanup()

    def test_create_update_and_restart_preserve_typed_run_and_full_request(self):
        run = make_run()
        self.store.create(run)
        loaded = self.store.get("run-1")
        self.assertEqual(loaded, run)
        self.assertEqual(loaded.current_step.request.options, {"strict": True})
        self.assertEqual(loaded.current_step.request.input_artifacts[0].sha256, "b" * 64)

        approved_step = replace(run.current_step, state="approved", approved_by="reviewer")
        approved = replace(
            run, state="approved", updated_at="2026-12-08T10:00:01+00:00",
            steps=(approved_step,),
        )
        self.store.update(approved)
        self.assertEqual(self.store.get("run-1"), approved)
        self.assertEqual([event["sequence"] for event in self.store.events("run-1")], [1, 2])

        self.store.close()
        self.store = SQLiteEngineeringLoopStore(self.database, owner_id="workspace-a")
        restarted = self.store.get("run-1")
        self.assertEqual(restarted, approved)
        self.assertEqual(restarted.current_step.approved_by, "reviewer")

    def test_owner_scope_isolation_and_project_listing(self):
        self.store.create(make_run())
        other = SQLiteEngineeringLoopStore(self.database, owner_id="workspace-b")
        try:
            with self.assertRaises(KeyError):
                other.get("run-1")
            other.create(make_run())
            self.assertEqual(len(other.list(project_id="project-1")), 1)
            self.assertEqual(len(self.store.list(project_id="project-1")), 1)
        finally:
            other.close()

    def test_run_id_is_unique_within_owner_scope(self):
        self.store.create(make_run())
        with self.assertRaisesRegex(ValueError, "already stored"):
            self.store.create(make_run())

    def test_iteration_request_identity_cannot_be_rewritten(self):
        run = make_run()
        self.store.create(run)
        changed_request = EDARequest(
            "request-1", "project-1",
            DesignRef("tacto.electronics", "design-1", "rev-1", "a" * 64),
            "export", run.current_step.request.input_artifacts,
            {"strict": True},
        )
        changed_step = replace(
            run.current_step, request=changed_request,
            request_digest=changed_request.digest(),
        )
        changed = replace(
            run, updated_at="2026-12-08T10:00:01+00:00",
            steps=(changed_step,),
        )
        with self.assertRaisesRegex(ValueError, "immutable"):
            self.store.update(changed)
        self.assertEqual(self.store.get("run-1"), run)

    def test_assessment_and_result_lineage_survive_restart(self):
        run = make_run()
        self.store.create(run)

        approved_step = replace(
            run.current_step, state="approved", approved_by="reviewer",
        )
        approved = replace(
            run, state="approved", updated_at="2026-12-08T10:00:01+00:00",
            steps=(approved_step,),
        )
        self.store.update(approved)

        submitted_step = replace(
            approved.current_step, state="submitted", job_id="job-1",
        )
        submitted = replace(
            approved, state="running", updated_at="2026-12-08T10:00:02+00:00",
            steps=(submitted_step,),
        )
        self.store.update(submitted)

        awaiting_step = replace(submitted.current_step, state="awaiting_assessment")
        awaiting = replace(
            submitted, state="awaiting_assessment",
            updated_at="2026-12-08T10:00:03+00:00",
            steps=(awaiting_step,),
        )
        self.store.update(awaiting)

        assessment = EngineeringAssessment(
            "assessment-1", run.current_step.request_digest, "d" * 64,
            "pass", "Configured checks passed.",
        )
        assessed_step = replace(
            awaiting.current_step, state="assessed", result_digest="d" * 64,
            assessment_digest=assessment.digest(), assessment_outcome="pass",
            assessment=assessment,
        )
        completed = replace(
            awaiting, state="completed", updated_at="2026-12-08T10:00:04+00:00",
            steps=(assessed_step,),
        )
        self.store.update(completed)
        self.store.close()
        self.store = SQLiteEngineeringLoopStore(self.database, owner_id="workspace-a")
        restored = self.store.get("run-1")
        self.assertEqual(restored.current_step.assessment, assessment)
        self.assertEqual(restored.current_step.result_digest, "d" * 64)
        self.assertEqual(restored.current_step.assessment_digest, assessment.digest())

    def test_approval_actor_cannot_be_rewritten(self):
        run = make_run()
        self.store.create(run)
        approved = replace(
            run, state="approved", updated_at="2026-12-08T10:00:01+00:00",
            steps=(replace(run.current_step, state="approved", approved_by="reviewer"),),
        )
        self.store.update(approved)
        altered = replace(
            approved, updated_at="2026-12-08T10:00:02+00:00",
            steps=(replace(approved.current_step, approved_by="attacker"),),
        )
        with self.assertRaisesRegex(ValueError, "approval identity"):
            self.store.update(altered)

    def test_audit_events_are_append_only(self):
        self.store.create(make_run())
        with self.assertRaises(sqlite3.IntegrityError):
            self.store._connection.execute("""
                UPDATE engineering_loop_events SET event_type='tampered'
                WHERE owner_id='workspace-a' AND run_id='run-1' AND sequence=1
            """)
        with self.assertRaises(sqlite3.IntegrityError):
            self.store._connection.execute("""
                DELETE FROM engineering_loop_events
                WHERE owner_id='workspace-a' AND run_id='run-1' AND sequence=1
            """)
        self.assertEqual(len(self.store.events("run-1")), 1)

    def test_corrupt_snapshot_is_detected(self):
        self.store.create(make_run())
        self.store._connection.execute("""
            UPDATE engineering_loop_runs SET run_json='{}'
            WHERE owner_id='workspace-a' AND run_id='run-1'
        """)
        with self.assertRaisesRegex(ValueError, "integrity verification"):
            self.store.get("run-1")

    def test_unknown_run_and_invalid_limit_are_rejected(self):
        with self.assertRaises(KeyError):
            self.store.get("missing")
        with self.assertRaises(ValueError):
            self.store.list(limit=0)


if __name__ == "__main__":
    unittest.main()
