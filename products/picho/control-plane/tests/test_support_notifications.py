import os
import unittest
from unittest.mock import patch

from app.support_notifications import _message, delivery_configured


class SupportNotificationMessageTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {
            "PICHO_PUBLIC_BASE_URL": "https://hosting.example.test",
            "PICHO_SUPPORT_EMAIL": "support@example.test",
            "PICHO_EMAIL_SMTP_HOST": "smtp.example.test",
            "PICHO_EMAIL_FROM": "no-reply@example.test",
        })
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def test_new_ticket_routes_to_support_without_message_body(self):
        recipient, subject, body = _message({
            "ticket_id": "ticket-123",
            "recipient_kind": "support",
            "recipient_email": None,
            "event_type": "ticket_created",
            "payload": {"subject": "Site unavailable", "body": "secret customer text"},
        })
        self.assertEqual(recipient, "support@example.test")
        self.assertIn("new Picho support ticket", subject)
        self.assertIn("ticket-123", body)
        self.assertIn("Site unavailable", body)
        self.assertNotIn("secret customer text", body)

    def test_public_operator_reply_routes_to_ticket_customer(self):
        recipient, subject, body = _message({
            "ticket_id": "ticket-456",
            "recipient_kind": "customer",
            "recipient_email": "customer@example.test",
            "event_type": "operator_replied",
            "payload": {"subject": "Billing question"},
        })
        self.assertEqual(recipient, "customer@example.test")
        self.assertIn("replied", subject)
        self.assertIn("https://hosting.example.test/", body)

    def test_support_recipient_must_be_configured(self):
        with patch.dict(os.environ, {"PICHO_SUPPORT_EMAIL": ""}):
            with self.assertRaisesRegex(RuntimeError, "recipient_not_configured"):
                _message({
                    "ticket_id": "ticket-789",
                    "recipient_kind": "support",
                    "recipient_email": None,
                    "event_type": "customer_replied",
                    "payload": {"subject": "Need help"},
                })

    def test_worker_waits_until_complete_delivery_configuration_exists(self):
        self.assertTrue(delivery_configured())
        with patch.dict(os.environ, {"PICHO_EMAIL_SMTP_HOST": ""}):
            self.assertFalse(delivery_configured())

    def test_public_base_url_must_be_configured(self):
        with patch.dict(os.environ, {"PICHO_PUBLIC_BASE_URL": ""}):
            with self.assertRaisesRegex(RuntimeError, "public_url_not_configured"):
                _message({
                    "ticket_id": "ticket-789",
                    "recipient_kind": "customer",
                    "recipient_email": "customer@example.test",
                    "event_type": "operator_replied",
                    "payload": {"subject": "Need help"},
                })


if __name__ == "__main__":
    unittest.main()
