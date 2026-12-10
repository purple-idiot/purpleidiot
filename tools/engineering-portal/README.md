# Quenting Engineering Portal — Windows setup

This is a read-only monitoring portal. The local bridge accepts explicit worker events, keeps a local cache, and publishes only sanitized metadata to `codex-status/status/engineering-status.json` using the configured Git remote and Windows Git Credential Manager. It does not control Codex processes and has no GitHub approval, merge, or push controls. Since `purple-idiot/purpleidiot` is public, status events are public. Never report prompts, transcripts, source contents, secrets, personal data, or local absolute paths.

## Prerequisites

- Windows 10/11, Python 3.9+, Git for Windows with Git Credential Manager configured for `https://github.com/`.
- A local clone/worktree of `purple-idiot/purpleidiot` with `origin` pointing to that repository and permission to push the `codex-status` branch.
- Codex CLI is optional. Event reporting is explicit because this installed CLI exposes no supported `codex hooks` command. Its experimental app-server schema includes thread/turn/item and hook notifications, but this portal does not launch app-server or claim automatic session discovery. Workers can call `report_event.py` explicitly.

Confirm Git can authenticate without putting credentials in commands or files:

```powershell
$Repo = (Resolve-Path C:\path\to\purpleidiot).Path
git -C $Repo remote -v
git -C $Repo ls-remote origin refs/heads/codex-status
```

### Configure and verify Git Credential Manager

The bridge inherits Git's configured credential helper. On Windows, install Git for Windows with Git Credential Manager (GCM), then configure it interactively if required:

```powershell
git credential-manager configure
git config --show-origin --get-all credential.helper
git -C $Repo ls-remote origin refs/heads/codex-status
```

On the first GitHub authentication prompt, complete GCM's browser/device OAuth sign-in. GCM stores its credential in Windows Credential Manager; do not create a PAT for this setup, paste a token into a URL, or save credentials in a script. `ls-remote` must return the current `codex-status` ref without an authentication error. It confirms read authentication. For publishing, start the bridge and report a genuine, sanitized work event; success is confirmed when the API response and `/api/status` show `remote_sync: online` and a `last_success_at`. That operation publishes a public status commit, so do not use synthetic events as an auth test. Ensure `codex-status` already contains `status/engineering-status.json` and the account has permission to push it.

If Git authentication is unavailable, the bridge still accepts the event, atomically saves it locally, and reports `remote_sync: offline`; the event is not lost. The focused suite verifies that behavior with a deterministic authentication-denied Git fixture and also verifies successful publication to a temporary bare Git remote. Neither test writes to the public status branch. On the implementation machine, GCM 2.6.1 was installed and configured as the helper, but the GitHub server rejected the stored credential (`Invalid username or token`). Therefore live GCM publication could not be verified here; no credential value was read or printed.

The status branch is allow-listed; the bridge never checks it out or changes the clone's branch, index, or working tree. It fetches and creates a status-only commit tree, then uses a fast-forward push.

## Start locally

Open PowerShell in the repository root. Set the path to your own clone:

```powershell
$Repo = (Resolve-Path .).Path
python .\tools\engineering-portal\bridge.py --repo $Repo
```

Keep that window open. Open <http://127.0.0.1:8765/>. The UI will report when remote sync is offline and continues to serve the local cache. State is stored under `%LOCALAPPDATA%\PurpleIdiot\EngineeringPortal`. Press Ctrl+C to stop. Change the listening port with `--port 8766`; the host is intentionally fixed to loopback.

If Windows rejects port 8765 with `WinError 10013`, start with `--port 18765`, open <http://127.0.0.1:18765/>, and pass `--port 18765` to `report_event.py`. This alternate port was verified on the implementation machine.

## Report an explicit event

In another PowerShell window (from the same repository root):

```powershell
python .\tools\engineering-portal\report_event.py device-engineering task_started "Reviewing transmon parameter bounds" --worker "Codex device session" --branch "codex/quenting-device-physics" --worktree-label "device physics worktree"
```

Commands/event summaries are length-limited and checked for secrets and absolute paths. Report only deliberate status milestones. Example test event:

```powershell
python .\tools\engineering-portal\report_event.py architecture-readiness test_passed "Portal focused tests passed" --worker "local verification" --test-status passed --test-command "python -m unittest discover -s tools/engineering-portal/tests -v"
```

The helper targets only `127.0.0.1`; it does not upload code or capture terminal output. Events remain visible in local status and are pushed as sanitized status commits when authentication/network are available. Missing heartbeats transition a running workstream to stale (default 120 seconds; tune with `--stale-after`).

## Hosted portal

GitHub Pages serves this static dashboard. It reads the public raw status snapshot from the `codex-status` branch and public GitHub API branch, pull request, and Actions metadata. If GitHub rate-limits the browser, use Refresh later. Hosted mode cannot read your local PC or bridge. The demo fixture is synthetic and loads only after explicitly selecting “View demo fixture”; it is never a default/live source.

## Codex event integration

The verified CLI version during portal implementation was Codex `0.174.0-alpha.17`. `codex --help` did not list a `hooks` command. `codex app-server generate-json-schema --experimental` generated schemas with thread, turn, item and hook notification shapes. This is an experimental protocol surface, not evidence of a stable passive hook. Therefore reporting uses the explicit helper CLI. No agent launch, pause, termination, orchestration or task planning is implemented here.
