"""Acceptance tests for Q12.6 independent review and qualification gate."""
import unittest
from dataclasses import replace

from idiot.quenting import (
    build_reference_independent_review, verify_reference_independent_review,
    ReviewFinding,
)
from test_quenting_q12_5_evidence import _bundle


def _checklist(response="pass"):
    return {
        key: {"response": response, "rationale": ""}
        for key in (
            "bundle_integrity", "upstream_traceability", "reproducibility_metadata",
            "evidence_classification", "calibration_provenance",
            "physical_handoff_limitations", "external_dependencies", "risk_and_findings",
        )
    }


def _review(bundle=None, **overrides):
    bundle = bundle or _bundle()
    args = {
        "bundle": bundle,
        "reviewer_identity": "independent-reviewer-17",
        "reviewer_role": "design-assurance-reviewer",
        "submitter_identity": "engineering-author-4",
        "reviewed_at_utc": "2026-12-08T03:00:00Z",
        "review_scope": "Q12.1 through Q12.5 software evidence integrity and declared limitations",
        "checklist": _checklist(),
        "findings": (),
        "external_evidence_references": (),
    }
    args.update(overrides)
    return build_reference_independent_review(**args)


class Q126IndependentReviewTests(unittest.TestCase):
    def test_complete_independent_review_is_accepted_and_verifies(self):
        bundle = _bundle()
        review = _review(bundle)
        report = verify_reference_independent_review(review, bundle)
        self.assertTrue(report.passed, report.errors)
        self.assertEqual(review.decision, "accepted")
        self.assertEqual(review.bundle_digest, bundle.bundle_digest)
        self.assertEqual(len(review.review_digest), 64)
        self.assertEqual(review.qualification_status["physical_qualification"], "not_established")
        self.assertEqual(review.qualification_status["foundry_signoff"], "not_established")
        self.assertEqual(review.qualification_status["production_authorization"], "not_established")

    def test_reviewer_must_be_distinct_from_submitter(self):
        with self.assertRaisesRegex(ValueError, "reviewer must differ"):
            _review(reviewer_identity="Engineering-Author-4")

    def test_exact_q12_5_bundle_digest_is_required(self):
        bundle = _bundle()
        other = _bundle()
        changed = replace(bundle, bundle_digest="0" * 64)
        with self.assertRaisesRegex(ValueError, "bundle verification failed"):
            _review(changed)

    def test_timezone_is_required(self):
        with self.assertRaisesRegex(ValueError, "include a timezone"):
            _review(reviewed_at_utc="2026-12-08T03:00:00")

    def test_all_required_checklist_responses_are_mandatory(self):
        checklist = _checklist()
        checklist.pop("calibration_provenance")
        with self.assertRaisesRegex(ValueError, "required checklist responses missing"):
            _review(checklist=checklist)

    def test_not_applicable_requires_reason(self):
        checklist = _checklist()
        checklist["external_dependencies"] = {"response": "not_applicable", "rationale": ""}
        with self.assertRaisesRegex(ValueError, "not_applicable requires rationale"):
            _review(checklist=checklist)

    def test_failed_checklist_blocks_review(self):
        checklist = _checklist()
        checklist["bundle_integrity"] = {"response": "fail", "rationale": "Digest mismatch observed"}
        review = _review(checklist=checklist)
        self.assertEqual(review.decision, "blocked")
        self.assertTrue(verify_reference_independent_review(review, _bundle()).passed)

    def test_open_major_or_blocking_finding_blocks_review(self):
        for severity in ("major", "blocking"):
            review = _review(findings=(ReviewFinding(
                "F-1", severity, "open", "Unresolved evidence defect",
            ),))
            self.assertEqual(review.decision, "blocked")

    def test_resolved_blocking_finding_requires_rationale_and_can_pass(self):
        finding = ReviewFinding(
            "F-2", "blocking", "resolved", "Missing trace reference",
            "Corrected evidence reference reviewed against the submitted bundle.",
        )
        review = _review(findings=(finding,))
        self.assertEqual(review.decision, "accepted")

    def test_accepted_finding_requires_resolution_rationale(self):
        with self.assertRaisesRegex(ValueError, "require resolution_rationale"):
            _review(findings=(ReviewFinding(
                "F-3", "major", "accepted", "Known limitation", "",
            ),))

    def test_external_references_are_recorded_but_not_validated(self):
        review = _review(external_evidence_references=({
            "kind": "foundry_report",
            "reference": "EXT-REF-2026-001",
            "description": "Externally supplied report identifier",
        },))
        self.assertEqual(
            review.qualification_status["external_evidence_references"],
            "provided_not_independently_validated",
        )
        self.assertEqual(review.qualification_status["physical_qualification"], "not_established")

    def test_review_is_deterministic_for_identical_inputs(self):
        first = _review()
        second = _review()
        self.assertEqual(first.review_digest, second.review_digest)
        self.assertEqual(first.canonical_json(), second.canonical_json())

    def test_review_record_is_immutable(self):
        review = _review()
        with self.assertRaisesRegex(TypeError, "immutable"):
            review.checklist["bundle_integrity"] = {"response": "fail"}

    def test_review_tampering_is_detected(self):
        bundle = _bundle()
        review = _review(bundle)
        changed = replace(review, reviewer_role="unapproved-role")
        report = verify_reference_independent_review(changed, bundle)
        self.assertFalse(report.passed)
        self.assertIn("review_digest_mismatch", report.errors)

    def test_review_cannot_be_replayed_against_another_bundle(self):
        bundle = _bundle()
        review = _review(bundle)
        other_bundle = _bundle("measured")
        report = verify_reference_independent_review(review, other_bundle)
        self.assertFalse(report.passed)
        self.assertIn("review_bundle_digest_mismatch", report.errors)

    def test_invalid_review_type_is_rejected(self):
        with self.assertRaises(TypeError):
            verify_reference_independent_review({}, _bundle())


if __name__ == "__main__":
    unittest.main()
