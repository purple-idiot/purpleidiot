import hashlib, hmac, json, os, unittest
from unittest.mock import patch
from app.mail_provisioning import ACTIONS, adapter_request

class MailProvisionerAdapterTests(unittest.TestCase):
    def test_every_lifecycle_action_has_an_explicit_adapter_route(self):
        self.assertEqual(set(ACTIONS), {
            "mailbox_create","mailbox_password_change","mailbox_quota_change",
            "mailbox_suspend","mailbox_reactivate","mailbox_delete","alias_create","domain_dkim_configure"})

    def test_adapter_fails_closed_when_not_configured(self):
        with patch.dict(os.environ, {"PICHO_MAIL_PROVISIONER_URL":"","PICHO_MAIL_PROVISIONER_TOKEN":""}):
            with self.assertRaisesRegex(RuntimeError,"mail_provisioner_not_configured"):
                adapter_request({"action":"mailbox_create","resource_id":"00000000-0000-0000-0000-000000000001",
                    "payload":{},"idempotency_key":"mail-test"})

    def test_adapter_sends_idempotency_and_hmac_headers(self):
        import app.mail_provisioning as module
        class Response:
            status=202
            def __enter__(self): return self
            def __exit__(self,*args): return False
            def read(self,n): return b"accepted"
        captured={}
        def fake_open(request,timeout):
            captured["url"]=request.full_url
            captured["headers"]={k.lower():v for k,v in request.header_items()}
            captured["body"]=request.data
            captured["timeout"]=timeout
            return Response()
        job={"action":"mailbox_create","resource_id":"00000000-0000-0000-0000-000000000001",
             "payload":{"email":"info@example.test","quota_bytes":10485760},
             "idempotency_key":"mail-test-1"}
        with patch.dict(os.environ,{"PICHO_MAIL_PROVISIONER_URL":"https://mail-adapter.example.test",
                                    "PICHO_MAIL_PROVISIONER_TOKEN":"unit-test-secret"}):
            with patch.object(module.urllib.request,"urlopen",side_effect=fake_open):
                adapter_request(job)
        self.assertEqual(captured["url"],"https://mail-adapter.example.test/v1/mailboxes")
        self.assertEqual(captured["headers"]["idempotency-key"],"mail-test-1")
        self.assertEqual(captured["timeout"],15)
        timestamp=captured["headers"]["x-picho-timestamp"]
        expected=hmac.new(b"unit-test-secret",timestamp.encode()+b"."+captured["body"],hashlib.sha256).hexdigest()
        self.assertEqual(captured["headers"]["x-picho-signature"],expected)
        self.assertEqual(json.loads(captured["body"]),job["payload"])

if __name__=="__main__":
    unittest.main()
