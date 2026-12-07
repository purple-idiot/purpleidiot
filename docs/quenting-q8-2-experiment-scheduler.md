# Quenting Q8.2 — Experiment Scheduler

Status: verified and merged in PR #254 as `304df12767b2058784ad10c2f92a80a04dccdb67`.

## Scope

Q8.2 adds deterministic experiment queueing and durable job/result capture on top of the Q8.1 instrument adapter boundary. It does not discover, connect, or select physical instruments. The host explicitly supplies an already configured and connected `InstrumentAdapterRunner`.

## Public API

Exported from `idiot.quenting`:

- `EXPERIMENT_SCHEDULER_SCHEMA_VERSION`
- `ExperimentScheduler` — single-instrument asynchronous priority queue.
- `ExperimentJob` — immutable job snapshot, including request, priority, sequence, state, timestamps, result and sanitized error.
- `SQLiteExperimentStore` — durable SQLite job/request/result persistence.

## Scheduling contract

- Lower integer priority values execute first. Equal priorities retain FIFO submission order through a monotonically increasing database sequence.
- One worker serializes operations for the explicitly selected instrument.
- Jobs may be persisted before the scheduler starts; queued jobs are restored when it starts.
- States are `queued`, `running`, `completed`, `failed` and `cancelled`.
- Requests are Q8.1 `InstrumentRequest` values. Operator, authorization ID, safety-check declarations, parameters and provenance are persisted with the request and passed unchanged to the Q8.1 runner.
- The runner must already be connected. Scheduler startup and submission never call connect, identify or device discovery.
- Queued cancellation prevents execution. Running cancellation cancels the runner task so the Q8.1 adapter cancellation contract is invoked when supported.
- Results are stored transactionally in SQLite and rehydrated as typed `InstrumentExecutionResult` and `InstrumentMeasurement` records.
- A process restart restores queued jobs. Jobs left in `running` are marked failed with an interruption explanation and are not automatically replayed: the previous request may already have reached a physical device.
- Persisted provider errors store only the exception type and a generic message, not potentially sensitive provider diagnostics.

## Durability and operational boundary

The default database is `quenting-experiments.sqlite3` in the current working directory. Supply an explicit path for deployment. The store uses SQLite WAL mode and synchronous FULL commits. The database contains operator and authorization metadata, request parameters and results; host applications must protect file permissions, backups and retention. The scheduler attempts owner-only permissions on a newly created database file where the platform permits it.

This milestone is a single-process, single-selected-instrument scheduler. It is not a distributed queue, multi-instrument router, external identity provider, credential vault or safety interlock. It does not guarantee exactly-once physical execution across power loss. Interrupted running work is deliberately not retried automatically.

## Tests and acceptance

`tests/test_quenting_q8_2_experiment_scheduler.py` covers deterministic priority/FIFO order, durable typed result recovery, queued-job restart, interrupted-job no-replay behavior, queued and active cancellation, sanitized failure persistence, explicit runner selection, no implicit device connection, duplicate request IDs, priority validation and state queries.

Acceptance requires all focused tests, the complete Python 3.9–3.13 CI matrix, all five MPS optional-extra jobs, wheel/sdist package audits, latest-head PR CI, merge, post-merge main CI and hosted tracker deployment.


## Initial CI evidence

PR CI run [#47829492248](https://github.com/purple-idiot/purpleidiot/actions/runs/47829492248) passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs. Python 3.11 ran 1,344 repository tests (23 skipped), including all 16 focused Q8.2 scheduler tests. Wheel/sdist package audits and clean-install checks passed. Latest-head CI, merge and post-merge acceptance remain pending.


## Latest-head CI evidence

Final latest-head PR CI run [#47830157305](https://github.com/purple-idiot/purpleidiot/actions/runs/47830157305) passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs. Python 3.11 ran 1,347 repository tests (23 skipped), including all 16 focused Q8.2 tests. Wheel/sdist audits, clean installs and optional-extra package checks passed. Merge and post-merge verification remain pending.


## Post-merge acceptance

PR #254 merged as `304df12767b2058784ad10c2f92a80a04dccdb67`. Post-merge main CI [#47830766914](https://github.com/purple-idiot/purpleidiot/actions/runs/47830766914) passed all ten jobs across Python 3.9–3.13 and MPS optional extras. Hosted tracker deployment [#47830767063](https://github.com/purple-idiot/purpleidiot/actions/runs/47830767063) succeeded. Q8.2 is complete.
