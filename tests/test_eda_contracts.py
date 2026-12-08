import math
import pytest

from idiot.eda import (
    ArtifactRef,
    DesignRef,
    EDARequest,
    EDAResult,
    PayloadRef,
    ProjectManifest,
    ToolCapabilities,
    UEIF_PROJECT_FORMAT,
)


SHA = "a" * 64


def make_design():
    return DesignRef("tacto.electronics", "controller-1", "rev-2")


def make_input():
    return ArtifactRef("source-1", "input", "application/json", "workspace://source", SHA, 128)


def test_project_manifest_round_trip_and_stable_digest():
    manifest = ProjectManifest(
        "project-1",
        "Controller board",
        make_design(),
        PayloadRef("domain-native", "workspace://controller/source"),
        (make_input(),),
        {"owner": "engineering", "tags": ["pcb", "prototype"]},
    )
    restored = ProjectManifest.from_dict(manifest.as_dict())
    assert restored == manifest
    assert restored.digest() == manifest.digest()
    assert manifest.as_dict()["format"] == UEIF_PROJECT_FORMAT
    assert manifest.as_dict()["domain"] == "tacto.electronics"


def test_project_manifest_rejects_domain_mismatch_and_unknown_version():
    data = ProjectManifest(
        "project-1", "Board", make_design(),
        PayloadRef("domain-native", "workspace://source")
    ).as_dict()
    data["domain"] = "quenting.quantum"
    with pytest.raises(ValueError, match="domain"):
        ProjectManifest.from_dict(data)
    data["domain"] = "tacto.electronics"
    data["schema_version"] = "2.0"
    with pytest.raises(ValueError, match="schema"):
        ProjectManifest.from_dict(data)


def test_artifact_digest_role_and_size_validation():
    with pytest.raises(ValueError, match="SHA-256"):
        ArtifactRef("a", "input", "text/plain", "file://a", "bad")
    with pytest.raises(ValueError, match="role"):
        ArtifactRef("a", "source", "text/plain", "file://a", SHA)
    with pytest.raises(ValueError, match="size_bytes"):
        ArtifactRef("a", "input", "text/plain", "file://a", SHA, -1)
    with pytest.raises(ValueError, match="size_bytes"):
        ArtifactRef("a", "input", "text/plain", "file://a", SHA, True)


def test_project_rejects_duplicate_artifact_ids():
    artifact = make_input()
    with pytest.raises(ValueError, match="unique"):
        ProjectManifest(
            "project-1", "Board", make_design(),
            PayloadRef("domain-native", "workspace://source"),
            (artifact, artifact),
        )


def test_capabilities_require_unique_operations_and_are_deterministic():
    capabilities = ToolCapabilities(
        "adapter.local", "1.0", "Example EDA", "2026.1",
        ("drc", "export"), ("application/json",), ("application/gds",),
        {"max_jobs": 2}, {"provider_claim": True},
    )
    assert capabilities.digest() == capabilities.digest()
    with pytest.raises(ValueError, match="duplicates"):
        ToolCapabilities("a", "1", "tool", "1", ("drc", "drc"))
    with pytest.raises(TypeError, match="sequence"):
        ToolCapabilities("a", "1", "tool", "1", "drc")


def test_request_is_immutable_envelope_with_canonical_digest():
    request = EDARequest(
        "request-1", "project-1", make_design(), "drc",
        (make_input(),), {"strict": True}, "idem-1",
    )
    assert len(request.digest()) == 64
    assert request.as_dict()["operation"] == "drc"
    with pytest.raises(ValueError, match="input-role"):
        EDARequest(
            "request-2", "project-1", make_design(), "drc",
            (ArtifactRef("report", "report", "text/plain", "file://r", SHA),),
        )


def test_result_binds_request_and_requires_failure_code():
    request = EDARequest("request-1", "project-1", make_design(), "drc")
    result = EDAResult(
        request.digest(), "adapter.local", "1.0", "Example EDA", "2026.1",
        "succeeded", "DRC completed",
        (ArtifactRef("report-1", "report", "text/plain", "file://report", SHA),),
    )
    assert len(result.digest()) == 64
    assert result.as_dict()["request_digest"] == request.digest()
    with pytest.raises(ValueError, match="error_code"):
        EDAResult(
            request.digest(), "adapter.local", "1.0", "Example EDA", "2026.1",
            "failed", "Provider failed",
        )


def test_contract_metadata_rejects_non_json_and_non_finite_values():
    with pytest.raises(ValueError, match="finite JSON"):
        ProjectManifest(
            "project-1", "Board", make_design(),
            PayloadRef("domain-native", "workspace://source"),
            metadata={"bad": math.nan},
        )
    with pytest.raises(ValueError, match="finite JSON"):
        EDARequest("r", "p", make_design(), "export", options={"bad": float("inf")})
