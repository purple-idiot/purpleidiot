import os, unittest
from unittest.mock import patch
from uuid import uuid4
from fastapi.testclient import TestClient
from app.auth import issue_access_token
from app.main import app
from app.mail_dns import dkim_txt_matches

SECRET="test-only-secret-with-at-least-32-bytes"

class MailDnsBoundaryTests(unittest.TestCase):
    def setUp(self):
        self.env=patch.dict(os.environ,{"PICHO_AUTH_SECRET":SECRET,
            "PICHO_BOOTSTRAP_EMAIL":"operator@example.test",
            "PICHO_BOOTSTRAP_PASSWORD":"test-only-password"})
        self.env.start()
        self.client=TestClient(app)
        self.headers={"Authorization":"Bearer "+issue_access_token(
            "mail-owner@example.test","customer",SECRET,tenant_id=str(uuid4()))}

    def tearDown(self):
        self.client.close()
        self.env.stop()

    def test_dkim_dns_must_publish_the_generated_public_key(self):
        expected="MIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8A"
        self.assertTrue(dkim_txt_matches('v=DKIM1; k=rsa; p='+expected,expected))
        self.assertTrue(dkim_txt_matches('"v=DKIM1; p='+expected+'"',expected))
        self.assertFalse(dkim_txt_matches('v=DKIM1; p=DIFFERENT',expected))
        self.assertFalse(dkim_txt_matches('v=DKIM1; p=',expected))

    def test_mail_dns_challenge_requires_authentication(self):
        response=self.client.post("/api/v1/customer/mail/domains/"+str(uuid4())+"/dns/challenge")
        self.assertEqual(response.status_code,401)

    def test_dkim_generation_fails_closed_without_encryption_key(self):
        with patch.dict(os.environ,{"PICHO_MAIL_DKIM_ENCRYPTION_KEY":""}):
            response=self.client.post("/api/v1/customer/mail/domains/"+str(uuid4())+"/dkim",headers=self.headers)
        self.assertEqual(response.status_code,503)
        self.assertEqual(response.json()["detail"],"mail_dkim_encryption_key_not_configured")

    def test_dns_status_requires_customer_role(self):
        operator={"Authorization":"Bearer "+issue_access_token("operator@example.test","operator",SECRET)}
        response=self.client.get("/api/v1/customer/mail/domains/"+str(uuid4())+"/dns/status",headers=operator)
        self.assertEqual(response.status_code,403)

if __name__=="__main__":
    unittest.main()
