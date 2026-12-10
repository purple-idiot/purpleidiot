#!/usr/bin/env python3
"""Report an explicit, sanitized Quenting workstream event to localhost."""
import argparse
from datetime import datetime, timezone
import json
import urllib.error
import urllib.request
import uuid

WORKSTREAMS = {
    "architecture-readiness", "device-engineering", "physical-cad",
    "simulation-engineering", "technology-verification",
    "manufacturing-export", "independent-acceptance",
}
EVENTS = {
    "task_started", "progress", "blocked", "resumed", "heartbeat",
    "test_started", "test_passed", "test_failed", "task_completed",
    "commit_created", "push_completed", "pr_opened", "review_requested",
    "review_completed", "decision_recorded",
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workstream", choices=sorted(WORKSTREAMS))
    parser.add_argument("event_type", choices=sorted(EVENTS))
    parser.add_argument("task", help="short sanitized task summary; never paste prompts or source")
    parser.add_argument("--worker", required=True, help="short session/worker label")
    parser.add_argument("--branch")
    parser.add_argument("--worktree-label")
    parser.add_argument("--commit-sha")
    parser.add_argument("--test-status", choices=["unknown", "running", "passed", "failed", "skipped"])
    parser.add_argument("--test-command", help="short command label")
    parser.add_argument("--blocker", action="append", default=[])
    parser.add_argument("--changed-file", action="append", default=[])
    parser.add_argument("--pull-request-url")
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args(argv)
    event = {
        "event_id": "evt-" + uuid.uuid4().hex,
        "workstream_id": args.workstream,
        "worker": args.worker,
        "event_type": args.event_type,
        "task": args.task,
        "timestamp": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
    }
    for key, value in (("branch", args.branch), ("worktree_label", args.worktree_label),
                       ("commit_sha", args.commit_sha), ("test_status", args.test_status),
                       ("test_command", args.test_command), ("pull_request_url", args.pull_request_url)):
        if value is not None:
            event[key] = value
    if args.blocker:
        event["blockers"] = args.blocker
    if args.changed_file:
        event["changed_files"] = args.changed_file
    request = urllib.request.Request(
        "http://127.0.0.1:{}/api/events".format(args.port),
        data=json.dumps(event).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            result = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        parser.error("local bridge rejected/unavailable: {}".format(type(exc).__name__))
    print("Event {}: {} (remote sync {})".format(
        event["event_id"], "accepted" if result.get("accepted") else "already recorded",
        result.get("remote_sync", "unknown"),
    ))


if __name__ == "__main__":
    main()
