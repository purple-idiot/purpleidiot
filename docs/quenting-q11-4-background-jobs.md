# Q11.4 — Background Job Lifecycle

## Scope

Q11.4 adds durable, project-scoped job records to Quenting Studio. It defines lifecycle state, explicit worker claims, progress updates, cooperative cancellation and operator-directed recovery after process restart. The job ledger is not a scheduler and does not execute a job body.

## State model

- `queued`: persisted request awaiting an explicit worker claim.
- `running`: explicitly claimed by one worker; the worker identity and heartbeat are recorded.
- `cancel_requested`: cancellation was requested while running; only the owning worker may acknowledge it.
- `cancelled`, `succeeded`, `failed`: terminal outcomes.
- `interrupted`: a running or cancellation-pending job was found during process startup. It requires an explicit recovery decision.

Only the owning worker may update progress, acknowledge cancellation or finish a running job. A queued job can be cancelled immediately because no work has been dispatched.

## Persistence and recovery

Records are stored in an atomic local JSON registry at `<Studio data directory>/quenting-jobs/jobs.json`. Each job stores its project identity, title/type, finite JSON input snapshot, idempotency key, lifecycle timestamps, progress, attempt count, worker lease owner/heartbeat and recovery metadata. Inputs are limited to 2 MiB.

On Studio startup, any `running` or `cancel_requested` record becomes `interrupted`. Its worker lease is cleared and an explicit operator decision is required. Recovery never changes an interrupted job to queued automatically. An operator may explicitly requeue a job only when it is not marked as requiring an external operation. External-operation jobs must be reconciled manually and cannot be requeued through this API.

## API

- `POST /api/quenting/projects/{project_id}/jobs` — create a queued record.
- `GET /api/quenting/projects/{project_id}/jobs` — list project jobs.
- `GET /api/quenting/jobs/{job_id}` — read one job.
- `POST /api/quenting/jobs/{job_id}/claim` — explicitly claim a queued job.
- `PATCH /api/quenting/jobs/{job_id}/progress` — update progress as the owning worker.
- `POST /api/quenting/jobs/{job_id}/cancel` — request or immediately apply cancellation.
- `POST /api/quenting/jobs/{job_id}/cancel/acknowledge` — acknowledge cooperative cancellation as the owning worker.
- `POST /api/quenting/jobs/{job_id}/finish` — record success/failure as the owning worker.
- `POST /api/quenting/jobs/{job_id}/recovery` — record an explicit operator recovery decision.
- `GET /quenting/jobs` — open the local Jobs workspace.

## Boundaries

This milestone provides lifecycle records and API/UI controls only. It does not add a worker scheduler, automatic dispatch, execution engine, external adapter calls, distributed queue, lease expiry/reassignment, exactly-once execution guarantee, or authentication/authorization for remote multi-user deployments. A worker ID is an ownership label in this local Studio API, not a security credential.


Worker progress updates include the claiming worker's `worker_id` so the API can enforce owner-only updates.
