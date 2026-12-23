"""Real PostgreSQL persistence and tenant-boundary tests for PH-10.3.1."""
import os
import unittest
from uuid import uuid4

import psycopg

from app.tickets import (
    add_ticket_reply,
    create_ticket,
    get_ticket,
    list_customer_tickets,
    update_ticket,
)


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

        self.assertEqual(len(list_customer_tickets(self.tenant_a)), 1)
        self.assertEqual(list_customer_tickets(self.tenant_b), [])
        self.assertIsNone(get_ticket(__import__("uuid").UUID(ticket_id),
                                     tenant_id=self.tenant_b, include_internal=False))

        self.assertIsNone(add_ticket_reply(
            __import__("uuid").UUID(ticket_id), self.tenant_b,
            "customer-b@example.test", "customer", "Trying to access another tenant ticket.",
        ))

        add_ticket_reply(__import__("uuid").UUID(ticket_id), None,
                         "operator@example.test", "operator",
                         "Internal investigation note.", internal_note=True)
        customer_view = get_ticket(__import__("uuid").UUID(ticket_id),
                                   tenant_id=self.tenant_a, include_internal=False)
        admin_view = get_ticket(__import__("uuid").UUID(ticket_id), include_internal=True)
        self.assertEqual(len(customer_view["replies"]), 1)
        self.assertEqual(len(admin_view["replies"]), 2)
        self.assertFalse(any(reply["internal_note"] for reply in customer_view["replies"]))
        self.assertTrue(any(reply["internal_note"] for reply in admin_view["replies"]))

        add_ticket_reply(__import__("uuid").UUID(ticket_id), None,
                         "operator@example.test", "operator",
                         "We are investigating.", internal_note=False)
        self.assertEqual(get_ticket(__import__("uuid").UUID(ticket_id))["status"], "waiting_customer")

        add_ticket_reply(__import__("uuid").UUID(ticket_id), self.tenant_a,
                         "customer-a@example.test", "customer", "Additional details.")
        self.assertEqual(get_ticket(__import__("uuid").UUID(ticket_id))["status"], "open")

        updated = update_ticket(__import__("uuid").UUID(ticket_id), status="in_progress",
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
        from uuid import UUID
        update_ticket(UUID(ticket["id"]), status="closed")
        with self.assertRaisesRegex(ValueError, "ticket_is_closed"):
            add_ticket_reply(UUID(ticket["id"]), self.tenant_a,
                             "customer-a@example.test", "customer", "Please reopen.")


if __name__ == "__main__":
    unittest.main()
