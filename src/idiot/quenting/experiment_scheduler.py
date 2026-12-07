"""Deterministic, durable experiment scheduling for Quenting instruments.

The scheduler serializes requests through one explicitly configured Q8.1
InstrumentAdapterRunner. SQLite persists queued jobs and execution outcomes.
Interrupted running jobs are failed on restart rather than silently replayed.
"""
import asyncio
import json
import os
import sqlite3
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from .instrument import (
    InstrumentAdapterError,
    InstrumentAdapterRunner,
    InstrumentExecutionResult,
    InstrumentMeasurement,
    InstrumentRequest,
)


EXPERIMENT_SCHEDULER_SCHEMA_VERSION = "1.0"
_TERMINAL_STATES = ("completed", "failed", "cancelled")


def _now():
    return datetime.now(timezone.utc).isoformat()


def _request_payload(request):
    return {
        "request_id": request.request_id,
        "operation": request.operation,
        "parameters": request.parameters,
        "timeout_seconds": request.timeout_seconds,
        "operator": request.operator,
        "authorization_id": request.authorization_id,
        "safety_checks": list(request.safety_checks),
        "provenance": request.provenance,
    }


def _request_from_payload(payload):
    values = dict(payload)
    values["safety_checks"] = tuple(values.get("safety_checks", ()))
    return InstrumentRequest(**values)


def _result_payload(result):
    return {
        "request_id": result.request_id,
        "instrument_id": result.instrument_id,
        "status": result.status,
        "measurements": [
            {
                "name": item.name,
                "value": item.value,
                "unit": item.unit,
                "uncertainty": item.uncertainty,
                "metadata": item.metadata,
            }
            for item in result.measurements
        ],
        "started_at_utc": result.started_at_utc,
        "completed_at_utc": result.completed_at_utc,
        "provenance": result.provenance,
        "provider_job_id": result.provider_job_id,
    }


def _result_from_payload(payload):
    values = dict(payload)
    values["measurements"] = tuple(
        InstrumentMeasurement(**item) for item in values.get("measurements", ())
    )
    return InstrumentExecutionResult(**values)


@dataclass(frozen=True)
class ExperimentJob:
    """Immutable persisted view of one scheduled instrument request."""

    job_id: str
    request: InstrumentRequest
    priority: int
    sequence: int
    status: str
    created_at_utc: str
    updated_at_utc: str
    result: object = None
    error: str = ""

    @property
    def terminal(self):
        return self.status in _TERMINAL_STATES


class SQLiteExperimentStore:
    """SQLite-backed queue and result store with durable commits.

    The database stores request authorization metadata and execution
    provenance alongside results. Protect the database file using the host
    application's filesystem and backup policies.
    """

    def __init__(self, database_path="quenting-experiments.sqlite3"):
        if not isinstance(database_path, str) or not database_path.strip():
            raise ValueError("database_path must be a non-empty path")
        self.database_path = database_path
        if database_path != ":memory:":
            path = Path(database_path).expanduser()
            path.parent.mkdir(parents=True, exist_ok=True)
            database_path = str(path)
        self._lock = threading.RLock()
        self._closed = False
        self._connection = sqlite3.connect(
            database_path, timeout=30.0, check_same_thread=False
        )
        self._connection.row_factory = sqlite3.Row
        with self._lock:
            self._connection.execute("PRAGMA journal_mode=WAL")
            self._connection.execute("PRAGMA synchronous=FULL")
            self._connection.execute(
                """
                CREATE TABLE IF NOT EXISTS experiment_jobs (
                    sequence INTEGER PRIMARY KEY AUTOINCREMENT,
                    job_id TEXT NOT NULL UNIQUE,
                    request_json TEXT NOT NULL,
                    priority INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    created_at_utc TEXT NOT NULL,
                    updated_at_utc TEXT NOT NULL,
                    result_json TEXT,
                    error TEXT NOT NULL DEFAULT ''
                )
                """
            )
            self._connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_experiment_jobs_status_priority "
                "ON experiment_jobs(status, priority, sequence)"
            )
            self._connection.commit()
        if database_path != ":memory:":
            try:
                os.chmod(database_path, 0o600)
            except OSError:
                # Permissions are ultimately controlled by the host platform.
                pass

    def _ensure_open(self):
        if self._closed:
            raise RuntimeError("experiment store is closed")

    def _row_to_job(self, row):
        result = None
        if row["result_json"]:
            result = _result_from_payload(json.loads(row["result_json"]))
        return ExperimentJob(
            job_id=row["job_id"],
            request=_request_from_payload(json.loads(row["request_json"])),
            priority=row["priority"],
            sequence=row["sequence"],
            status=row["status"],
            created_at_utc=row["created_at_utc"],
            updated_at_utc=row["updated_at_utc"],
            result=result,
            error=row["error"],
        )

    def create_job(self, request, priority):
        self._ensure_open()
        if not isinstance(request, InstrumentRequest):
            raise TypeError("request must be an InstrumentRequest")
        if isinstance(priority, bool) or not isinstance(priority, int):
            raise TypeError("priority must be an integer")
        now = _now()
        payload = json.dumps(_request_payload(request), allow_nan=False, sort_keys=True)
        with self._lock:
            try:
                cursor = self._connection.execute(
                    """
                    INSERT INTO experiment_jobs
                    (job_id, request_json, priority, status, created_at_utc, updated_at_utc)
                    VALUES (?, ?, ?, 'queued', ?, ?)
                    """,
                    (request.request_id, payload, priority, now, now),
                )
                self._connection.commit()
            except sqlite3.IntegrityError as exc:
                self._connection.rollback()
                raise ValueError(
                    "a scheduled job already exists for request_id '{}'".format(
                        request.request_id
                    )
                ) from exc
            row = self._connection.execute(
                "SELECT * FROM experiment_jobs WHERE sequence = ?", (cursor.lastrowid,)
            ).fetchone()
            return self._row_to_job(row)

    def get_job(self, job_id):
        self._ensure_open()
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM experiment_jobs WHERE job_id = ?", (job_id,)
            ).fetchone()
        return self._row_to_job(row) if row else None

    def list_jobs(self, status=None):
        self._ensure_open()
        with self._lock:
            if status is None:
                rows = self._connection.execute(
                    "SELECT * FROM experiment_jobs ORDER BY priority ASC, sequence ASC"
                ).fetchall()
            else:
                rows = self._connection.execute(
                    "SELECT * FROM experiment_jobs WHERE status = ? "
                    "ORDER BY priority ASC, sequence ASC",
                    (status,),
                ).fetchall()
        return tuple(self._row_to_job(row) for row in rows)

    def mark_running(self, job_id):
        self._ensure_open()
        with self._lock:
            cursor = self._connection.execute(
                "UPDATE experiment_jobs SET status='running', updated_at_utc=? "
                "WHERE job_id=? AND status='queued'",
                (_now(), job_id),
            )
            self._connection.commit()
            return cursor.rowcount == 1

    def complete(self, job_id, result):
        self._ensure_open()
        if not isinstance(result, InstrumentExecutionResult):
            raise TypeError("result must be an InstrumentExecutionResult")
        payload = json.dumps(_result_payload(result), allow_nan=False, sort_keys=True)
        with self._lock:
            cursor = self._connection.execute(
                "UPDATE experiment_jobs SET status='completed', result_json=?, "
                "error='', updated_at_utc=? WHERE job_id=? AND status='running'",
                (payload, _now(), job_id),
            )
            self._connection.commit()
            return cursor.rowcount == 1

    def fail(self, job_id, error):
        self._ensure_open()
        with self._lock:
            cursor = self._connection.execute(
                "UPDATE experiment_jobs SET status='failed', error=?, updated_at_utc=? "
                "WHERE job_id=? AND status='running'",
                (error, _now(), job_id),
            )
            self._connection.commit()
            return cursor.rowcount == 1

    def cancel_queued(self, job_id):
        self._ensure_open()
        with self._lock:
            cursor = self._connection.execute(
                "UPDATE experiment_jobs SET status='cancelled', "
                "error='Cancelled before execution', updated_at_utc=? "
                "WHERE job_id=? AND status='queued'",
                (_now(), job_id),
            )
            self._connection.commit()
            return cursor.rowcount == 1

    def cancel_running(self, job_id):
        self._ensure_open()
        with self._lock:
            cursor = self._connection.execute(
                "UPDATE experiment_jobs SET status='cancelled', "
                "error='Execution cancelled by scheduler', updated_at_utc=? "
                "WHERE job_id=? AND status='running'",
                (_now(), job_id),
            )
            self._connection.commit()
            return cursor.rowcount == 1

    def fail_interrupted(self):
        """Never automatically replay a request that may have reached hardware."""
        self._ensure_open()
        with self._lock:
            cursor = self._connection.execute(
                "UPDATE experiment_jobs SET status='failed', "
                "error='Interrupted by scheduler restart; not automatically replayed', "
                "updated_at_utc=? WHERE status='running'",
                (_now(),),
            )
            self._connection.commit()
            return cursor.rowcount

    def close(self):
        if not self._closed:
            with self._lock:
                self._connection.close()
                self._closed = True


class ExperimentScheduler:
    """FIFO-stable priority queue executing through one explicit Q8.1 runner.

    Lower integer priority values execute first. Equal priorities preserve
    submission order. One worker serializes operations for the selected
    instrument. The runner must already be connected; this scheduler never
    discovers, connects or selects hardware.
    """

    def __init__(self, runner, store=None):
        if not isinstance(runner, InstrumentAdapterRunner):
            raise TypeError("runner must be an InstrumentAdapterRunner")
        self.runner = runner
        self.store = store or SQLiteExperimentStore()
        if not isinstance(self.store, SQLiteExperimentStore):
            raise TypeError("store must be a SQLiteExperimentStore")
        self._queue = asyncio.PriorityQueue()
        self._worker = None
        self._started = False
        self._closed = False
        self._active = {}
        self._events = {}

    async def start(self):
        if self._closed:
            raise RuntimeError("scheduler is closed")
        if self._started:
            return self
        self.store.fail_interrupted()
        for job in self.store.list_jobs(status="queued"):
            self._queue.put_nowait((job.priority, job.sequence, job.job_id))
        self._started = True
        self._worker = asyncio.create_task(self._work())
        return self

    async def submit(self, request, priority=0):
        if self._closed:
            raise RuntimeError("scheduler is closed")
        job = self.store.create_job(request, priority)
        self._events[job.job_id] = asyncio.Event()
        if self._started:
            self._queue.put_nowait((job.priority, job.sequence, job.job_id))
        return job.job_id

    async def _work(self):
        while True:
            priority, sequence, job_id = await self._queue.get()
            try:
                job = self.store.get_job(job_id)
                if job is None or job.status != "queued":
                    continue
                if not self.store.mark_running(job_id):
                    continue
                event = self._events.setdefault(job_id, asyncio.Event())
                execution = asyncio.create_task(self.runner.execute(job.request))
                self._active[job_id] = execution
                try:
                    result = await execution
                except asyncio.CancelledError:
                    self.store.cancel_running(job_id)
                    event.set()
                    continue
                except Exception as exc:
                    # Persist only the exception type, not potentially sensitive
                    # provider error text or credential-bearing diagnostics.
                    error = "{}: execution failed; inspect adapter-side diagnostics".format(
                        type(exc).__name__
                    )
                    self.store.fail(job_id, error)
                    event.set()
                else:
                    if not self.store.complete(job_id, result):
                        self.store.fail(
                            job_id, "SchedulerStoreError: result could not be committed"
                        )
                    event.set()
                finally:
                    self._active.pop(job_id, None)
            finally:
                self._queue.task_done()

    async def get_job(self, job_id):
        return self.store.get_job(job_id)

    async def list_jobs(self, status=None):
        return self.store.list_jobs(status=status)

    async def wait(self, job_id):
        job = self.store.get_job(job_id)
        if job is None:
            raise KeyError(job_id)
        if job.terminal:
            return job
        if not self._started:
            raise RuntimeError("start the scheduler before waiting for queued jobs")
        event = self._events.setdefault(job_id, asyncio.Event())
        await event.wait()
        return self.store.get_job(job_id)

    async def cancel(self, job_id):
        job = self.store.get_job(job_id)
        if job is None:
            raise KeyError(job_id)
        if job.terminal:
            return job
        if self.store.cancel_queued(job_id):
            event = self._events.setdefault(job_id, asyncio.Event())
            event.set()
            return self.store.get_job(job_id)
        execution = self._active.get(job_id)
        if execution is not None:
            execution.cancel()
            event = self._events.setdefault(job_id, asyncio.Event())
            await event.wait()
        return self.store.get_job(job_id)

    async def shutdown(self, wait=True):
        if self._closed:
            return
        self._closed = True
        if self._started:
            if wait:
                await self._queue.join()
            else:
                for job in self.store.list_jobs(status="queued"):
                    self.store.cancel_queued(job.job_id)
                for execution in tuple(self._active.values()):
                    execution.cancel()
                await self._queue.join()
            if self._worker is not None:
                self._worker.cancel()
                await asyncio.gather(self._worker, return_exceptions=True)
        self._started = False

    def close_store(self):
        """Close the underlying SQLite store after scheduler shutdown."""
        if self._started:
            raise RuntimeError("shutdown the scheduler before closing its store")
        self.store.close()
