import unittest
from datetime import datetime, timezone

from idiot.eda import (
    HostAuthenticatedRemoteRunnerIdentity,
    RemoteRunnerDeployment,
    RemoteRunnerTrustPolicy,
    authorize_remote_runner,
)


NOW = datetime(2026, 12, 9, 12, 0, tzinfo=timezone.utc)
ISSUED = "2026-12-09T11:00:00Z"
EXPIRES = "2026-12-09T13:00:00Z"


def make_deployment(**kwargs):
    values = {
        "deployment_id": "vizag-prod",
        "endpoint_origin": "https://runner.example.com",
        "allowed_runner_ids": ("runner-a", "runner-b"),
        "enabled": True,
    }
    values.update(kwargs)
    return RemoteRunnerDeployment(**values)


def make_policy(**kwargs):
    values = {
        "policy_id": "production-policy",
        "audience": "ueif-remote-runner",
        "allowed_issuers": ("https://identity.example.com",),
        "deployments": (make_deployment(),),
        "required_scopes": ("eda.submit", "eda.status"),
    }
    values.update(kwargs)
    return RemoteRunnerTrustPolicy(**values)


def make_identity(**kwargs):
    values = {
        "issuer": "https://identity.example.com",
        "subject": "service:eda-runner",
        "audience": "ueif-remote-runner",
        "deployment_id": "vizag-prod",
        "runner_id": "runner-a",
        "scopes": ("eda.submit", "eda.status", "eda.cancel"),
        "issued_at": ISSUED,
        "expires_at": EXPIRES,
    }
    values.update(kwargs)
    return HostAuthenticatedRemoteRunnerIdentity(**values)


class RemoteRunnerContractTests(unittest.TestCase):
    def test_valid_identity_authorizes_only_configured_endpoint(self):
        policy = make_policy()
        authorization = authorize_remote_runner(policy, make_identity(), NOW)
        self.assertEqual(authorization.endpoint_origin, "https://runner.example.com")
        self.assertEqual(authorization.deployment_id, "vizag-prod")
        self.assertEqual(authorization.runner_id, "runner-a")
        self.assertEqual(authorization.authorized_scopes, (
            "eda.cancel", "eda.status", "eda.submit"
        ))
        self.assertEqual(authorization.policy_digest, policy.digest())

    def test_remote_deployment_defaults_to_disabled_and_empty_scope_policy_is_valid(self):
        deployment = RemoteRunnerDeployment(
            "vizag-prod", "https://runner.example.com", ("runner-a",)
        )
        policy = make_policy(deployments=(deployment,), required_scopes=())
        self.assertFalse(deployment.enabled)
        self.assertEqual(policy.required_scopes, ())
        with self.assertRaisesRegex(PermissionError, "disabled"):
            authorize_remote_runner(policy, make_identity(), NOW)

    def test_remote_deployment_is_disabled_by_default(self):
        deployment = make_deployment(enabled=False)
        policy = make_policy(deployments=(deployment,))
        with self.assertRaisesRegex(PermissionError, "disabled"):
            authorize_remote_runner(policy, make_identity(), NOW)

    def test_unknown_issuer_audience_deployment_and_runner_fail_closed(self):
        cases = (
            (make_identity(issuer="https://attacker.example"), "issuer"),
            (make_identity(audience="other-service"), "audience"),
            (make_identity(deployment_id="unknown"), "deployment"),
            (make_identity(runner_id="unlisted-runner"), "runner ID"),
        )
        for identity, message in cases:
            with self.subTest(message=message):
                with self.assertRaisesRegex(PermissionError, message):
                    authorize_remote_runner(make_policy(), identity, NOW)

    def test_missing_scope_and_invalid_identity_lifetime_fail_closed(self):
        with self.assertRaisesRegex(PermissionError, "lacks required scopes"):
            authorize_remote_runner(
                make_policy(), make_identity(scopes=("eda.submit",)), NOW
            )
        with self.assertRaisesRegex(PermissionError, "expired"):
            authorize_remote_runner(
                make_policy(), make_identity(expires_at="2026-12-09T11:59:59Z"), NOW
            )
        with self.assertRaisesRegex(PermissionError, "not yet valid"):
            authorize_remote_runner(
                make_policy(), make_identity(issued_at="2026-12-09T12:00:01Z"), NOW
            )

    def test_policy_rejects_unsafe_endpoint_origins(self):
        unsafe = (
            "http://runner.example.com",
            "https://user:password@runner.example.com",
            "https://runner.example.com/path",
            "https://runner.example.com?token=secret",
            "https://runner.example.com#fragment",
            "https://runner.example.com:443",
            "https://runner.example.com.",
        )
        for endpoint in unsafe:
            with self.subTest(endpoint=endpoint):
                with self.assertRaises(ValueError):
                    make_deployment(endpoint_origin=endpoint)

    def test_policy_rejects_duplicate_and_empty_allowlists(self):
        with self.assertRaisesRegex(ValueError, "duplicates"):
            make_deployment(allowed_runner_ids=("runner-a", "runner-a"))
        with self.assertRaisesRegex(ValueError, "non-empty"):
            make_deployment(allowed_runner_ids=())
        with self.assertRaisesRegex(ValueError, "unique"):
            make_policy(deployments=(make_deployment(), make_deployment()))

    def test_identity_timestamps_must_be_utc_and_ordered(self):
        with self.assertRaisesRegex(ValueError, "UTC"):
            make_identity(issued_at="2026-12-09T11:00:00+05:30")
        with self.assertRaisesRegex(ValueError, "later"):
            make_identity(issued_at=EXPIRES, expires_at=ISSUED)

    def test_policy_and_identity_are_immutable_and_serializable(self):
        policy = make_policy()
        identity = make_identity()
        self.assertEqual(len(policy.digest()), 64)
        self.assertEqual(policy.as_dict()["deployments"][0]["endpoint_origin"],
                         "https://runner.example.com")
        self.assertEqual(identity.as_dict()["runner_id"], "runner-a")
        with self.assertRaises(AttributeError):
            policy.policy_id = "changed"
        with self.assertRaises(AttributeError):
            identity.runner_id = "changed"

    def test_bad_types_and_untrusted_values_are_rejected(self):
        with self.assertRaises(TypeError):
            authorize_remote_runner({}, make_identity(), NOW)
        with self.assertRaises(TypeError):
            authorize_remote_runner(make_policy(), {"runner_id": "runner-a"}, NOW)
        with self.assertRaises(ValueError):
            authorize_remote_runner(make_policy(), make_identity(), "2026-12-09")


if __name__ == "__main__":
    unittest.main()
