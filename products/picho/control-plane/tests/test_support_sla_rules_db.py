import os
import unittest
from uuid import uuid4

from app.support_sla_rules import list_sla_rule_audit, list_sla_rules, save_sla_rule, _connect


@unittest.skipUnless(os.getenv("PICHO_RUN_DB_INTEGRATION") == "1",
                     "PostgreSQL integration is enabled in the Picho CI job")
class SupportSlaRuleAdminDatabaseTests(unittest.TestCase):
    def test_create_update_and_audit_are_transactional(self):
        priority = "urgent"
        metric = "response"
        trigger = "before_deadline"
        threshold = 777
        level = 9
        created = save_sla_rule(priority, metric, trigger, threshold, level, True,
                                "sla-admin-integration@example.test")
        rule_id = created["id"]
        try:
            self.assertEqual(created["threshold_business_minutes"], threshold)
            self.assertTrue(created["enabled"])
            updated = save_sla_rule(priority, metric, trigger, threshold, level, False,
                                    "sla-admin-integration@example.test",
                                    rule_id=__import__("uuid").UUID(rule_id))
            self.assertFalse(updated["enabled"])
            self.assertTrue(any(rule["id"] == rule_id for rule in list_sla_rules()))
            events = list_sla_rule_audit(__import__("uuid").UUID(rule_id), limit=10)
            self.assertEqual([event["action"] for event in events], ["disabled", "created"])
            self.assertEqual(events[0]["previous_values"]["enabled"], True)
            self.assertEqual(events[0]["new_values"]["enabled"], False)
        finally:
            with _connect() as connection:
                with connection.cursor() as cursor:
                    cursor.execute("DELETE FROM picho_support_sla_rule_audit_events WHERE rule_id=%s",
                                   (rule_id,))
                    cursor.execute("DELETE FROM picho_support_sla_escalation_rules WHERE id=%s",
                                   (rule_id,))


if __name__ == "__main__":
    unittest.main()
