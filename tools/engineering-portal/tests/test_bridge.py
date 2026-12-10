import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

BRIDGE_FILE = Path(__file__).resolve().parents[1] / "bridge.py"
SPEC = importlib.util.spec_from_file_location("engineering_portal_bridge", BRIDGE_FILE)
bridge = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bridge)


def event(number, **extra):
    value = {
        "event_id": "event-{:08d}".format(number),
        "workstream_id": "device-engineering",
        "worker": "test worker",
        "event_type": "progress",
        "task": "Deterministic test event {}".format(number),
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    value.update(extra)
    return value


class EventTests(unittest.TestCase):
    def test_valid_event_and_allowlist(self):
        parsed = bridge.normalize_event(event(1, branch="codex/device-engineering", changed_files=["src/a.py"]))
        self.assertEqual(parsed["workstream_id"], "device-engineering")
        with self.assertRaises(bridge.ValidationError):
            bridge.normalize_event(dict(event(2), source="private source"))

    def test_reject_unknown_stream_secret_and_absolute_path(self):
        with self.assertRaises(bridge.ValidationError):
            bridge.normalize_event(event(3, workstream_id="arbitrary"))
        with self.assertRaises(bridge.ValidationError):
            bridge.normalize_event(event(4, task="token=abcdefghijk"))
        with self.assertRaises(bridge.ValidationError):
            bridge.normalize_event(event(41, task="ghp_" + "a" * 32))
        with self.assertRaises(bridge.ValidationError):
            bridge.normalize_event(event(5, changed_files=["C:\\private\\file.py"]))

    def test_state_transition_deduplication_and_out_of_order(self):
        snap = bridge.empty_snapshot()
        started = event(6, event_type="task_started")
        snap, accepted = bridge.apply_event(snap, started)
        self.assertTrue(accepted)
        self.assertEqual(snap["workstreams"][1]["status"], "running")
        duplicate, accepted = bridge.apply_event(snap, started)
        self.assertFalse(accepted)
        self.assertEqual(len(duplicate["events"]), 1)
        older = event(7, task="Old update", timestamp=(datetime.now(timezone.utc)-timedelta(minutes=3)).isoformat())
        later, _accepted = bridge.apply_event(snap, older)
        self.assertEqual(later["workstreams"][1]["task"], started["task"])

    def test_stale_transition(self):
        snap, _ = bridge.apply_event(bridge.empty_snapshot(), event(8, event_type="task_started", timestamp="2026-12-01T10:00:00Z"))
        stale, changed = bridge.mark_stale(snap, now=datetime(2026, 12, 1, 10, 3, tzinfo=timezone.utc), stale_after_seconds=120)
        self.assertEqual(changed, ("device-engineering",))
        self.assertEqual(stale["workstreams"][1]["status"], "stale")

    def test_stale_workstream_recovers_on_heartbeat_and_ignores_older_heartbeat(self):
        started, _ = bridge.apply_event(
            bridge.empty_snapshot(),
            event(80, event_type="task_started", timestamp="2026-12-01T10:00:00Z"),
        )
        stale, changed = bridge.mark_stale(
            started,
            now=datetime(2026, 12, 1, 10, 3, tzinfo=timezone.utc),
            stale_after_seconds=120,
        )
        self.assertEqual(changed, ("device-engineering",))
        recovered, accepted = bridge.apply_event(
            stale,
            event(81, event_type="heartbeat", task="Recovered session", timestamp="2026-12-01T10:03:02Z"),
        )
        self.assertTrue(accepted)
        stream = recovered["workstreams"][1]
        self.assertEqual(stream["status"], "running")
        self.assertEqual(stream["heartbeat_at"], "2026-12-01T10:03:02Z")
        self.assertEqual(stream["updated_at"], "2026-12-01T10:03:02Z")

        out_of_order, accepted = bridge.apply_event(
            recovered,
            event(82, event_type="heartbeat", task="Older heartbeat", timestamp="2026-12-01T10:03:01Z"),
        )
        self.assertTrue(accepted)
        stream = out_of_order["workstreams"][1]
        self.assertEqual(stream["status"], "running")
        self.assertEqual(stream["heartbeat_at"], "2026-12-01T10:03:02Z")
        self.assertEqual(stream["task"], "Recovered session")
        self.assertEqual(out_of_order["updated_at"], "2026-12-01T10:03:02Z")

    def test_atomic_write_failure_preserves_previous(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "snapshot.json"
            path.write_text('{"old":true}', encoding="utf-8")
            with patch.object(bridge.os, "replace", side_effect=OSError("fixture failure")):
                with self.assertRaises(OSError):
                    bridge._atomic_json(path, {"new": True})
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"old": True})


class StoreAndApiTests(unittest.TestCase):
    def test_concurrent_events_are_not_lost(self):
        with tempfile.TemporaryDirectory() as directory:
            store = bridge.SnapshotStore(directory, publisher=None)
            self.assertEqual(store.get()["remote_sync"]["status"], "offline")
            with ThreadPoolExecutor(max_workers=12) as pool:
                results = list(pool.map(store.record, [event(i+100) for i in range(80)]))
            self.assertTrue(all(accepted for _snapshot, accepted in results))
            self.assertEqual(len(store.get()["events"]), 80)

    def test_http_ingestion_and_body_limit(self):
        with tempfile.TemporaryDirectory() as directory:
            store = bridge.SnapshotStore(directory, publisher=None)
            portal_dir = BRIDGE_FILE.parents[2] / "site" / "engineering-portal"
            server = bridge.PortalServer(("127.0.0.1", 0), bridge.make_handler(), store, portal_dir)
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            base = "http://127.0.0.1:{}".format(server.server_port)
            try:
                request = Request(base+"/api/events", data=json.dumps(event(300)).encode(), headers={"Content-Type":"application/json"}, method="POST")
                with urlopen(request) as response:
                    self.assertEqual(response.status, 202)
                cross_origin = Request(base+"/api/events", data=json.dumps(event(301)).encode(), headers={"Content-Type":"application/json", "Origin":"https://evil.example"}, method="POST")
                with self.assertRaises(HTTPError) as caught:
                    urlopen(cross_origin)
                self.assertEqual(caught.exception.code, 403)
                oversized = Request(base+"/api/events", data=b"x"*(bridge.MAX_BODY_BYTES+1), headers={"Content-Type":"application/json"}, method="POST")
                with self.assertRaises(HTTPError) as caught:
                    urlopen(oversized)
                self.assertEqual(caught.exception.code, 413)
                with urlopen(base+"/api/status") as response:
                    self.assertEqual(len(json.loads(response.read())["events"]), 1)
                with urlopen(base+"/") as response:
                    self.assertIn(b"Engineering Portal", response.read())
            finally:
                server.shutdown()
                server.server_close()
                thread.join(timeout=2)


class GitSyncTests(unittest.TestCase):
    def git(self, cwd, *args, input_text=None):
        return subprocess.check_output(["git", "-C", str(cwd)] + list(args), input=input_text, stderr=subprocess.STDOUT).decode().strip()

    def test_publisher_updates_only_status_branch_path(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); bare=root/"remote.git"; repo=root/"repo"; bare.mkdir()
            subprocess.check_call(["git","init","--bare",str(bare)], stdout=subprocess.DEVNULL)
            subprocess.check_call(["git","clone",str(bare),str(repo)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.git(repo,"config","user.name","Portal test")
            self.git(repo,"config","user.email","portal-test@example.invalid")
            (repo/"status").mkdir(); (repo/"status"/"engineering-status.json").write_text(json.dumps(bridge.empty_snapshot()),encoding="utf-8")
            (repo/"README.fixture").write_text("preserve",encoding="utf-8")
            self.git(repo,"add","status/engineering-status.json","README.fixture")
            self.git(repo,"commit","-m","fixture baseline")
            self.git(repo,"branch","-M","codex-status")
            self.git(repo,"push","-u","origin","codex-status")
            publisher=bridge.GitPublisher(repo,root/"publish.lock")
            snapshot, commit=publisher.publish(bridge.apply_event(bridge.empty_snapshot(),event(400))[0])
            self.assertEqual(snapshot["events"][0]["event_id"],"event-00000400")
            self.assertEqual(self.git(repo,"show",commit+":README.fixture"),"preserve")
            remote_commit=subprocess.check_output(["git","--git-dir",str(bare),"rev-parse","refs/heads/codex-status"]).decode().strip()
            self.assertEqual(remote_commit,commit)
            changed=self.git(repo,"diff-tree","--no-commit-id","--name-only","-r",commit)
            self.assertEqual(changed,"status/engineering-status.json")
            remote_status=subprocess.check_output(["git","--git-dir",str(bare),"show","refs/heads/codex-status:status/engineering-status.json"]).decode()
            self.assertEqual(json.loads(remote_status)["events"][0]["event_id"],"event-00000400")
            store=bridge.SnapshotStore(root/"state",publisher)
            with ThreadPoolExecutor(max_workers=6) as pool:
                list(pool.map(store.record,[event(401+i) for i in range(12)]))
            _head, final_snapshot=publisher.fetch()
            published_ids={item["event_id"] for item in final_snapshot["events"]}
            self.assertTrue({"event-{:08d}".format(i) for i in range(400,413)}.issubset(published_ids))

    def test_authentication_failure_keeps_local_event_and_reports_offline(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory); bare=root/"remote.git"; repo=root/"repo"; bare.mkdir()
            subprocess.check_call(["git","init","--bare",str(bare)], stdout=subprocess.DEVNULL)
            subprocess.check_call(["git","clone",str(bare),str(repo)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            self.git(repo,"config","user.name","Portal test")
            self.git(repo,"config","user.email","portal-test@example.invalid")
            (repo/"status").mkdir(); (repo/"status"/"engineering-status.json").write_text(json.dumps(bridge.empty_snapshot()),encoding="utf-8")
            self.git(repo,"add","status/engineering-status.json")
            self.git(repo,"commit","-m","fixture baseline")
            self.git(repo,"branch","-M","codex-status")
            self.git(repo,"push","-u","origin","codex-status")
            publisher=bridge.GitPublisher(repo,root/"publish.lock")
            real_run=bridge.subprocess.run

            def reject_authenticated_push(command, **kwargs):
                if "push" in command:
                    return subprocess.CompletedProcess(command, 128, b"", b"fatal: Authentication failed")
                return real_run(command, **kwargs)

            store=bridge.SnapshotStore(root/"state",publisher)
            with patch.object(bridge.subprocess, "run", side_effect=reject_authenticated_push):
                snapshot, accepted=store.record(event(900))
            self.assertTrue(accepted)
            self.assertEqual(snapshot["remote_sync"]["status"],"offline")
            self.assertEqual([item["event_id"] for item in snapshot["events"]],["event-00000900"])
            saved=json.loads((root/"state"/"engineering-status.local.json").read_text(encoding="utf-8"))
            self.assertEqual(saved["events"][0]["event_id"],"event-00000900")
            self.assertEqual(self.git(repo,"rev-parse","refs/remotes/origin/codex-status"),self.git(repo,"rev-parse","HEAD"))


if __name__ == "__main__":
    unittest.main()
