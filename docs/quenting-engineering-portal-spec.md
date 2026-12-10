# Quenting Engineering Portal — Implementation Specification

## Purpose

Build a small, practical engineering status portal for the Quenting development programme. It is a monitoring surface for the Product Director and the central architect. It is not a product, agent orchestration platform, task planner, or replacement for Codex.

The portal must show the real state of local Codex work and GitHub delivery evidence. It must never fabricate activity or infer that an agent is running merely because a task exists.

## Repository and branch

- Repository: `purple-idiot/purpleidiot`
- Implementation branch: `feature/quenting-engineering-portal`
- Never commit to or merge into `main` without explicit Product Director approval.
- Keep the portal isolated under `site/engineering-portal/` and `tools/engineering-portal/`. Do not modify Quenting product modules.
- Preserve the existing Quenting milestone roadmap and tracker. The portal consumes them; it does not redefine them.

## User experience

Build a responsive browser dashboard with these views:

1. **Overview**
   - Current Quenting engineering stage and the agreed post-Q12 sequence:
     Architecture & Engineering Readiness; Device Engineering; Physical CAD; Simulation Engineering; Technology Verification; Manufacturing Export; Independent Acceptance.
   - Current active workstreams, current task, actual status, last heartbeat/update, branch, latest commit, latest test result and blockers.
   - Overall integration status and latest GitHub Actions result.
2. **Workstreams**
   - One row/card per workstream.
   - Status values: queued, running, blocked, review, completed, failed, stale, unknown.
   - Show owner/worker label, task, branch/worktree, changed files, commit SHA, test command/result, blockers and updated timestamp.
3. **Activity timeline**
   - Append-only event history: task started, progress, blocked, resumed, test started/passed/failed, commit created, push completed, PR opened, review requested, review completed.
   - Each event links to the relevant GitHub branch, commit, PR or Actions run where available.
4. **Integration and approvals**
   - PR list, CI state, changed-file summary and review status.
   - Clearly distinguish proposed, reviewed, approved and merged.
   - The portal must not merge, push, approve, or otherwise perform GitHub mutations.
5. **Decision log**
   - Record architect decisions, Product Director decisions, accepted trade-offs and unresolved questions.
   - No fabricated decisions. Include actor and timestamp.

## Data and visibility architecture

Use GitHub as the shared source of truth so the user can view the portal and the architect can inspect the same status from repository data.

- Static frontend: `site/engineering-portal/`, deployed through the existing GitHub Pages workflow.
- Sanitized status snapshot: a dedicated branch named `codex-status`, file `status/engineering-status.json`.
- The static frontend polls the raw JSON from that branch (configurable URL) and GitHub's public repository API for branches, pull requests and Actions metadata.
- A local publisher/bridge runs on the user's Windows PC, receives explicit status events from Codex workers, updates a local snapshot and serializes Git commits/pushes to `codex-status`.
- The bridge must use the user's existing Git credential manager; never ask for, store, print, or commit a PAT/token/password.
- Bind the local bridge to loopback only (127.0.0.1). Do not expose a local unauthenticated write endpoint to the LAN or internet.
- The local publisher may publish only sanitized engineering metadata. Never publish source contents, diffs, environment variables, credentials, local absolute paths, raw prompts, chat transcripts or private user data.
- If the repository is public, the status snapshot is public. Display a clear visibility notice in the local setup guide and dashboard. Do not publish any data that should be private.
- If remote publication is unavailable, local monitoring must still work and visibly indicate that remote sync is offline.
- ChatGPT/architect monitoring is via the same GitHub status branch, commits, PRs and CI evidence on demand. Do not claim passive/live access to the user's PC or ChatGPT access to localhost.

## Local bridge and Codex integration

- Prefer supported Codex CLI hooks or app-server event notifications only after verifying their exact availability in the installed CLI. Do not assume undocumented event names or APIs.
- Provide a small documented event ingestion API and a helper CLI/script so Codex workers can report status explicitly even if automatic hooks are unavailable.
- Each worker event must include a stable workstream ID, worker/session label, event type, task summary, timestamp and optional branch/commit/test/blocker metadata.
- The bridge maintains a latest-state record per workstream and an append-only bounded event log.
- Serialize concurrent writes and Git pushes to prevent branch races.
- Add heartbeat/stale detection. A worker with no heartbeat beyond the configured threshold becomes stale, not running.
- The bridge must not kill, start, pause, or otherwise control Codex processes. It observes and reports only.

## Security and reliability

- Strictly validate event payloads and lengths.
- Bind write API to loopback; use a per-run random local token if required by the chosen implementation.
- No shell interpolation of user-supplied event fields.
- Git operations must use argument arrays, a fixed repository path and a fixed allow-listed status branch/path.
- Never accept arbitrary paths, commands, branch names or remote URLs from events.
- Publish atomically; preserve the last valid snapshot if a push fails.
- Show last successful remote sync and any error in the UI.
- Do not expose secrets in logs, browser responses or telemetry.

## Implementation constraints

- Inspect the current project structure and existing GitHub Pages workflow before editing.
- Reuse the existing static-site deployment workflow; extend its path filters to include `site/engineering-portal/**`.
- Prefer dependency-free HTML/CSS/JavaScript for the static dashboard and Python standard library for the local bridge, unless an existing repository convention justifies otherwise.
- Do not add a database or cloud service for the first version.
- Do not build a new agent orchestration system, agent registry, task planner, or autonomous control plane.
- Add tests for event validation, state transitions, stale detection, atomic snapshots and concurrent updates.
- Add a setup guide with exact Windows PowerShell commands and safe Git configuration steps.
- Add a sample status fixture clearly labelled as demo data; the live dashboard must default to an honest empty/unknown state until real events arrive.
- Keep existing Quenting code and tests unaffected.

## Acceptance criteria

1. Dashboard loads as a GitHub Pages static site and works on desktop and mobile.
2. It displays live workstream state from `codex-status/status/engineering-status.json`.
3. The local bridge accepts a valid event and updates the correct workstream.
4. Invalid or oversized events are rejected without corrupting the snapshot.
5. Concurrent worker events do not lose updates or corrupt the Git status branch.
6. Stale workers are visibly marked stale.
7. The dashboard displays branches, PRs and CI results using public GitHub metadata and links to source evidence.
8. The UI clearly separates local telemetry from GitHub-confirmed facts.
9. No credentials, raw prompts, source code or local absolute paths are published.
10. No merge or approval action is available in the portal.
11. Focused tests pass and existing project tests remain unaffected.
12. No changes are made to `main`; implementation is delivered as a reviewable PR only after local verification.

## Execution directive

Implement the working MVP, not just this specification. First inspect the existing Pages workflow and site conventions, then build the static portal, local bridge, Codex event helper, tests and Windows setup guide. Verify every claimed capability. If a Codex integration mechanism is unavailable, use the explicit helper CLI and document that limitation rather than inventing an integration.
