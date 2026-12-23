"""PostgreSQL integration coverage for Picho Mail mailbox records."""
import os
import unittest
from uuid import uuid4
from fastapi.testclient import TestClient
from app.auth import issue_access_token
from app.mail_admin import connect
from app.main import app

@unittest.skipUnless(os.getenv("PICHO_RUN_DB_INTEGRATION") == "1",
                     "PostgreSQL integration is enabled in the Picho CI job")
class MailboxDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tenant = uuid4()
        self.slug = "mail-" + self.tenant.hex[:12]
        with connect() as db:
            with db.cursor() as c:
                c.execute("INSERT INTO picho_tenants(id,name,slug) VALUES(%s,%s,%s)",
                          (self.tenant,"Mail integration workspace",self.slug))
        secret = os.getenv("PICHO_AUTH_SECRET","test-only-secret-with-at-least-32-bytes")
        token = issue_access_token("mail-owner@example.test","customer",secret,tenant_id=str(self.tenant))
        self.client = TestClient(app)
        self.headers = {"Authorization":"Bearer "+token}

    def tearDown(self):
        self.client.close()
        with connect() as db:
            with db.cursor() as c:
                c.execute("DELETE FROM picho_tenants WHERE id=%s",(self.tenant,))

    def test_domain_mailbox_alias_lifecycle_and_tenant_isolation(self):
        domain = self.client.post("/api/v1/customer/mail/domains",headers=self.headers,
            json={"domain_name":"example-"+self.tenant.hex[:8]+".test"})
        self.assertEqual(domain.status_code,201,domain.text)
        domain_id = domain.json()["id"]
        # PH-MAIL-04 will replace this controlled fixture transition with DNS verification.
        with connect() as db:
            with db.cursor() as c:
                c.execute("UPDATE picho_mail_domains SET status='verified' WHERE id=%s",(domain_id,))
        created = self.client.post(f"/api/v1/customer/mail/domains/{domain_id}/mailboxes",
            headers=self.headers,json={"local_part":"info","password":"correct-horse-battery-staple","quota_bytes":10485760})
        self.assertEqual(created.status_code,201,created.text)
        mailbox = created.json()
        self.assertEqual(mailbox["status"],"provisioning")
        with connect() as db:
            with db.cursor() as c:
                c.execute("SELECT action,status,payload FROM picho_mail_provisioning_jobs WHERE resource_id=%s",(mailbox["id"],))
                job=c.fetchone()
                self.assertEqual(job["action"],"mailbox_create")
                self.assertEqual(job["status"],"pending")
                self.assertEqual(job["payload"]["email"],"info@example-"+self.tenant.hex[:8]+".test")
                self.assertTrue(job["payload"]["password_hash"].startswith("pbkdf2_sha256$"))
        self.assertNotIn("password_hash",mailbox)
        self.assertEqual(mailbox["local_part"],"info")
        with connect() as db:
            with db.cursor() as c:
                c.execute("SELECT password_hash FROM picho_mailboxes WHERE id=%s",(mailbox["id"],))
                stored = c.fetchone()["password_hash"]
                self.assertNotEqual(stored,"correct-horse-battery-staple")
                self.assertTrue(stored.startswith("pbkdf2_sha256$"))
        listed = self.client.get("/api/v1/customer/mail/mailboxes",headers=self.headers)
        self.assertEqual(listed.status_code,200)
        self.assertEqual([x["id"] for x in listed.json()],[mailbox["id"]])
        alias = self.client.post(f"/api/v1/customer/mail/domains/{domain_id}/aliases",
            headers=self.headers,json={"local_part":"sales","destination":"info@example.test"})
        self.assertEqual(alias.status_code,201,alias.text)
        self.assertEqual(self.client.get("/api/v1/customer/mail/aliases",headers=self.headers).json()[0]["local_part"],"sales")
        other = uuid4()
        other_token = issue_access_token("other@example.test","customer",
            os.getenv("PICHO_AUTH_SECRET","test-only-secret-with-at-least-32-bytes"),tenant_id=str(other))
        hidden = self.client.get("/api/v1/customer/mail/mailboxes",
            headers={"Authorization":"Bearer "+other_token})
        self.assertEqual(hidden.status_code,200)
        self.assertEqual(hidden.json(),[])

if __name__ == "__main__":
    unittest.main()
