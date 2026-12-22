-- PH-04: durable, exclusive worker leases. This migration does not enable workload execution.
ALTER TABLE picho_deployments
    ADD COLUMN IF NOT EXISTS attempt_count INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS max_attempts INTEGER NOT NULL DEFAULT 3,
    ADD COLUMN IF NOT EXISTS lease_owner TEXT,
    ADD COLUMN IF NOT EXISTS lease_token UUID,
    ADD COLUMN IF NOT EXISTS lease_expires_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS last_error_code TEXT,
    ADD COLUMN IF NOT EXISTS started_at TIMESTAMPTZ,
    ADD COLUMN IF NOT EXISTS finished_at TIMESTAMPTZ;

ALTER TABLE picho_deployments
    ADD CONSTRAINT picho_deployments_attempt_count_check CHECK (attempt_count >= 0),
    ADD CONSTRAINT picho_deployments_max_attempts_check CHECK (max_attempts BETWEEN 1 AND 10);

CREATE INDEX IF NOT EXISTS picho_deployments_worker_queue_idx
    ON picho_deployments (created_at ASC)
    WHERE status = 'queued';

CREATE INDEX IF NOT EXISTS picho_deployments_expired_lease_idx
    ON picho_deployments (lease_expires_at)
    WHERE status IN ('accepted', 'building');
