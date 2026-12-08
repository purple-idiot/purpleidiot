import unittest

from idiot.eda import (
    AdapterRegistry, ArtifactRef, DesignRef, EDARequest, EDAService,
    MemoryJobStore, ToolCapabilities,
)
from idiot.ai.agents import ToolRegistry
from idiot.ai.engineering import (
    EngineeringActionRegistry, EngineeringOperationPolicy,
)


SHA = "c" * 64
OPTIONS_SCHEMA = {
    "type": "object",
    "properties": {"strict": {"type": "boolean"}},
    "required": ["strict"],
    "additionalProperties": False,
}


class FakeAdapter:
    def __init__(self, adapter_id="adapter.test"):
        self._capabilities = ToolCapabilities(
            adapter_id, "1.0", "Test EDA", "1.0",
            ("drc",), ("application/json",), ("text/plain",),
        )
        self.submissions = []

    @property
    def capabilities(self):
        return self._capabilities

    def validate(self, request):
        return None

    def submit(self, request):
        self.submissions.append(request)
        return "provider-job-1"

    def status(self, job_id):
        return "queued"

    def cancel(self, job_id):
        return True


def make_request(
    domain="tacto.electronics",
    location="workspace://source-1",
    media_type="application/json",
    options=None,
):
    artifact = ArtifactRef(
        "input-1", "input", media_type, location, SHA, 20
    )
    return EDARequest(
        "request-1", "project-1",
        DesignRef(domain, "design-1", "revision-1"),
        "drc", (artifact,),
        options={"strict": True} if options is None else options,
    )


def make_gateway(approval_required=True):
    adapter = FakeAdapter()
    adapters = AdapterRegistry()
    adapters.register(adapter)
    gateway = EngineeringActionRegistry(
        adapters, clock=lambda: "2026-12-08T10:00:00+00:00",
        approval_authorizer=lambda proposal, actor: actor in ("reviewer", "engineer@example.test"),
    )
    gateway.register_policy(EngineeringOperationPolicy(
        "adapter.test", "drc", OPTIONS_SCHEMA,
        allowed_domains=("tacto.electronics", "quenting.ic"),
        accepted_input_media_types=("application/json",),
        allowed_location_schemes=("workspace", "artifact"),
        max_input_artifacts=2,
        approval_required=approval_required,
    ))
    service = EDAService(adapters, MemoryJobStore())
    return adapter, adapters, gateway, service


class EngineeringActionRegistryTests(unittest.TestCase):
    def test_proposal_is_validated_but_not_executed(self):
        adapter, _, gateway, service = make_gateway()
        proposal = gateway.propose(make_request(), "adapter.test", "proposal-1")
        self.assertEqual(proposal.state, "pending_approval")
        self.assertEqual(adapter.submissions, [])
        self.assertEqual(proposal.request_digest, proposal.request.digest())

    def test_ai_tool_can_only_create_a_validated_proposal(self):
        adapter, _, gateway, _ = make_gateway()
        request_schema = {
            "type": "object",
            "properties": {"design": {"type": "string", "minLength": 1}},
            "required": ["design"],
            "additionalProperties": False,
        }
        tool = gateway.as_ai_tool(
            request_schema, request_decoder=lambda payload: make_request()
        )
        tools = ToolRegistry()
        tools.register(tool)
        result = tools.get("ueif.propose_engineering_action").invoke({
            "adapter_id": "adapter.test",
            "proposal_id": "ai-proposal-1",
            "request": {"design": "board-1"},
        })
        self.assertEqual(result["state"], "pending_approval")
        self.assertEqual(adapter.submissions, [])

    def test_ai_tool_requires_a_closed_request_schema(self):
        _, _, gateway, _ = make_gateway()
        with self.assertRaisesRegex(ValueError, "closed JSON object"):
            gateway.as_ai_tool(
                {"type": "object"}, request_decoder=lambda payload: make_request()
            )
    def test_execution_requires_explicit_approval(self):
        adapter, _, gateway, service = make_gateway()
        gateway.propose(make_request(), "adapter.test", "proposal-1")
        with self.assertRaisesRegex(ValueError, "approved"):
            gateway.execute("proposal-1", "job-1", service)
        self.assertEqual(adapter.submissions, [])

    def test_approved_proposal_dispatches_only_through_ueif_service(self):
        adapter, _, gateway, service = make_gateway()
        gateway.propose(make_request(), "adapter.test", "proposal-1")
        approved = gateway.approve("proposal-1", "engineer@example.test")
        self.assertEqual(approved.state, "approved")
        job = gateway.execute("proposal-1", "job-1", service)
        self.assertEqual(job.state, "queued")
        self.assertEqual(job.provider_job_id, "provider-job-1")
        self.assertEqual(gateway.get("proposal-1").state, "submitted")
        self.assertEqual(len(adapter.submissions), 1)

    def test_submitted_proposal_execution_is_idempotent(self):
        adapter, _, gateway, service = make_gateway()
        gateway.propose(make_request(), "adapter.test", "proposal-1")
        gateway.approve("proposal-1", "reviewer")
        first = gateway.execute("proposal-1", "job-1", service)
        second = gateway.execute("proposal-1", "job-2", service)
        self.assertEqual(first, second)
        self.assertEqual(len(adapter.submissions), 1)

    def test_low_risk_host_policy_can_skip_approval(self):
        _, _, gateway, service = make_gateway(approval_required=False)
        proposal = gateway.propose(make_request(), "adapter.test", "proposal-1")
        self.assertEqual(proposal.state, "approved")
        self.assertEqual(gateway.execute("proposal-1", "job-1", service).state, "queued")

    def test_options_schema_rejects_unknown_or_missing_fields(self):
        _, _, gateway, _ = make_gateway()
        for options in (
            {"strict": True, "shell": "rm -rf"},
            {},
            {"strict": "yes"},
        ):
            with self.subTest(options=options):
                with self.assertRaises(Exception):
                    gateway.propose(
                        make_request(options=options), "adapter.test",
                        "proposal-" + str(len(gateway._proposals)),
                    )

    def test_untrusted_domains_and_locations_are_rejected(self):
        _, _, gateway, _ = make_gateway()
        with self.assertRaisesRegex(ValueError, "domain"):
            gateway.propose(
                make_request(domain="unknown.domain"), "adapter.test", "bad-domain"
            )
        with self.assertRaisesRegex(ValueError, "location scheme"):
            gateway.propose(
                make_request(location="file:///etc/passwd"),
                "adapter.test", "bad-location",
            )
        with self.assertRaisesRegex(ValueError, "location scheme"):
            gateway.propose(
                make_request(location="https://example.test/design"),
                "adapter.test", "remote-url",
            )

    def test_input_media_type_and_artifact_count_are_bounded(self):
        _, _, gateway, _ = make_gateway()
        with self.assertRaisesRegex(ValueError, "media type"):
            gateway.propose(
                make_request(media_type="application/octet-stream"),
                "adapter.test", "bad-media",
            )
        request = make_request()
        extra = ArtifactRef(
            "input-2", "input", "application/json", "artifact://source-2", SHA, 10
        )
        third = ArtifactRef(
            "input-3", "input", "application/json", "artifact://source-3", SHA, 10
        )
        too_many = EDARequest(
            "request-many", "project-1", request.design_ref, "drc",
            (request.input_artifacts[0], extra, third), options={"strict": True},
        )
        with self.assertRaisesRegex(ValueError, "artifact limit"):
            gateway.propose(too_many, "adapter.test", "too-many")

    def test_unknown_adapter_operation_policy_fails_closed(self):
        _, _, gateway, _ = make_gateway()
        with self.assertRaisesRegex(ValueError, "no trusted policy"):
            gateway.propose(make_request(), "adapter.missing", "missing-policy")

    def test_service_must_use_the_exact_trusted_adapter_registry(self):
        _, _, gateway, _ = make_gateway()
        gateway.propose(make_request(), "adapter.test", "proposal-1")
        gateway.approve("proposal-1", "reviewer")
        other_registry = AdapterRegistry()
        other_registry.register(FakeAdapter("adapter.test"))
        other_service = EDAService(other_registry, MemoryJobStore())
        with self.assertRaisesRegex(ValueError, "exact adapter registry"):
            gateway.execute("proposal-1", "job-1", other_service)

    def test_reviewer_must_be_authorized_by_trusted_host(self):
        adapter = FakeAdapter()
        adapters = AdapterRegistry()
        adapters.register(adapter)
        gateway = EngineeringActionRegistry(adapters)
        gateway.register_policy(EngineeringOperationPolicy(
            "adapter.test", "drc", OPTIONS_SCHEMA,
            allowed_domains=("tacto.electronics",),
            accepted_input_media_types=("application/json",),
        ))
        gateway.propose(make_request(), "adapter.test", "proposal-1")
        with self.assertRaisesRegex(PermissionError, "not authorized"):
            gateway.approve("proposal-1", "self-asserted-reviewer")

    def test_approval_and_rejection_are_terminal_for_proposal(self):
        _, _, gateway, service = make_gateway()
        gateway.propose(make_request(), "adapter.test", "proposal-1")
        gateway.reject("proposal-1", "reviewer")
        with self.assertRaisesRegex(ValueError, "pending proposals"):
            gateway.approve("proposal-1", "reviewer")
        with self.assertRaisesRegex(ValueError, "approved"):
            gateway.execute("proposal-1", "job-1", service)

    def test_policy_requires_registered_capability(self):
        adapter = FakeAdapter()
        adapters = AdapterRegistry()
        adapters.register(adapter)
        gateway = EngineeringActionRegistry(adapters)
        with self.assertRaisesRegex(ValueError, "does not declare"):
            gateway.register_policy(EngineeringOperationPolicy(
                "adapter.test", "simulate", OPTIONS_SCHEMA,
                allowed_domains=("tacto.electronics",),
            ))

    def test_request_digest_is_rechecked_before_execution(self):
        adapter, _, gateway, service = make_gateway()
        proposal = gateway.propose(make_request(), "adapter.test", "proposal-1")
        gateway.approve("proposal-1", "reviewer")
        proposal.request.options["strict"] = False
        with self.assertRaisesRegex(ValueError, "request changed"):
            gateway.execute("proposal-1", "job-1", service)
        self.assertEqual(adapter.submissions, [])

    def test_policy_digest_is_rechecked_before_execution(self):
        _, _, gateway, service = make_gateway()
        gateway.propose(make_request(), "adapter.test", "proposal-1")
        gateway.approve("proposal-1", "reviewer")
        # Simulate accidental host-side mutation of a nested policy schema.
        gateway._policies[("adapter.test", "drc")].options_schema["properties"]["strict"] = {
            "type": "string"
        }
        with self.assertRaisesRegex(ValueError, "policy changed"):
            gateway.execute("proposal-1", "job-1", service)


if __name__ == "__main__":
    unittest.main()
