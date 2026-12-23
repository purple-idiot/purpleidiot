"""Durable SLA breach detection and internal escalation enqueueing."""
from __future__ import annotations

import os
import time
from uuid import uuid4

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


POLL_SECONDS = 30
BATCH_SIZE = 100


def _connect():
    return psycopg.connect(
        host=os.getenv("PGHOST", "127.0.0.1"),
        port=int(os.getenv("PGPORT", "5432")),
        dbname=os.getenv("PGDATABASE", "picho"),
        user=os.getenv("PGUSER", "picho"),
        password=os.getenv("PGPASSWORD", ""),
        connect_timeout=3,
        row_factory=dict_row,
    )


def process_due_breaches(limit: int = BATCH_SIZE) -> int:
    """Mark due breaches and enqueue internal alerts in one transaction."""
    if not isinstance(limit, int) or isinstance(limit, bool) or not 1 <= limit <= 1000:
        raise ValueError("limit_must_be_between_1_and_1000")

    emitted = 0
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT sla.ticket_id, sla.first_response_due_at,
                          sla.resolution_due_at, sla.response_breached_at,
                          sla.resolution_breached_at, sla.first_responded_at,
                          sla.resolved_at, ticket.subject, NOW() AS checked_at
                   FROM picho_support_ticket_sla AS sla
                   JOIN picho_support_tickets AS ticket ON ticket.id=sla.ticket_id
                   WHERE sla.state='active'
                     AND ticket.status NOT IN ('resolved','closed')
                     AND (
                       (sla.first_responded_at IS NULL
                        AND sla.first_response_due_at <= NOW()
                        AND sla.response_breached_at IS NULL)
                       OR
                       (sla.resolved_at IS NULL
                        AND sla.resolution_due_at <= NOW()
                        AND sla.resolution_breached_at IS NULL)
                     )
                   ORDER BY LEAST(
                       COALESCE(sla.first_response_due_at, 'infinity'::timestamptz),
                       COALESCE(sla.resolution_due_at, 'infinity'::timestamptz)
                   ), sla.ticket_id
                   LIMIT %s
                   FOR UPDATE OF sla SKIP LOCKED""",
                (limit,),
            )
            for row in cursor.fetchall():
                ticket_id = row["ticket_id"]
                checks = (
                    ("response", row["first_response_due_at"], row["first_responded_at"],
                     row["response_breached_at"], "response_breached",
                     "sla_response_breached", "sla-response-breached"),
                    ("resolution", row["resolution_due_at"], row["resolved_at"],
                     row["resolution_breached_at"], "resolution_breached",
                     "sla_resolution_breached", "sla-resolution-breached"),
                )
                for _, deadline, completed_at, breached_at, audit_type, event_type, key_prefix in checks:
                    if deadline is None or completed_at is not None or breached_at is not None:
                        continue
                    if deadline > row["checked_at"]:
                        continue
                    cursor.execute(
                        """UPDATE picho_support_ticket_sla
                           SET """ + ("response_breached_at" if audit_type == "response_breached"
                                      else "resolution_breached_at") + """=NOW(), updated_at=NOW()
                           WHERE ticket_id=%s AND """ +
                        ("response_breached_at" if audit_type == "response_breached"
                         else "resolution_breached_at") + " IS NULL",
                        (ticket_id,),
                    )
                    if cursor.rowcount != 1:
                        continue
                    cursor.execute(
                        """INSERT INTO picho_support_sla_audit_events
                           (id,ticket_id,event_type,actor_role,actor_identifier,details)
                           VALUES (%s,%s,%s,'system','sla-monitor',%s)""",
                        (uuid4(), ticket_id, audit_type,
                         Jsonb({"deadline": deadline.isoformat()})),
                    )
                    cursor.execute(
                        """INSERT INTO picho_notification_outbox
                           (id,event_key,ticket_id,recipient_kind,event_type,payload)
                           VALUES (%s,%s,%s,'support',%s,%s)
                           ON CONFLICT (event_key) DO NOTHING""",
                        (uuid4(), f"{key_prefix}:{ticket_id}", ticket_id, event_type,
                         Jsonb({"subject": row["subject"], "deadline": deadline.isoformat()})),
                    )
                    emitted += 1
    return emitted


def run_worker() -> None:
    while True:
        try:
            process_due_breaches()
        except (KeyboardInterrupt, SystemExit):
            raise
        except Exception:
            # A transient database outage must not terminate the worker.
            pass
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    run_worker()
