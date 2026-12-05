"""Quality and engineering change-control aggregate tests."""
import json
import unittest

from idiot.tacto.models import (
    CAPARecord, ChangeImpact, EngineeringChangeOrder, EngineeringChangeRequest,
    NonconformanceReport, Product, ProductRequirement,
)


class TactoQualityChangeTests(unittest.TestCase):
    def setUp(self):
        self.product = Product("Device", "embedded")
        self.requirement = self.product.add_requirement(
            ProductRequirement("Ingress", "The enclosure shall resist water ingress.")
        )

    def test_ncr_and_capa_traceability_and_closure(self):
        ncr = NonconformanceReport(
            "Water ingress failure", "Ingress observed during inspection.",
            severity="high", source="verification",
            requirement_ids=(self.requirement.requirement_id,),
            containment_action="Quarantine affected units", owner="Quality",
        )
        self.product.add_nonconformance_report(ncr)
        capa = CAPARecord(
            "Seal process correction", (ncr.ncr_id,),
            "Insufficient seal compression", "Replace seal tooling",
            "Add seal compression check to work instruction", "Quality",
        )
        self.product.add_capa_record(capa)
        self.assertEqual(self.product.capa_records[0].ncr_ids, (ncr.ncr_id,))
        with self.assertRaises(ValueError):
            CAPARecord("Incomplete", (ncr.ncr_id,), "Cause", "Fix", "Prevent", "Owner",
                       status="closed")
        closed = CAPARecord("Verified correction", (ncr.ncr_id,), "Cause", "Fix", "Prevent",
                            "Owner", status="closed", effectiveness_check="Three lots passed")
        self.product.add_capa_record(closed)
        self.assertEqual(len(self.product.capa_records), 2)

    def test_ncr_rejects_unknown_traceability_reference_transactionally(self):
        ncr = NonconformanceReport("Bad reference", "Description",
                                   requirement_ids=("0" * 32,))
        revision = self.product.current_revision
        with self.assertRaises(ValueError):
            self.product.add_nonconformance_report(ncr)
        self.assertEqual(self.product.nonconformance_reports, [])
        self.assertEqual(self.product.current_revision, revision)

    def test_change_request_requires_impact_and_decision_rationale(self):
        with self.assertRaises(ValueError):
            EngineeringChangeRequest("Change", "Reason", "Requester", ())
        impact = ChangeImpact("mechanical", "Enclosure dimensions change",
                               "Review tooling and enclosure verification")
        with self.assertRaises(ValueError):
            EngineeringChangeRequest("Change", "Reason", "Requester", (impact,),
                                     status="approved")
        request = EngineeringChangeRequest(
            "Enclosure revision", "Improve sealing", "Engineering", (impact,),
            requirement_ids=(self.requirement.requirement_id,),
        )
        self.product.add_change_request(request)
        request = self.product.decide_change_request(
            request.request_id, "approved", "Chief Engineer", "Impact reviewed and accepted"
        )
        order = EngineeringChangeOrder(
            request.request_id, "Updated enclosure drawing and test plan", "Engineering"
        )
        self.product.add_change_order(order)
        self.assertEqual(self.product.change_orders[0].request_id, request.request_id)

    def test_change_order_requires_approved_request_and_valid_verification_refs(self):
        impact = ChangeImpact("mechanical", "Geometry changes", "Update drawing")
        request = EngineeringChangeRequest("Change", "Reason", "Requester", (impact,))
        self.product.add_change_request(request)
        order = EngineeringChangeOrder(request.request_id, "Implement", "Engineer")
        with self.assertRaises(ValueError):
            self.product.add_change_order(order)
        self.assertEqual(self.product.change_orders, [])

    def test_quality_and_change_records_round_trip_with_legacy_defaults(self):
        ncr = NonconformanceReport("Surface defect", "Scratch on housing")
        self.product.add_nonconformance_report(ncr)
        impact = ChangeImpact("manufacturing", "New finish", "Update process instruction")
        request = EngineeringChangeRequest("Finish update", "Cosmetic improvement",
                                           "Design", (impact,))
        self.product.add_change_request(request)
        restored = Product.from_dict(json.loads(json.dumps(self.product.to_dict())))
        self.assertEqual(restored.to_dict(), self.product.to_dict())
        legacy = Product.from_dict({"name": "Legacy", "product_type": "other"})
        self.assertEqual(legacy.nonconformance_reports, [])
        self.assertEqual(legacy.change_orders, [])


    def test_change_request_decision_is_validated_and_single_use(self):
        impact = ChangeImpact("software", "Protocol update", "Update clients")
        request = EngineeringChangeRequest("Protocol", "Compatibility", "Developer", (impact,))
        self.product.add_change_request(request)
        with self.assertRaises(ValueError):
            self.product.decide_change_request(request.request_id, "deferred", "Reviewer", "Later")
        approved = self.product.decide_change_request(
            request.request_id, "approved", "Reviewer", "Compatibility reviewed"
        )
        self.assertEqual(approved.status, "approved")
        with self.assertRaises(ValueError):
            self.product.decide_change_request(request.request_id, "rejected", "Reviewer", "Changed mind")

    def test_duplicate_ids_and_duplicate_request_orders_are_rejected(self):
        ncr = NonconformanceReport("NCR", "Description")
        self.product.add_nonconformance_report(ncr)
        with self.assertRaises(ValueError):
            self.product.add_nonconformance_report(ncr)
        impact = ChangeImpact("software", "API change", "Update integration tests")
        request = EngineeringChangeRequest("API", "Compatibility", "Developer", (impact,))
        self.product.add_change_request(request)
        self.product.decide_change_request(request.request_id, "approved", "Reviewer", "Accepted")
        self.product.add_change_order(
            EngineeringChangeOrder(request.request_id, "Implement API", "Developer")
        )
        with self.assertRaises(ValueError):
            self.product.add_change_order(
                EngineeringChangeOrder(request.request_id, "Duplicate", "Developer")
            )


if __name__ == "__main__":
    unittest.main()
