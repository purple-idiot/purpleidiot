"""Cross-domain Q4 acceptance regression for independent TACTO and Quenting projects.

All provider outcomes in this suite are host-reported synthetic fixtures. The
suite exercises shared contracts and domain bridges; it never invokes EDA tools.
"""
import hashlib
import unittest

from idiot.eda import (
    ArtifactRef,
    EvidenceToolVersion,
    FailureTriageCase,
    FailureTriageWorkspace,
    NormalizedFinding,
    PayloadRef,
    ReviewDecisionLedger,
    ReviewDecisionRecord,
    RevisionNodeRef,
    VerificationBaseline,
    VerificationCheckRef,
    VerificationExecutionRecord,
    VerificationInputRequirement,
    VerificationMeasurement,
    VerificationPlan,
    VerificationResultSet,
    VerificationReviewGate,
    VerificationTestProfile,
    VerificationWorkflowDAG,
    WorkflowExecutionState,
    WorkflowStep,
    build_evidence_bundle,
    compare_verification_results,
    evaluate_verification_review_gate,
    verify_evidence_artifact,
)
from idiot.tacto.models import Product, ProductRequirement, ProductRevision
from idiot.tacto.ueif import (
    TACTO_DOMAIN,
    build_tacto_project_manifest,
    serialize_tacto_product_document,
)
from idiot.quenting.netlist import (
    NetConnection,
    Netlist,
    NetlistComponent,
    NetlistNet,
    NetlistPin,
)
from idiot.quenting.ueif import (
    QUENTING_DOMAIN,
    build_quenting_project_manifest,
    serialize_quenting_netlist,
)


NOW = "2026-12-09T10:00:00+05:30"
STARTED = "2026-12-09T09:50:00+05:30"
COMPLETED = "2026-12-09T09:55:00+05:30"


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _revision_from_manifest(manifest):
    design = manifest.design_ref
    return RevisionNodeRef(
        project_id=manifest.project_id,
        domain=design.domain,
        object_kind="design",
        object_id=design.design_id,
        revision=design.revision,
        content_digest=design.content_digest,
    )


def _tacto_manifests():
    product = Product(
        name="Acceptance Controller",
        product_type="embedded",
        family="industrial",
        requirements=[
            ProductRequirement(
                "Input voltage",
                "The controller accepts 24 V DC.",
            ),
        ],
    )
    baseline_bytes = serialize_tacto_product_document(product)
    baseline_board = b"synthetic-tacto-board-revision-zero"
    baseline_artifact = ArtifactRef(
        "tacto-board-r0", "input", "application/x-kicad-pcb",
        "host://tacto/board/r0.kicad_pcb", _sha(baseline_board),
        len(baseline_board),
    )
    baseline = build_tacto_project_manifest(
        product,
        PayloadRef("tacto.product-definition.v1", "host://tacto/product/r0.json"),
        artifacts=(baseline_artifact,),
    )

    product.revisions.append(ProductRevision(
        1, "Clarified board interface requirements", ("requirements",),
        created_at=NOW,
    ))
    candidate_bytes = serialize_tacto_product_document(product)
    candidate_board = b"synthetic-tacto-board-revision-one"
    candidate_artifact = ArtifactRef(
        "tacto-board-r1", "input", "application/x-kicad-pcb",
        "host://tacto/board/r1.kicad_pcb", _sha(candidate_board),
        len(candidate_board),
    )
    candidate = build_tacto_project_manifest(
        product,
        PayloadRef("tacto.product-definition.v1", "host://tacto/product/r1.json"),
        artifacts=(candidate_artifact,),
    )
    assert _sha(baseline_bytes) == baseline.design_ref.content_digest
    assert _sha(candidate_bytes) == candidate.design_ref.content_digest
    return baseline, baseline_artifact, candidate, candidate_artifact


def _quenting_netlist(name):
    return Netlist(
        name,
        (
            NetlistComponent("q0", "qubit", (NetlistPin("out", "output"),)),
            NetlistComponent("q1", "qubit", (NetlistPin("in", "input"),)),
        ),
        (
            NetlistNet("coupling-0", (
                NetConnection("q0", "out"),
                NetConnection("q1", "in"),
            )),
        ),
    )


def _quenting_manifests():
    project_id = "quenting-acceptance-project"
    baseline_netlist = _quenting_netlist("Two-qubit logical netlist")
    baseline_bytes = serialize_quenting_netlist(baseline_netlist)
    baseline_artifact = ArtifactRef(
        "quenting-netlist-r1", "input", "application/json",
        "host://quenting/netlist/r1.json", _sha(baseline_bytes),
        len(baseline_bytes),
    )
    baseline = build_quenting_project_manifest(
        baseline_netlist, project_id, "chip-acceptance", "r1",
        PayloadRef("quenting.logical-netlist.v1", "host://quenting/netlist/r1.json"),
        artifacts=(baseline_artifact,),
    )

    candidate_netlist = _quenting_netlist("Two-qubit logical netlist revised")
    candidate_bytes = serialize_quenting_netlist(candidate_netlist)
    candidate_artifact = ArtifactRef(
        "quenting-netlist-r2", "input", "application/json",
        "host://quenting/netlist/r2.json", _sha(candidate_bytes),
        len(candidate_bytes),
    )
    candidate = build_quenting_project_manifest(
        candidate_netlist, project_id, "chip-acceptance", "r2",
        PayloadRef("quenting.logical-netlist.v1", "host://quenting/netlist/r2.json"),
        artifacts=(candidate_artifact,),
    )
    return baseline, baseline_artifact, candidate, candidate_artifact


def _run_q4_contracts(domain, baseline_manifest, baseline_input,
                      candidate_manifest, candidate_input):
    """Exercise Q4.1–Q4.7 for one domain without crossing domain ownership."""
    baseline_revision = _revision_from_manifest(baseline_manifest)
    candidate_revision = _revision_from_manifest(candidate_manifest)
    if baseline_revision.project_id != candidate_revision.project_id:
        raise AssertionError("candidate must retain the domain-owned project identity")
    if baseline_revision.domain != domain or candidate_revision.domain != domain:
        raise AssertionError("domain bridge emitted an unexpected domain identity")
    if baseline_revision.revision == candidate_revision.revision:
        raise AssertionError("candidate must be a distinct immutable revision")

    provider = "kicad" if domain == TACTO_DOMAIN else "openroad"
    adapter = "kicad-ipc" if domain == TACTO_DOMAIN else "openroad-flow"
    tool_name = "KiCad" if domain == TACTO_DOMAIN else "OpenROAD"
    tool_version = "9.0" if domain == TACTO_DOMAIN else "2.0"
    operation = "design_inspection" if domain == TACTO_DOMAIN else "floorplan"
    check = VerificationCheckRef(
        check_id=domain + ".acceptance-check",
        domain=domain,
        method="test",
        title="Representative domain acceptance check",
        source_ref=domain + ":acceptance",
        tool_ref=provider,
        tool_version=tool_version,
    )
    profile = VerificationTestProfile(
        check_ref=check,
        provider_id=provider,
        adapter_id=adapter,
        adapter_version="1.0",
        tool_name=tool_name,
        tool_version=tool_version,
        operation=operation,
        input_requirements=(
            VerificationInputRequirement(
                "native_design", (candidate_input.media_type,), 1, 1,
            ),
        ),
        configuration={"acceptance_fixture": "synthetic-host-result"},
    )
    self_plan = VerificationPlan(
        "plan-" + domain, domain, candidate_revision, (profile,),
    )
    self_plan.profiles[0].validate_input_bindings({
        "native_design": baseline_input,
    })
    self_plan.profiles[0].validate_input_bindings({
        "native_design": candidate_input,
    })

    workflow = VerificationWorkflowDAG(
        "workflow-" + domain,
        self_plan,
        (WorkflowStep("verify-design", profile.profile_id),),
        max_concurrency=1,
    )
    scheduler = WorkflowExecutionState(workflow)
    if scheduler.dispatch_ready() != ("verify-design",):
        raise AssertionError("verification step did not become dispatchable")
    scheduler.complete("verify-design", "passed")
    if scheduler.status != "passed":
        raise AssertionError("host-reported workflow did not reach passed state")

    def make_result(revision, suffix, severity, measurement_value):
        execution = VerificationExecutionRecord(
            execution_id="exec-" + domain + "-" + suffix,
            check_ref=check,
            target_revision=revision,
            status="passed",
            recorded_at=NOW,
            started_at=STARTED,
            completed_at=COMPLETED,
            evidence_digest=(("a" if suffix == "baseline" else "b") * 64),
        )
        finding = NormalizedFinding(
            finding_id="finding-1",
            execution=execution,
            code="representative_check",
            severity=severity,
            message="Synthetic normalized finding for regression coverage",
            source_refs=("host://reports/" + domain + "/" + suffix,),
            native_severity="HOST_REPORTED",
            native_code="representative_check",
            native_message="Synthetic host result; no EDA executable invoked",
            native_payload={"fixture": True, "domain": domain},
        )
        measurement = VerificationMeasurement(
            measurement_id="measurement-1",
            execution=execution,
            quantity="representative_metric",
            value=measurement_value,
            unit="unit",
            source_refs=("host://reports/" + domain + "/" + suffix + "/metric",),
            native_quantity="representative_metric",
            native_value=str(measurement_value),
            native_unit="unit",
            native_payload={"fixture": True},
        )
        return VerificationResultSet(
            "results-" + domain + "-" + suffix,
            execution,
            (finding,),
            (measurement,),
        )

    baseline_results = make_result(baseline_revision, "baseline", "high", 0.12)
    candidate_results = make_result(candidate_revision, "candidate", "low", 0.20)
    comparison = compare_verification_results(
        "comparison-" + domain,
        VerificationBaseline(
            "baseline-" + domain, "Synthetic baseline", baseline_results,
        ),
        candidate_results,
    )
    if comparison.findings[0]["status"] != "changed":
        raise AssertionError("regression comparison did not detect the changed finding")
    if abs(comparison.measurements[0]["delta"] - 0.08) > 1e-12:
        raise AssertionError("regression comparison did not preserve the metric delta")

    triage_case = FailureTriageCase(
        case_id="triage-" + domain,
        title="Investigate baseline finding against candidate comparison",
        result_set=baseline_results,
        finding_id="finding-1",
        created_at=NOW,
        created_by="host:acceptance-fixture",
    )
    triage = FailureTriageWorkspace()
    triage.create_case(triage_case)
    if triage.get_case(triage_case.case_id).target_revision != baseline_revision:
        raise AssertionError("triage case lost baseline revision binding")

    report_bytes = (
        "synthetic acceptance report for " + domain + "\n"
        + "result_set_digest=" + candidate_results.digest() + "\n"
        + "comparison_digest=" + comparison.digest() + "\n"
    ).encode("utf-8")
    report_artifact = ArtifactRef(
        "report-" + domain, "report", "text/plain",
        "host://evidence/" + domain + "/acceptance-report.txt",
        _sha(report_bytes), len(report_bytes),
    )
    verification = verify_evidence_artifact(report_artifact, report_bytes)
    bundle = build_evidence_bundle(
        "bundle-" + domain,
        candidate_results,
        self_plan.digest(),
        workflow.digest(),
        (report_artifact,),
        (verification,),
        (EvidenceToolVersion(
            provider, adapter, "1.0", tool_name, tool_version,
        ),),
        NOW,
        provenance_digests=(candidate_results.execution.digest(), comparison.digest()),
    )
    if bundle.target_revision != candidate_revision:
        raise AssertionError("evidence bundle lost candidate revision binding")

    gate = VerificationReviewGate.from_bundle(
        "gate-" + domain, bundle, ("user:domain-reviewer",), NOW,
    )
    ledger = ReviewDecisionLedger()
    ledger.record_decision(ReviewDecisionRecord(
        decision_id="decision-" + domain,
        target=candidate_revision,
        reviewer_ref="user:domain-reviewer",
        decision="approved",
        decided_at=NOW,
        rationale="Synthetic acceptance fixture reviewed against exact evidence bundle",
        review_scope="verification_gate",
        metadata={
            "verification_review_gate_id": gate.gate_id,
            "evidence_bundle_digest": gate.evidence_bundle_digest,
        },
    ))
    gate_report = evaluate_verification_review_gate(
        gate, ledger, "2026-12-09T10:30:00+05:30",
    )
    if gate_report.status != "approved":
        raise AssertionError("human review gate did not resolve the declared approval")

    return {
        "domain": domain,
        "baseline_revision": baseline_revision,
        "candidate_revision": candidate_revision,
        "baseline_results": baseline_results,
        "candidate_results": candidate_results,
        "plan_digest": self_plan.digest(),
        "workflow_digest": workflow.digest(),
        "comparison_digest": comparison.digest(),
        "triage_digest": triage_case.digest(),
        "bundle_digest": bundle.digest(),
        "review_gate_digest": gate_report.digest(),
        "review_status": gate_report.status,
    }


class CrossDomainAcceptanceRegressionTests(unittest.TestCase):
    def setUp(self):
        self.tacto = _run_q4_contracts(TACTO_DOMAIN, *_tacto_manifests())
        self.quenting = _run_q4_contracts(QUENTING_DOMAIN, *_quenting_manifests())

    def test_tacto_representative_product_completes_shared_q4_contracts(self):
        self.assertEqual(self.tacto["domain"], TACTO_DOMAIN)
        self.assertEqual(self.tacto["review_status"], "approved")
        self.assertNotEqual(
            self.tacto["baseline_revision"], self.tacto["candidate_revision"],
        )
        for key in ("plan_digest", "workflow_digest", "comparison_digest",
                    "triage_digest", "bundle_digest", "review_gate_digest"):
            self.assertEqual(len(self.tacto[key]), 64)

    def test_quenting_representative_netlist_completes_shared_q4_contracts(self):
        self.assertEqual(self.quenting["domain"], QUENTING_DOMAIN)
        self.assertEqual(self.quenting["review_status"], "approved")
        self.assertNotEqual(
            self.quenting["baseline_revision"], self.quenting["candidate_revision"],
        )
        for key in ("plan_digest", "workflow_digest", "comparison_digest",
                    "triage_digest", "bundle_digest", "review_gate_digest"):
            self.assertEqual(len(self.quenting[key]), 64)

    def test_cross_domain_comparison_is_rejected_and_identities_stay_separate(self):
        self.assertNotEqual(self.tacto["domain"], self.quenting["domain"])
        self.assertNotEqual(
            self.tacto["candidate_revision"].project_id,
            self.quenting["candidate_revision"].project_id,
        )
        with self.assertRaises(ValueError):
            compare_verification_results(
                "cross-domain-invalid",
                VerificationBaseline(
                    "tacto-baseline", "TACTO baseline",
                    self.tacto["baseline_results"],
                ),
                self.quenting["candidate_results"],
            )


if __name__ == "__main__":
    unittest.main()
