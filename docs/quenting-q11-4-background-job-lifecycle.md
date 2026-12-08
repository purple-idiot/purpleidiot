# Q11.4 — Background job lifecycle

## Scope

Q11.4 adds durable, project-scoped job records and an explicit lifecycle API. Jobs are queued as immutable input snapshots, claimed explicitly by a worker, updated with progress, and completed or cancelled through explicit transitions. The local Studio does not automatically dispatch queued work.

A process restart changes every persisted `running` job to `interrupted`. Recovery is an operator decision; the service never silently retries an interrupted operation. Jobs marked as requiring external operations cannot be requeued through the recovery API because their external side effects may be uncertain.

## Job record

Each job records its schema version, job and project IDs, project name snapshot, title, type, finite JSON input, status, progress, message, external-operation flag, optional project-scoped idempotency key, creation/update/start/finish timestamps, worker lease owner and heartbeat, attempt count, error and recovery review fields.

Supported job types: `simulation`, `benchmark`, `diagnostic`, `adapter_operation` and `other`.

Supported states: `queued`, `running`, `cancel_requested`, `cancelled`, `succeeded`, `failed` and `interrupted`.

Input is limited to 2 MiB and must be finite JSON. The store uses atomic local JSON replacement. Archived projects cannot receive new jobs.

## API

- `POST /api/quenting/projects/{project_id}/jobs` — create a queued job.
- `GET /api/quenting/projects/{project_id}/jobs` — list project jobs.
- `GET /api/quenting/jobs/{job_id}` — inspect a job.
- `POST /api/quenting/jobs/{job_id}/claim` — explicitly claim a queued job with `worker_id`.
- `PATCH /api/quenting/jobs/{job_id}/progress` — update progress/message for a running job.
- `POST /api/quenting/jobs/{job_id}/cancel` — cancel a queued job immediately or request cooperative cancellation of a running job.
- `POST /api/quenting/jobs/{job_id}/cancel/acknowledge` — owning worker acknowledges a cancellation request.
- `POST /api/quenting/jobs/{job_id}/finish` — owning worker lifecycle client records success/failure.
- `POST /api/quenting/jobs/{job_id}/recovery` — operator explicitly resolves an interrupted job.
- `GET /quenting/jobs` — local project jobs workspace.

## Safety boundaries

- Queue creation records intent only; it does not start a worker or execute a simulation/adapter.
- Claim is an explicit API operation; no scheduler or background dispatcher is introduced.
- Cancellation of running work is cooperative. A request is not reported as cancelled until the worker acknowledges it.
- A restarted running job becomes `interrupted`, not `queued`. Its attempt is not incremented and no operation is replayed.
- An interrupted external-operation job cannot be requeued by the recovery API; reconcile provider-side effects manually first.
- The worker ID is an ownership marker, not authentication. This local API does not provide multi-user authorization or process isolation.
- Idempotency keys deduplicate job creation within a project; they do not guarantee exactly-once execution of external side effects.
- Atomic JSON persistence protects against partial file replacement but is not a multi-process database or distributed queue.

## Acceptance

- Persist queue records and retrieve them after a Studio restart.
- Enforce legal claim, progress, completion and cooperative cancellation transitions.
- Mark in-flight jobs interrupted after restart and require explicit recovery.
- Prevent automatic retry and reject requeue of interrupted external-operation jobs.
- Enforce project scoping, archived-project restrictions, input validation and optional idempotency keys.
- Preserve all Q11.1–Q11.3 project and evidence functionality.
