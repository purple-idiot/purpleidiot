"""Project-scoped persistence for Quenting engineering cases and proposals.

Every edit is stored as a new immutable result artifact. Earlier case/proposal
revisions remain available through the existing Quenting results workspace.
"""
from .case import Case
from .proposal import (
    EngineeringProposal,
    available_reference_design_profiles,
)
from .architecture import build_chip_specification_from_approved_requirements
from .chip_spec import ChipSpecification
from .layout_engine import compile_physical_layout, validate_physical_geometry


class QuentingIntakeStore:
    """Persist case and proposal snapshots through the project result store."""

    def __init__(self, result_store):
        self.result_store = result_store

    def _persist(self, project_id, record_type, record_id, revision, document,
                 parent_artifact_id=None, approved_specification=None, extra_data=None):
        artifact_type = {
            "engineering_case": "engineering_case",
            "design_proposal": "design_proposal",
            "chip_specification": "chip_specification",
            "physical_layout": "physical_layout",
        }[record_type]
        labels = {
            "engineering_case": "Engineering case",
            "design_proposal": "Design proposal",
            "chip_specification": "Chip specification",
            "physical_layout": "Physical layout",
        }
        title = "{} {} r{}".format(labels[record_type], record_id, revision)
        objective = document.get("objective") or document.get("name", "")
        summary = (objective or "Draft engineering record awaiting user input.")[:4000]
        data = {
            "record_type": record_type,
            "record_id": record_id,
            "revision": revision,
            "document": document,
            "parent_artifact_id": parent_artifact_id,
        }
        if approved_specification is not None:
            data["approved_specification"] = approved_specification
        if extra_data:
            data.update(extra_data)
        artifact = self.result_store.create_artifact(project_id, {
            "title": title[:160],
            "artifact_type": artifact_type,
            "classification": "engineering_record",
            "summary": summary,
            "data": data,
            "provenance": {
                "module": "idiot.quenting.studio_intake",
                "record_type": record_type,
                "record_id": record_id,
                "revision": revision,
                "parent_artifact_id": parent_artifact_id,
            },
        })
        return self._view(artifact)

    @staticmethod
    def _view(artifact):
        data = artifact["data"]
        view = {
            "artifact_id": artifact["artifact_id"],
            "record_id": data["record_id"],
            "record_type": data["record_type"],
            "revision": data["revision"],
            "document": data["document"],
            "created_at": artifact["created_at"],
            "content_digest": artifact["content_digest"],
            "parent_artifact_id": data.get("parent_artifact_id"),
        }
        if "approved_specification" in data:
            view["approved_specification"] = data["approved_specification"]
        for key in ("specification_digest", "parameter_source", "layout_digest", "canonical_json", "svg", "validation_report", "source_specification_digest"):
            if key in data:
                view[key] = data[key]
        return view

    def _load(self, project_id, artifact_id, expected_type):
        artifact = self.result_store.get_artifact(artifact_id)
        if artifact["project_id"] != project_id:
            raise ValueError("engineering artifact does not belong to this project")
        if artifact["artifact_type"] != expected_type:
            raise ValueError("artifact is not a {}".format(expected_type))
        data = artifact["data"]
        if data.get("record_type") != expected_type:
            raise ValueError("engineering artifact record type mismatch")
        latest = self._list_latest(project_id, expected_type)
        current = next(
            (item for item in latest if item["record_id"] == data["record_id"]),
            None,
        )
        if current is not None and current["artifact_id"] != artifact_id:
            raise ValueError("stale engineering artifact revision; reload the latest snapshot")
        return artifact, data

    def _list_latest(self, project_id, record_type):
        metadata = self.result_store.list_artifacts(project_id)["artifacts"]
        expected_type = record_type
        latest = {}
        for item in metadata:
            if item["artifact_type"] != expected_type:
                continue
            artifact = self.result_store.get_artifact(item["artifact_id"])
            data = artifact["data"]
            if data.get("record_type") != record_type:
                continue
            record_id = data["record_id"]
            current = latest.get(record_id)
            if current is None or data["revision"] > current["data"]["revision"]:
                latest[record_id] = artifact
        return [
            self._view(item)
            for item in sorted(
                latest.values(),
                key=lambda value: (value["created_at"], value["artifact_id"]),
                reverse=True,
            )
        ]

    def list_cases(self, project_id):
        cases = self._list_latest(project_id, "engineering_case")
        for item in cases:
            case = Case.from_dict(item["document"])
            item["discovery_questions"] = case.discovery_questions()
        return {"project_id": project_id, "cases": cases}

    def create_case(self, project_id, objective=""):
        if not isinstance(objective, str):
            raise TypeError("objective must be a string")
        case = Case(objective=objective)
        result = self._persist(
            project_id, "engineering_case", case.case_id, case.revision,
            case.as_dict(),
        )
        result["discovery_questions"] = case.discovery_questions()
        return result

    def answer_case(self, project_id, artifact_id, question_id, answer, actor="user"):
        parent, data = self._load(project_id, artifact_id, "engineering_case")
        case = Case.from_dict(data["document"])
        case.answer_discovery_question(question_id, answer, actor=actor)
        result = self._persist(
            project_id, "engineering_case", case.case_id, case.revision,
            case.as_dict(), parent_artifact_id=artifact_id,
        )
        result["discovery_questions"] = case.discovery_questions()
        return result

    def create_proposal(self, project_id, case_artifact_id, profile_id):
        parent, data = self._load(
            project_id, case_artifact_id, "engineering_case"
        )
        case = Case.from_dict(data["document"])
        proposal = case.propose_reference_design(profile_id)
        return self._persist(
            project_id, "design_proposal", proposal.proposal_id,
            proposal.revision, proposal.as_dict(),
            parent_artifact_id=case_artifact_id,
        )

    def list_proposals(self, project_id):
        proposals = self._list_latest(project_id, "design_proposal")
        for item in proposals:
            proposal = EngineeringProposal.from_dict(item["document"])
            if proposal.ready_for_specification:
                item["approved_specification"] = proposal.to_approved_specification()
        return {"project_id": project_id, "proposals": proposals}

    def set_design_name(self, project_id, artifact_id, name):
        parent, data = self._load(project_id, artifact_id, "design_proposal")
        proposal = EngineeringProposal.from_dict(data["document"])
        proposal.set_design_name(name)
        approved = (
            proposal.to_approved_specification()
            if proposal.ready_for_specification else None
        )
        return self._persist(
            project_id, "design_proposal", proposal.proposal_id,
            proposal.revision, proposal.as_dict(),
            parent_artifact_id=artifact_id,
            approved_specification=approved,
        )

    def list_physical_layouts(self, project_id):
        return {
            "project_id": project_id,
            "physical_layouts": self._list_latest(project_id, "physical_layout"),
        }

    def generate_physical_layout(self, project_id, specification_artifact_id):
        parent, data = self._load(
            project_id, specification_artifact_id, "chip_specification"
        )
        for existing in self._list_latest(project_id, "physical_layout"):
            if existing.get("parent_artifact_id") == specification_artifact_id:
                return existing
        specification = ChipSpecification.from_dict(data["document"])
        report = validate_physical_geometry(specification)
        if not report.passed:
            raise ValueError("structural geometry validation failed; layout was not generated")
        layout = compile_physical_layout(specification)
        return self._persist(
            project_id,
            "physical_layout",
            specification.design_id,
            data["revision"],
            layout.as_dict(),
            parent_artifact_id=specification_artifact_id,
            extra_data={
                "layout_digest": layout.digest,
                "canonical_json": layout.canonical_json,
                "svg": layout.svg,
                "validation_report": report.as_dict(),
                "source_specification_digest": specification.digest(),
            },
        )

    def list_chip_specifications(self, project_id):
        return {
            "project_id": project_id,
            "chip_specifications": self._list_latest(project_id, "chip_specification"),
        }

    def generate_chip_specification(self, project_id, proposal_artifact_id,
                                    parameter_source):
        parent, data = self._load(
            project_id, proposal_artifact_id, "design_proposal"
        )
        proposal = EngineeringProposal.from_dict(data["document"])
        if not proposal.ready_for_specification:
            raise ValueError("proposal must be approved before chip specification generation")
        approved = proposal.to_approved_specification()
        for existing in self._list_latest(project_id, "chip_specification"):
            if (
                existing.get("parent_artifact_id") == proposal_artifact_id
                and existing.get("parameter_source") == parameter_source
            ):
                return existing
        specification = build_chip_specification_from_approved_requirements(
            approved, parameter_source=parameter_source
        )
        return self._persist(
            project_id,
            "chip_specification",
            specification.design_id,
            proposal.revision,
            specification.as_dict(),
            parent_artifact_id=proposal_artifact_id,
            extra_data={
                "specification_digest": specification.digest(),
                "parameter_source": parameter_source,
            },
        )

    def decide_requirement(self, project_id, artifact_id, requirement_id,
                           decision, actor="user", rationale=""):
        parent, data = self._load(project_id, artifact_id, "design_proposal")
        proposal = EngineeringProposal.from_dict(data["document"])
        if decision == "accepted":
            proposal.accept(requirement_id, actor=actor, rationale=rationale)
        elif decision == "rejected":
            proposal.reject(requirement_id, actor=actor, rationale=rationale)
        else:
            raise ValueError("decision must be accepted or rejected")
        approved = (
            proposal.to_approved_specification()
            if proposal.ready_for_specification else None
        )
        return self._persist(
            project_id, "design_proposal", proposal.proposal_id,
            proposal.revision, proposal.as_dict(),
            parent_artifact_id=artifact_id,
            approved_specification=approved,
        )


__all__ = ["QuentingIntakeStore", "available_reference_design_profiles"]
