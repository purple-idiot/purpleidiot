"""Real PostgreSQL persistence and tenant-boundary tests for PH-10.3.1."""
import os
import unittest
from uuid import UUID, uuid4

import psycopg

from app.support_operations import list_notifications, notification_summary, retry_dead_notification
from app.tickets import (
    add_ticket_reply,
    create_ticket,
    get_ticket,
    list_customer_tickets,
    update_ticket,
)


@unittest.skipUnless(os.getenv('PICHO_RUN_DB_INTEGRATION') == '1', 'requires dedicated PostgreSQL integration job')
class SupportTicketPersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tenant_a = str(uuid4())
        cls.tenant_b = str(uuid4())
        with psycopg.connect(
            host=os.getenv("PGHOST", "127.0.0.1"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "picho"),
            user=os.getenv("PGUSER", "picho"),
            password=os.getenv("PGPASSWORD", ""),
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "INSERT INTO picho_tenants (id,name,slug) VALUES (%s,%s,%s),(%s,%s,%s)",
                    (cls.tenant_a, "Ticket Test A", "ticket-test-" + cls.tenant_a[:8],
                     cls.tenant_b, "Ticket Test B", "ticket-test-" + cls.tenant_b[:8]),
                )

    @classmethod
    def tearDownClass(cls):
        with psycopg.connect(
            host=os.getenv("PGHOST", "127.0.0.1"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "picho"),
            user=os.getenv("PGUSER", "picho"),
            password=os.getenv("PGPASSWORD", ""),
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM picho_tenants WHERE id IN (%s,%s)",
                               (cls.tenant_a, cls.tenant_b))

    def test_ticket_persistence_visibility_and_tenant_isolation(self):
        ticket = create_ticket(
            self.tenant_a, "customer-a@example.test", "Website unavailable",
            "website", "high", "The homepage returns an error.",
        )
        ticket_id = ticket["id"]
        with psycopg.connect(
            host=os.getenv("PGHOST", "127.0.0.1"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "picho"),
            user=os.getenv("PGUSER", "picho"),
            password=os.getenv("PGPASSWORD", ""),
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT recipient_kind,event_type,recipient_email FROM picho_notification_outbox WHERE ticket_id=%s",
                    (ticket_id,),
                )
                initial_events = cursor.fetchall()
        self.assertEqual(len(initial_events), 1)
        self.assertEqual(initial_events[0][0], "support")
        self.assertEqual(initial_events[0][1], "ticket_created")

        self.assertIn(ticket_id, [row['id'] for row in list_customer_tickets(self.tenant_a)])
        self.assertEqual(list_customer_tickets(self.tenant_b), [])
        self.assertIsNone(get_ticket(UUID(ticket_id),
                                     tenant_id=self.tenant_b, include_internal=False))

        self.assertIsNone(add_ticket_reply(
            UUID(ticket_id), self.tenant_b,
            "customer-b@example.test", "customer", "Trying to access another tenant ticket.",
        ))

        add_ticket_reply(UUID(ticket_id), None,
                         "operator@example.test", "operator",
                         "Internal investigation note.", internal_note=True)
        customer_view = get_ticket(UUID(ticket_id),
                                   tenant_id=self.tenant_a, include_internal=False)
        admin_view = get_ticket(UUID(ticket_id), include_internal=True)
        self.assertEqual(len(customer_view["replies"]), 1)
        self.assertEqual(len(admin_view["replies"]), 2)
        self.assertFalse(any(reply["internal_note"] for reply in customer_view["replies"]))
        self.assertTrue(any(reply["internal_note"] for reply in admin_view["replies"]))
        with psycopg.connect(
            host=os.getenv("PGHOST", "127.0.0.1"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "picho"),
            user=os.getenv("PGUSER", "picho"),
            password=os.getenv("PGPASSWORD", ""),
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute("SELECT COUNT(*) FROM picho_notification_outbox WHERE ticket_id=%s", (ticket_id,))
                self.assertEqual(cursor.fetchone()[0], 1)  # private notes never notify

        add_ticket_reply(UUID(ticket_id), None,
                         "operator@example.test", "operator",
                         "We are investigating.", internal_note=False)
        self.assertEqual(get_ticket(UUID(ticket_id))["status"], "waiting_customer")
        with psycopg.connect(
            host=os.getenv("PGHOST", "127.0.0.1"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "picho"),
            user=os.getenv("PGUSER", "picho"),
            password=os.getenv("PGPASSWORD", ""),
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT recipient_kind,recipient_email,event_type FROM picho_notification_outbox WHERE ticket_id=%s ORDER BY created_at",
                    (ticket_id,),
                )
                events = cursor.fetchall()
        self.assertEqual(len(events), 2)
        self.assertEqual(events[1][0], "customer")
        self.assertEqual(events[1][1], "customer-a@example.test")
        self.assertEqual(events[1][2], "operator_replied")

        add_ticket_reply(UUID(ticket_id), self.tenant_a,
                         "customer-a@example.test", "customer", "Additional details.")
        self.assertEqual(get_ticket(UUID(ticket_id))["status"], "open")
        with psycopg.connect(
            host=os.getenv("PGHOST", "127.0.0.1"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "picho"),
            user=os.getenv("PGUSER", "picho"),
            password=os.getenv("PGPASSWORD", ""),
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT recipient_kind,event_type FROM picho_notification_outbox WHERE ticket_id=%s ORDER BY created_at",
                    (ticket_id,),
                )
                events = cursor.fetchall()
        self.assertEqual(len(events), 3)
        self.assertEqual(events[2][0], "support")
        self.assertEqual(events[2][1], "customer_replied")

        # Exercise PH-10.3.3 operator visibility and dead-letter requeue.
        with psycopg.connect(
            host=os.getenv("PGHOST", "127.0.0.1"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "picho"),
            user=os.getenv("PGUSER", "picho"),
            password=os.getenv("PGPASSWORD", ""),
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE picho_notification_outbox SET status='dead',attempts=8,last_error='smtp unavailable' WHERE ticket_id=%s",
                    (ticket_id,),
                )
                cursor.execute(
                    "SELECT id FROM picho_notification_outbox WHERE ticket_id=%s ORDER BY created_at LIMIT 1",
                    (ticket_id,),
                )
                dead_event_id = cursor.fetchone()[0]
        visible = list_notifications(status="dead", limit=100, offset=0)
        self.assertTrue(any(row["id"] == str(dead_event_id) for row in visible))
        self.assertTrue(all("payload" not in row for row in visible))
        self.assertGreaterEqual(notification_summary()["dead"], 1)
        retried = retry_dead_notification(dead_event_id)
        self.assertEqual(retried["status"], "pending")
        self.assertEqual(retried["attempts"], 0)
        self.assertIsNone(retry_dead_notification(dead_event_id))

        updated = update_ticket(UUID(ticket_id), status="in_progress",
                                priority="urgent", assigned_to="agent@example.test",
                                set_assigned_to=True)
        self.assertEqual(updated["status"], "in_progress")
        self.assertEqual(updated["priority"], "urgent")
        self.assertEqual(updated["assigned_to"], "agent@example.test")

    def test_closed_ticket_rejects_new_replies(self):
        ticket = create_ticket(
            self.tenant_a, "customer-a@example.test", "Account access issue",
            "account", "normal", "I cannot access my account.",
        )
        update_ticket(UUID(ticket["id"]), status="closed")
        with self.assertRaisesRegex(ValueError, "ticket_is_closed"):
            add_ticket_reply(UUID(ticket["id"]), self.tenant_a,
                             "customer-a@example.test", "customer", "Please reopen.")


if __name__ == "__main__":
    unittest.main()
