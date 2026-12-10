#!/usr/bin/env python3
"""Loopback-only Quenting status monitor and GitHub codex-status publisher."""
import argparse
from contextlib import contextmanager
from copy import deepcopy
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import uuid

REPOSITORY = "purple-idiot/purpleidiot"
STATUS_BRANCH = "codex-status"
STATUS_PATH = "status/engineering-status.json"
STATUSES = {"queued", "running", "blocked", "review", "completed", "failed", "stale", "unknown"}
TEST_STATUSES = {"unknown", "running", "passed", "failed", "skipped"}
WORKSTREAMS = (
    "architecture-readiness", "device-engineering", "physical-cad",
    "simulation-engineering", "technology-verification",
    "manufacturing-export", "independent-acceptance",
)
EVENT_TYPES = {
    "task_started", "progress", "blocked", "resumed", "heartbeat",
    "test_started", "test_passed", "test_failed", "task_completed",
    "commit_created", "push_completed", "pr_opened",
    "review_requested", "review_completed", "decision_recorded",
}
MAX_BODY_BYTES = 16 * 1024
MAX_EVENTS = 500
MAX_DECISIONS = 200
SECRET_PATTERN = re.compile(
    r"(?i)(bearer\s+[a-z0-9._-]{8,}|"
    r"(?:api[_-]?key|token|password|secret)\s*[:=]\s*\S+|"
    r"\b(?:gh[pousr]_[a-z0-9]{20,}|github_pat_[a-z0-9_]{20,}|"
    r"sk-[a-z0-9_-]{20,}|akia[0-9a-z]{16})|"
    r"eyj[a-z0-9_-]{10,}\.[a-z0-9_-]{10,}\.[a-z0-9_-]{10,}|"
    r"-----begin (?:rsa |openssh |ec )?private key-----)"
)
ABSOLUTE_PATH_PATTERN = re.compile(r"(?i)(?:\b[a-z]:[\\/]|\\\\[^\\]+\\[^\\]+|(?:^|\s)/\S+)")
BRANCH_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,199}$")
COMMIT_PATTERN = re.compile(r"^(?:[0-9a-fA-F]{7,40})?$")
PR_PATTERN = re.compile(r"^https://github\.com/purple-idiot/purpleidiot/pull/[1-9][0-9]*$")


class ValidationError(ValueError):
    pass


class SyncError(RuntimeError):
    pass


def utc_now():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _parse_timestamp(value, label="timestamp"):
    if not isinstance(value, str) or len(value) > 40:
        raise ValidationError("{} must be an ISO-8601 timestamp".format(label))
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValidationError("{} must be an ISO-8601 timestamp".format(label)) from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValidationError("{} must include a timezone".format(label))
    return parsed.astimezone(timezone.utc)


def _clean_text(value, label, limit):
    if not isinstance(value, str):
        raise ValidationError("{} must be a string".format(label))
    value = value.strip()
    if not value or len(value) > limit or any(ord(char) < 32 and char != "\t" for char in value):
        raise ValidationError("{} is empty, too long, or contains control characters".format(label))
    if SECRET_PATTERN.search(value) or ABSOLUTE_PATH_PATTERN.search(value):
        raise ValidationError("{} must not contain secrets or absolute paths".format(label))
    return value


def _safe_relative_path(value):
    if not isinstance(value, str) or len(value) > 240:
        raise ValidationError("changed file paths must be short relative paths")
    path = value.replace("\\", "/")
    if path.startswith("/") or re.match(r"^[A-Za-z]:", path) or any(
        part in ("", ".", "..") for part in path.split("/")
    ):
        raise ValidationError("changed file paths must be repository-relative")
    return path


def normalize_event(payload, *, received_at=None):
    if not isinstance(payload, dict):
        raise ValidationError("event body must be a JSON object")
    allowed = {
        "event_id", "workstream_id", "worker", "event_type", "task",
        "timestamp", "status", "branch", "worktree_label", "commit_sha",
        "test_status", "test_command", "blockers", "changed_files",
        "pull_request_url", "decision",
    }
    required = {"event_id", "workstream_id", "worker", "event_type", "task", "timestamp"}
    if set(payload) - allowed or not required.issubset(payload):
        raise ValidationError("event fields do not match the allow-listed contract")
    if payload["workstream_id"] not in WORKSTREAMS:
        raise ValidationError("unknown workstream_id")
    event_type = payload["event_type"]
    if event_type not in EVENT_TYPES:
        raise ValidationError("unsupported event_type")
    event_id = payload["event_id"]
    if not isinstance(event_id, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{8,80}", event_id):
        raise ValidationError("event_id must be a stable identifier")
    timestamp = _parse_timestamp(payload["timestamp"])
    if received_at is not None and timestamp > _parse_timestamp(received_at) + timedelta(minutes=5):
        raise ValidationError("timestamp is too far in the future")
    event = {
        "event_id": event_id,
        "workstream_id": payload["workstream_id"],
        "worker": _clean_text(payload["worker"], "worker", 100),
        "event_type": event_type,
        "task": _clean_text(payload["task"], "task", 300),
        "timestamp": timestamp.isoformat().replace("+00:00", "Z"),
    }
    if "status" in payload:
        if payload["status"] not in STATUSES:
            raise ValidationError("invalid status")
        event["status"] = payload["status"]
    if payload.get("branch") is not None:
        branch = _clean_text(payload["branch"], "branch", 200)
        if not BRANCH_PATTERN.fullmatch(branch) or ".." in branch.split("/"):
            raise ValidationError("invalid branch name")
        event["branch"] = branch
    if payload.get("worktree_label") is not None:
        event["worktree_label"] = _clean_text(payload["worktree_label"], "worktree_label", 100)
    if payload.get("commit_sha") is not None:
        sha = payload["commit_sha"]
        if not isinstance(sha, str) or not COMMIT_PATTERN.fullmatch(sha):
            raise ValidationError("commit_sha must be a hexadecimal Git object ID")
        event["commit_sha"] = sha.lower()
    if "test_status" in payload:
        if payload["test_status"] not in TEST_STATUSES:
            raise ValidationError("invalid test_status")
        event["test_status"] = payload["test_status"]
    if payload.get("test_command") is not None:
        event["test_command"] = _clean_text(payload["test_command"], "test_command", 160)
    if "blockers" in payload:
        blockers = payload["blockers"]
        if not isinstance(blockers, list) or len(blockers) > 8:
            raise ValidationError("blockers must be an array with at most eight entries")
        event["blockers"] = [_clean_text(item, "blocker", 300) for item in blockers]
    if "changed_files" in payload:
        files = payload["changed_files"]
        if not isinstance(files, list) or len(files) > 32:
            raise ValidationError("changed_files must be an array with at most 32 entries")
        event["changed_files"] = [_safe_relative_path(item) for item in files]
    if "pull_request_url" in payload:
        if not isinstance(payload["pull_request_url"], str) or not PR_PATTERN.fullmatch(payload["pull_request_url"]):
            raise ValidationError("pull_request_url must point to a pull request in this repository")
        event["pull_request_url"] = payload["pull_request_url"]
    if event_type == "decision_recorded":
        decision = payload.get("decision")
        if not isinstance(decision, dict) or set(decision) != {"actor", "summary"}:
            raise ValidationError("decision_recorded requires actor and summary")
        event["decision"] = {
            "actor": _clean_text(decision["actor"], "decision actor", 100),
            "summary": _clean_text(decision["summary"], "decision summary", 500),
        }
    return event


def empty_snapshot():
    return {
        "schema_version": 1,
        "repository": REPOSITORY,
        "updated_at": None,
        "remote_sync": {
            "status": "not_started",
            "last_success_at": None,
            "message": "Waiting for local Codex publisher setup.",
        },
        "workstreams": [{
            "id": workstream_id,
            "status": "unknown",
            "worker": None,
            "task": None,
            "branch": None,
            "worktree": None,
            "heartbeat_at": None,
            "updated_at": None,
            "latest_commit": None,
            "test_status": "unknown",
            "test_command": None,
            "blockers": [],
            "changed_files": [],
            "pull_request_url": None,
        } for workstream_id in WORKSTREAMS],
        "events": [],
        "decisions": [],
    }


def validate_snapshot(snapshot):
    if not isinstance(snapshot, dict) or snapshot.get("schema_version") != 1 or snapshot.get("repository") != REPOSITORY:
        raise ValidationError("unsupported engineering status snapshot")
    workstreams = snapshot.get("workstreams")
    if not isinstance(workstreams, list) or [
        item.get("id") for item in workstreams if isinstance(item, dict)
    ] != list(WORKSTREAMS):
        raise ValidationError("snapshot workstreams do not match the fixed registry")
    if not isinstance(snapshot.get("events"), list) or len(snapshot["events"]) > MAX_EVENTS:
        raise ValidationError("snapshot event history is invalid")
    if not isinstance(snapshot.get("decisions"), list) or len(snapshot["decisions"]) > MAX_DECISIONS:
        raise ValidationError("snapshot decisions are invalid")
    if not isinstance(snapshot.get("remote_sync"), dict):
        raise ValidationError("snapshot remote_sync is invalid")
    return snapshot


def _event_status(event, current):
    if event["event_type"] == "heartbeat":
        return "running"
    if event.get("status"):
        return event["status"]
    mapping = {
        "task_started": "running", "resumed": "running", "blocked": "blocked",
        "task_completed": "completed", "commit_created": "review",
        "push_completed": "review", "pr_opened": "review",
        "review_requested": "review", "review_completed": "review",
    }
    return mapping.get(event["event_type"], current)


def apply_event(snapshot, event):
    validate_snapshot(snapshot)
    event = normalize_event(event)
    result = deepcopy(snapshot)
    if any(item.get("event_id") == event["event_id"] for item in result["events"]):
        return result, False
    stream = next(item for item in result["workstreams"] if item["id"] == event["workstream_id"])
    incoming_time = _parse_timestamp(event["timestamp"])
    prior_updated = _parse_timestamp(stream["updated_at"]) if stream.get("updated_at") else None
    result["events"].append({
        "event_id": event["event_id"],
        "workstream_id": event["workstream_id"],
        "worker": event["worker"],
        "event_type": event["event_type"],
        "summary": event["task"],
        "timestamp": event["timestamp"],
        "branch": event.get("branch"),
        "commit_sha": event.get("commit_sha"),
        "test_status": event.get("test_status"),
        "test_command": event.get("test_command"),
        "blockers": event.get("blockers", []),
        "changed_files": event.get("changed_files", []),
        "pull_request_url": event.get("pull_request_url"),
    })
    result["events"] = result["events"][-MAX_EVENTS:]
    if event["event_type"] == "decision_recorded":
        result["decisions"].append({
            "actor": event["decision"]["actor"],
            "summary": event["decision"]["summary"],
            "timestamp": event["timestamp"],
            "workstream_id": event["workstream_id"],
        })
        result["decisions"] = result["decisions"][-MAX_DECISIONS:]
    if prior_updated is None or incoming_time >= prior_updated:
        stream.update({
            "status": _event_status(event, stream.get("status", "unknown")),
            "worker": event["worker"],
            "task": event["task"],
            "updated_at": event["timestamp"],
        })
        if event["event_type"] in {
            "task_started", "resumed", "progress", "heartbeat", "test_started",
            "test_passed", "test_failed",
        }:
            stream["heartbeat_at"] = event["timestamp"]
        for source, target in (
            ("branch", "branch"), ("worktree_label", "worktree"),
            ("commit_sha", "latest_commit"), ("test_status", "test_status"),
            ("test_command", "test_command"), ("blockers", "blockers"),
            ("changed_files", "changed_files"), ("pull_request_url", "pull_request_url"),
        ):
            if source in event:
                stream[target] = event[source]
        if event["event_type"] == "blocked" and not event.get("blockers"):
            stream["blockers"] = [event["task"]]
        if event["event_type"] == "resumed":
            stream["blockers"] = []
    snapshot_updated = _parse_timestamp(result["updated_at"]) if result.get("updated_at") else None
    if snapshot_updated is None or incoming_time >= snapshot_updated:
        result["updated_at"] = event["timestamp"]
    return result, True


def mark_stale(snapshot, *, now=None, stale_after_seconds=120):
    now = now or datetime.now(timezone.utc)
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("now must be timezone-aware")
    result = deepcopy(snapshot)
    changed = []
    for stream in result["workstreams"]:
        if stream["status"] != "running":
            continue
        heartbeat = stream.get("heartbeat_at") or stream.get("updated_at")
        age = stale_after_seconds + 1 if heartbeat is None else (
            now - _parse_timestamp(heartbeat)
        ).total_seconds()
        if age > stale_after_seconds:
            stream["status"] = "stale"
            stream["updated_at"] = now.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
            result["events"].append({
                "event_id": "evt-" + uuid.uuid4().hex,
                "workstream_id": stream["id"],
                "worker": stream.get("worker") or "unknown",
                "event_type": "stale",
                "summary": "Heartbeat expired; status marked stale.",
                "timestamp": stream["updated_at"],
                "branch": stream.get("branch"),
                "commit_sha": stream.get("latest_commit"),
                "test_status": stream.get("test_status", "unknown"),
                "test_command": stream.get("test_command"),
                "blockers": stream.get("blockers", []),
                "changed_files": stream.get("changed_files", []),
                "pull_request_url": stream.get("pull_request_url"),
            })
            changed.append(stream["id"])
    if changed:
        result["events"] = result["events"][-MAX_EVENTS:]
        result["updated_at"] = now.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    return result, tuple(changed)


def _atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
    fd, temp_path = tempfile.mkstemp(prefix=path.name + ".", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, str(path))
    except Exception:
        try:
            os.unlink(temp_path)
        except OSError:
            pass
        raise


@contextmanager
def _cross_process_lock(path):
    lock_path = Path(path)
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    handle = open(lock_path, "a+b")
    try:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            if not handle.read(1):
                handle.seek(0)
                handle.write(b"0")
                handle.flush()
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
        yield
    finally:
        if os.name == "nt":
            import msvcrt
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        handle.close()


class GitPublisher:
    """CAS-style publisher; events cannot choose the remote, branch, or file."""
    def __init__(self, repository_root, lock_path, *, retries=3):
        self.repository_root = Path(repository_root).resolve()
        self.lock_path = Path(lock_path)
        self.retries = retries
        root = self._git("rev-parse", "--show-toplevel").decode().strip()
        if Path(root).resolve() != self.repository_root:
            raise ValueError("--repo must be the Git worktree root")

    def _git(self, *args, input_bytes=None, env=None):
        command = ["git", "-C", str(self.repository_root)] + list(args)
        result = subprocess.run(
            command, input=input_bytes, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            check=False, env=env, timeout=45,
        )
        if result.returncode:
            raise SyncError("Git status sync failed.")
        return result.stdout.strip()

    def fetch(self):
        self._git(
            "fetch", "--no-tags", "origin",
            "refs/heads/{}".format(STATUS_BRANCH) +
            ":refs/remotes/origin/{}".format(STATUS_BRANCH),
        )
        commit = self._git("rev-parse", "refs/remotes/origin/{}".format(STATUS_BRANCH)).decode()
        raw = self._git("show", "{}:{}".format(commit, STATUS_PATH))
        return commit, validate_snapshot(json.loads(raw.decode("utf-8")))

    def _commit_snapshot(self, parent, snapshot):
        encoded = (json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        blob = self._git("hash-object", "-w", "--stdin", input_bytes=encoded).decode()
        with tempfile.TemporaryDirectory(prefix="engineering-portal-index-") as directory:
            env = os.environ.copy()
            env["GIT_INDEX_FILE"] = str(Path(directory) / "index")
            self._git("read-tree", parent, env=env)
            self._git("update-index", "--add", "--cacheinfo", "100644", blob, STATUS_PATH, env=env)
            tree = self._git("write-tree", env=env).decode()
        env = os.environ.copy()
        env.update({
            "GIT_AUTHOR_NAME": "Quenting Engineering Portal",
            "GIT_AUTHOR_EMAIL": "engineering-portal@users.noreply.github.com",
            "GIT_COMMITTER_NAME": "Quenting Engineering Portal",
            "GIT_COMMITTER_EMAIL": "engineering-portal@users.noreply.github.com",
        })
        return self._git(
            "commit-tree", tree, "-p", parent,
            "-m", "Engineering portal status update", env=env,
        ).decode()

    def publish(self, snapshot):
        with _cross_process_lock(self.lock_path):
            for _attempt in range(self.retries):
                parent, remote = self.fetch()
                candidate = merge_snapshots(remote, snapshot)
                candidate["remote_sync"] = {
                    "status": "online",
                    "last_success_at": utc_now(),
                    "message": "Snapshot published to codex-status.",
                }
                candidate["updated_at"] = candidate.get("updated_at") or utc_now()
                commit = self._commit_snapshot(parent, candidate)
                try:
                    self._git("push", "origin", "{}:refs/heads/{}".format(commit, STATUS_BRANCH))
                    return candidate, commit
                except SyncError:
                    continue
        raise SyncError("GitHub status branch changed during publication; local telemetry is retained.")


def merge_snapshots(remote, local):
    validate_snapshot(remote)
    validate_snapshot(local)
    result = deepcopy(remote)
    remote_streams = {item["id"]: item for item in remote["workstreams"]}
    local_streams = {item["id"]: item for item in local["workstreams"]}
    result["workstreams"] = []
    for workstream_id in WORKSTREAMS:
        r, l = remote_streams[workstream_id], local_streams[workstream_id]
        r_time = _parse_timestamp(r["updated_at"]) if r.get("updated_at") else None
        l_time = _parse_timestamp(l["updated_at"]) if l.get("updated_at") else None
        result["workstreams"].append(
            deepcopy(l if l_time and (not r_time or l_time > r_time) else r)
        )
    events = {}
    for event in remote["events"] + local["events"]:
        event_id = event.get("event_id")
        if isinstance(event_id, str):
            events[event_id] = deepcopy(event)
    result["events"] = sorted(
        events.values(), key=lambda item: item.get("timestamp") or ""
    )[-MAX_EVENTS:]
    decisions = {}
    for item in remote["decisions"] + local["decisions"]:
        key = (item.get("timestamp"), item.get("actor"), item.get("summary"), item.get("workstream_id"))
        decisions[key] = deepcopy(item)
    result["decisions"] = sorted(
        decisions.values(), key=lambda item: item.get("timestamp") or ""
    )[-MAX_DECISIONS:]
    timestamps = [
        item.get("updated_at") for item in result["workstreams"] if item.get("updated_at")
    ]
    result["updated_at"] = max(timestamps) if timestamps else remote.get("updated_at")
    result["remote_sync"] = deepcopy(local.get("remote_sync") or remote.get("remote_sync"))
    return result


class SnapshotStore:
    def __init__(self, state_dir, publisher=None, *, stale_after_seconds=120):
        self.state_dir = Path(state_dir)
        self.state_path = self.state_dir / "engineering-status.local.json"
        self.lock_path = self.state_dir / "publisher.lock"
        self.publisher = publisher
        self.stale_after_seconds = stale_after_seconds
        self.lock = threading.RLock()
        self.state_dir.mkdir(parents=True, exist_ok=True)
        if self.state_path.exists():
            self.snapshot = validate_snapshot(json.loads(self.state_path.read_text(encoding="utf-8")))
        else:
            self.snapshot = self._initial_snapshot()
            _atomic_json(self.state_path, self.snapshot)

    def _initial_snapshot(self):
        if self.publisher is None:
            snapshot = empty_snapshot()
            snapshot["remote_sync"] = {
                "status": "offline",
                "last_success_at": None,
                "message": "Local telemetry only; remote Git sync is not configured.",
            }
            return snapshot
        if self.publisher is not None:
            try:
                _commit, remote = self.publisher.fetch()
                return remote
            except Exception:
                snapshot = empty_snapshot()
                snapshot["remote_sync"] = {
                    "status": "offline",
                    "last_success_at": None,
                    "message": "Remote status branch unavailable; local telemetry is active.",
                }
                return snapshot
        return empty_snapshot()

    def _save_and_sync(self, candidate):
        _atomic_json(self.state_path, candidate)
        if self.publisher is None:
            candidate["remote_sync"] = {
                "status": "offline",
                "last_success_at": candidate["remote_sync"].get("last_success_at"),
                "message": "Local telemetry only; remote Git sync is not configured.",
            }
            _atomic_json(self.state_path, candidate)
            self.snapshot = candidate
            return
        try:
            published, _commit = self.publisher.publish(candidate)
            self.snapshot = published
            _atomic_json(self.state_path, self.snapshot)
        except Exception:
            candidate["remote_sync"] = {
                "status": "offline",
                "last_success_at": candidate["remote_sync"].get("last_success_at"),
                "message": "Remote sync offline; local telemetry is saved.",
            }
            self.snapshot = candidate
            _atomic_json(self.state_path, self.snapshot)

    def record(self, payload):
        event = normalize_event(payload, received_at=utc_now())
        with self.lock:
            candidate, accepted = apply_event(self.snapshot, event)
            if not accepted:
                return self.get(), False
            self._save_and_sync(candidate)
            return self.get(), True

    def mark_stale(self, *, now=None):
        with self.lock:
            candidate, changed = mark_stale(
                self.snapshot, now=now, stale_after_seconds=self.stale_after_seconds
            )
            if changed:
                self._save_and_sync(candidate)
            return self.get(), changed

    def get(self):
        with self.lock:
            return deepcopy(self.snapshot)


class PortalServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def __init__(self, address, handler, store, portal_dir):
        self.store = store
        self.portal_dir = Path(portal_dir).resolve()
        super().__init__(address, handler)


def make_handler():
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, _format, *args):
            return

        def _send_json(self, status, data):
            body = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _send_file(self, file_path):
            body = file_path.read_bytes()
            content_type = {
                ".html": "text/html; charset=utf-8",
                ".js": "application/javascript; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".json": "application/json; charset=utf-8",
            }.get(file_path.suffix, "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def _loopback_host(self):
            hostname = urlsplit("//" + self.headers.get("Host", "")).hostname
            return hostname in {"127.0.0.1", "localhost"}

        def do_GET(self):
            if not self._loopback_host():
                self._send_json(403, {"detail": "loopback host required"})
                return
            path = urlsplit(self.path).path
            if path == "/api/status":
                self._send_json(200, self.server.store.get())
                return
            if path == "/api/health":
                snapshot = self.server.store.get()
                self._send_json(200, {
                    "ok": True,
                    "remote_sync": snapshot["remote_sync"]["status"],
                    "updated_at": snapshot.get("updated_at"),
                })
                return
            files = {
                "/": "index.html", "/index.html": "index.html",
                "/portal.js": "portal.js", "/portal.css": "portal.css",
                "/sample-status.demo.json": "sample-status.demo.json",
            }
            name = files.get(path)
            if name is None:
                self._send_json(404, {"detail": "not found"})
                return
            self._send_file(self.server.portal_dir / name)

        def do_POST(self):
            if not self._loopback_host():
                self._send_json(403, {"detail": "loopback host required"})
                return
            origin = self.headers.get("Origin")
            if origin and urlsplit(origin).hostname not in {"127.0.0.1", "localhost"}:
                self._send_json(403, {"detail": "cross-origin writes are disabled"})
                return
            if urlsplit(self.path).path != "/api/events":
                self._send_json(404, {"detail": "not found"})
                return
            if self.headers.get_content_type() != "application/json":
                self._send_json(415, {"detail": "application/json required"})
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                length = 0
            if length < 1 or length > MAX_BODY_BYTES:
                self._send_json(413 if length > MAX_BODY_BYTES else 400, {"detail": "invalid event size"})
                return
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
                snapshot, accepted = self.server.store.record(payload)
            except (UnicodeDecodeError, json.JSONDecodeError, ValidationError) as exc:
                self._send_json(400, {"detail": str(exc)[:180]})
                return
            self._send_json(202 if accepted else 200, {
                "accepted": accepted,
                "event_id": payload.get("event_id") if isinstance(payload, dict) else None,
                "remote_sync": snapshot["remote_sync"]["status"],
            })

    return Handler


def _stale_worker(store, stop_event, interval):
    while not stop_event.wait(interval):
        store.mark_stale()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local Quenting engineering telemetry bridge")
    parser.add_argument("--repo", required=True, help="local Purple Idiot Git worktree root")
    parser.add_argument("--state-dir", default=None, help="local telemetry cache")
    parser.add_argument("--host", default="127.0.0.1", help=argparse.SUPPRESS)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--stale-after", type=int, default=120)
    parser.add_argument("--no-publish", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.host != "127.0.0.1":
        parser.error("the bridge only binds to 127.0.0.1")
    if not 1 <= args.port <= 65535 or args.stale_after < 1:
        parser.error("port and stale threshold are invalid")
    repo = Path(args.repo).expanduser().resolve()
    if not (repo / ".git").exists() and not (repo / ".git").is_file():
        parser.error("--repo must point to a Git worktree root")
    state_dir = Path(args.state_dir).expanduser().resolve() if args.state_dir else (
        Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData/Local")))
        / "PurpleIdiot" / "EngineeringPortal"
    )
    publisher = None if args.no_publish else GitPublisher(repo, state_dir / "git-publish.lock")
    store = SnapshotStore(state_dir, publisher, stale_after_seconds=args.stale_after)
    server = PortalServer(
        ("127.0.0.1", args.port), make_handler(), store,
        repo / "site/engineering-portal",
    )
    stop = threading.Event()
    monitor = threading.Thread(
        target=_stale_worker,
        args=(store, stop, min(max(args.stale_after / 4, 1), 15)),
        daemon=True, name="engineering-portal-stale-monitor",
    )
    monitor.start()
    print("Quenting Engineering Portal: http://127.0.0.1:{}/".format(args.port))
    print("Status branch: {} / {}".format(STATUS_BRANCH, STATUS_PATH))
    print("Remote sync: {}".format(store.get()["remote_sync"]["status"]))
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("Stopping Quenting Engineering Portal.")
    finally:
        stop.set()
        server.shutdown()
        server.server_close()
        monitor.join(timeout=2)


if __name__ == "__main__":
    main()
