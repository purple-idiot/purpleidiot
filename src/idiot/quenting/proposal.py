"""Explicit engineering proposals and append-only requirement decisions.

Profiles provide reviewable starting points. They do not infer or approve
requirements, assign physical targets, or generate fabrication-ready designs.
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
from uuid import uuid4


ENGINEERING_PROPOSAL_SCHEMA_VERSION = 1
_DECISIONS = frozenset(("accepted", "rejected"))


def _text(value, label, allow_empty=False):
    if not isinstance(value, str):
        raise TypeError("{} must be a string".format(label))
    value = value.strip()
    if not allow_empty and not value:
        raise ValueError("{} must not be empty".format(label))
    return value


def _canonical_digest(value):
    payload = json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


@dataclass(frozen=True)
class RequirementProposal:
    """One candidate requirement awaiting an explicit user decision."""

    requirement_id: str
    category: str
    title: str
    description: str
    rationale: str
    source: str
    verification_method: str
    required: bool = True

    def __post_init__(self):
        for name in (
            "requirement_id", "category", "title", "description",
            "rationale", "source", "verification_method",
        ):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not isinstance(self.required, bool):
            raise TypeError("required must be a boolean")

    def as_dict(self):
        return {
            "requirement_id": self.requirement_id,
            "category": self.category,
            "title": self.title,
            "description": self.description,
            "rationale": self.rationale,
            "source": self.source,
            "verification_method": self.verification_method,
            "required": self.required,
        }


@dataclass(frozen=True)
class RequirementDecision:
    """A user-declared decision. Actor identity is recorded, not authenticated."""

    decision_id: str
    requirement_id: str
    decision: str
    actor: str
    rationale: str
    decided_at: str
    revision: int

    def __post_init__(self):
        for name in ("decision_id", "requirement_id", "actor", "decided_at"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        if not isinstance(self.decision, str) or self.decision not in _DECISIONS:
            raise ValueError("decision must be accepted or rejected")
        if not isinstance(self.rationale, str):
            raise TypeError("rationale must be a string")
        if not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("revision must be a positive integer")
        try:
            parsed = datetime.fromisoformat(self.decided_at)
        except ValueError as exc:
            raise ValueError("decided_at must be an ISO-8601 timestamp") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("decided_at must include a timezone")

    def as_dict(self):
        return {
            "decision_id": self.decision_id,
            "requirement_id": self.requirement_id,
            "decision": self.decision,
            "actor": self.actor,
            "rationale": self.rationale,
            "decided_at": self.decided_at,
            "revision": self.revision,
        }


@dataclass
class EngineeringProposal:
    """A named design proposal with pending, accepted or rejected requirements."""

    proposal_id: str
    case_id: str
    objective: str
    profile_id: str
    profile_name: str
    requirements: tuple
    design_name: str = ""
    _decisions: list = field(default_factory=list, repr=False)
    revision: int = 1

    def __post_init__(self):
        for name in ("proposal_id", "case_id", "objective", "profile_id", "profile_name"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        object.__setattr__(self, "design_name", _text(self.design_name, "design_name", allow_empty=True))
        self.requirements = tuple(self.requirements)
        self._decisions = list(self._decisions)
        if not self.requirements or any(not isinstance(item, RequirementProposal) for item in self.requirements):
            raise ValueError("requirements must contain RequirementProposal records")
        ids = [item.requirement_id for item in self.requirements]
        if len(ids) != len(set(ids)):
            raise ValueError("requirement IDs must be unique")
        if not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("revision must be a positive integer")
        known = set(ids)
        previous_revision = 1
        for item in self._decisions:
            if not isinstance(item, RequirementDecision) or item.requirement_id not in known:
                raise ValueError("decisions must reference known requirements")
            if item.revision <= previous_revision or item.revision > self.revision:
                raise ValueError("decision revisions must increase within the proposal revision")
            previous_revision = item.revision

    def set_design_name(self, name):
        """Set the user-owned design name; an empty name is not release-ready."""
        value = _text(name, "design_name")
        if value != self.design_name:
            self.design_name = value
            self.revision += 1
        return self

    def _decide(self, requirement_id, decision, actor, rationale):
        requirement_id = _text(requirement_id, "requirement_id")
        actor = _text(actor, "actor")
        if not isinstance(rationale, str):
            raise TypeError("rationale must be a string")
        if requirement_id not in {item.requirement_id for item in self.requirements}:
            raise KeyError("unknown requirement_id: {}".format(requirement_id))
        self.revision += 1
        record = RequirementDecision(
            decision_id=uuid4().hex,
            requirement_id=requirement_id,
            decision=decision,
            actor=actor,
            rationale=rationale.strip(),
            decided_at=datetime.now(timezone.utc).isoformat(),
            revision=self.revision,
        )
        self._decisions.append(record)
        return record

    def accept(self, requirement_id, actor="user", rationale=""):
        """Accept one proposal and append a decision record."""
        return self._decide(requirement_id, "accepted", actor, rationale)

    def reject(self, requirement_id, actor="user", rationale=""):
        """Reject one proposal and append a decision record."""
        return self._decide(requirement_id, "rejected", actor, rationale)

    def decision_for(self, requirement_id):
        """Return the latest decision for a requirement, or pending."""
        for item in reversed(self._decisions):
            if item.requirement_id == requirement_id:
                return item.decision
        return "pending"

    @property
    def unresolved_requirement_ids(self):
        return tuple(
            item.requirement_id for item in self.requirements
            if self.decision_for(item.requirement_id) == "pending"
        )

    @property
    def rejected_required_ids(self):
        return tuple(
            item.requirement_id for item in self.requirements
            if item.required and self.decision_for(item.requirement_id) == "rejected"
        )

    @property
    def status(self):
        if not self.design_name:
            return "draft"
        if self.unresolved_requirement_ids:
            return "awaiting_decisions"
        if self.rejected_required_ids:
            return "blocked"
        return "approved"

    @property
    def ready_for_specification(self):
        return self.status == "approved"

    def to_approved_specification(self):
        """Return accepted requirements only after name and decisions are complete.

        This is an approved requirements document, not a ChipSpecification,
        physical layout, solver result or fabrication artifact.
        """
        if not self.ready_for_specification:
            raise ValueError(
                "proposal requires a design name, decisions for every requirement, "
                "and acceptance of all required requirements"
            )
        accepted = [
            item.as_dict() for item in self.requirements
            if self.decision_for(item.requirement_id) == "accepted"
        ]
        rejected = [
            item.as_dict() for item in self.requirements
            if self.decision_for(item.requirement_id) == "rejected"
        ]
        body = {
            "schema_version": ENGINEERING_PROPOSAL_SCHEMA_VERSION,
            "proposal_id": self.proposal_id,
            "case_id": self.case_id,
            "profile_id": self.profile_id,
            "profile_name": self.profile_name,
            "design_name": self.design_name,
            "objective": self.objective,
            "proposal_revision": self.revision,
            "accepted_requirements": accepted,
            "rejected_requirements": rejected,
            "decision_history": [item.as_dict() for item in self._decisions],
        }
        body["specification_digest"] = _canonical_digest(body)
        return body

    def as_dict(self):
        return {
            "schema_version": ENGINEERING_PROPOSAL_SCHEMA_VERSION,
            "proposal_id": self.proposal_id,
            "case_id": self.case_id,
            "objective": self.objective,
            "profile_id": self.profile_id,
            "profile_name": self.profile_name,
            "design_name": self.design_name,
            "revision": self.revision,
            "status": self.status,
            "requirements": [
                dict(item.as_dict(), decision=self.decision_for(item.requirement_id))
                for item in self.requirements
            ],
            "decisions": [item.as_dict() for item in self.decisions],
        }

    def digest(self):
        return _canonical_digest(self.as_dict())

    @property
    def decisions(self):
        """Return a read-only snapshot of the append-only decision history."""
        return tuple(self._decisions)

    @classmethod
    def from_dict(cls, value):
        """Reconstruct a proposal from its JSON-compatible representation."""
        if not isinstance(value, dict):
            raise TypeError("proposal document must be a dictionary")
        if value.get("schema_version") != ENGINEERING_PROPOSAL_SCHEMA_VERSION:
            raise ValueError("unsupported engineering proposal schema version")
        requirements = []
        for item in value.get("requirements", ()):
            fields = {
                key: item[key] for key in (
                    "requirement_id", "category", "title", "description",
                    "rationale", "source", "verification_method", "required",
                )
            }
            requirements.append(RequirementProposal(**fields))
        decisions = [
            RequirementDecision(**item) for item in value.get("decisions", ())
        ]
        return cls(
            proposal_id=value["proposal_id"],
            case_id=value["case_id"],
            objective=value["objective"],
            profile_id=value["profile_id"],
            profile_name=value["profile_name"],
            requirements=tuple(requirements),
            design_name=value.get("design_name", ""),
            _decisions=decisions,
            revision=value.get("revision", 1),
        )


_REFERENCE_PROFILES = {
    "two_qubit_transmon_reference": {
        "name": "Two-qubit superconducting transmon reference",
        "requirements": (
            RequirementProposal(
                "transmon_qubit_pair", "qubit_architecture",
                "Two superconducting transmon qubits",
                "Use two transmon qubits as the computational elements.",
                "This matches the explicitly approved two-qubit reference case.",
                "approved_reference_case", "chip_specification", True,
            ),
            RequirementProposal(
                "qubit_coupling_element", "connectivity",
                "Qubit-to-qubit coupling element",
                "Include a defined physical coupling element between the two qubits.",
                "The reference design represents an explicit coupling path between Q0 and Q1.",
                "approved_reference_case", "netlist_and_physical_layout", True,
            ),
            RequirementProposal(
                "individual_readout_resonators", "readout",
                "One readout resonator per qubit",
                "Provide a separately identified readout resonator for each qubit.",
                "The reference design contains one readout resonator connected to each qubit.",
                "approved_reference_case", "netlist_and_physical_layout", True,
            ),
            RequirementProposal(
                "shared_readout_feedline", "readout",
                "Shared readout feedline",
                "Connect the readout resonators to an explicitly modelled shared feedline.",
                "The reference design routes both resonators to a shared feedline.",
                "approved_reference_case", "connectivity_and_layout_validation", True,
            ),
            RequirementProposal(
                "readout_io_bond_pads", "interfaces",
                "Readout input and output interfaces",
                "Represent explicit readout input/output interfaces and bond-pad intent.",
                "The reference design includes separate input and output readout bond-pad intent.",
                "approved_reference_case", "physical_layout_and_export", True,
            ),
        ),
    },
}


def available_reference_design_profiles():
    """List supported reference profiles without selecting one."""
    return tuple(
        {"profile_id": profile_id, "name": profile["name"]}
        for profile_id, profile in sorted(_REFERENCE_PROFILES.items())
    )


def validate_approved_specification(value):
    """Validate digest, profile membership and decision-history consistency."""
    if not isinstance(value, dict):
        raise TypeError("approved requirements must be a dictionary")
    if value.get("schema_version") != ENGINEERING_PROPOSAL_SCHEMA_VERSION:
        raise ValueError("unsupported approved requirements schema version")
    document = dict(value)
    supplied_digest = document.pop("specification_digest", None)
    if not isinstance(supplied_digest, str) or _canonical_digest(document) != supplied_digest:
        raise ValueError("approved requirements digest mismatch")
    profile_id = _text(value.get("profile_id"), "profile_id")
    if profile_id not in _REFERENCE_PROFILES:
        raise ValueError("unsupported approved reference profile")
    for field_name in ("proposal_id", "case_id", "design_name", "profile_name"):
        _text(value.get(field_name), field_name)
    revision = value.get("proposal_revision")
    if not isinstance(revision, int) or revision < 1:
        raise ValueError("proposal_revision must be a positive integer")

    profile = _REFERENCE_PROFILES[profile_id]
    if value.get("profile_name") != profile["name"]:
        raise ValueError("approved profile name does not match profile ID")
    catalog = {item.requirement_id: item.as_dict() for item in profile["requirements"]}
    accepted_items = value.get("accepted_requirements")
    rejected_items = value.get("rejected_requirements")
    if not isinstance(accepted_items, list) or not isinstance(rejected_items, list):
        raise ValueError("accepted and rejected requirements must be lists")
    accepted_ids = set()
    rejected_ids = set()
    for items, target in ((accepted_items, accepted_ids), (rejected_items, rejected_ids)):
        for item in items:
            if not isinstance(item, dict):
                raise ValueError("requirement entries must be dictionaries")
            requirement_id = item.get("requirement_id")
            if requirement_id not in catalog or item != catalog[requirement_id]:
                raise ValueError("approved requirement does not match the selected profile")
            if requirement_id in target:
                raise ValueError("duplicate requirement decision")
            target.add(requirement_id)
    if accepted_ids & rejected_ids:
        raise ValueError("a requirement cannot be both accepted and rejected")
    if accepted_ids | rejected_ids != set(catalog):
        raise ValueError("every reference-profile requirement must be decided")
    required_ids = {
        item.requirement_id for item in profile["requirements"] if item.required
    }
    if not required_ids.issubset(accepted_ids):
        raise ValueError("all required reference-profile requirements must be accepted")

    history = value.get("decision_history")
    if not isinstance(history, list):
        raise ValueError("decision_history must be a list")
    latest = {}
    previous_revision = 1
    seen_decisions = set()
    for record in history:
        if not isinstance(record, dict):
            raise ValueError("decision history entries must be dictionaries")
        decision = RequirementDecision(**record)
        if decision.requirement_id not in catalog:
            raise ValueError("decision history references an unknown requirement")
        if decision.revision <= previous_revision or decision.revision > revision:
            raise ValueError("decision history revisions are not ordered")
        if decision.decision_id in seen_decisions:
            raise ValueError("decision history contains duplicate decision IDs")
        seen_decisions.add(decision.decision_id)
        previous_revision = decision.revision
        latest[decision.requirement_id] = decision.decision
    if set(latest) != set(catalog):
        raise ValueError("decision history does not resolve every requirement")
    if {key for key, decision in latest.items() if decision == "accepted"} != accepted_ids:
        raise ValueError("accepted requirements do not match decision history")
    if {key for key, decision in latest.items() if decision == "rejected"} != rejected_ids:
        raise ValueError("rejected requirements do not match decision history")
    return dict(value)


def build_reference_design_proposal(case_id, objective, profile_id):
    """Create pending proposals for an explicitly selected supported reference profile."""
    case_id = _text(case_id, "case_id")
    objective = _text(objective, "objective")
    profile_id = _text(profile_id, "profile_id")
    try:
        profile = _REFERENCE_PROFILES[profile_id]
    except KeyError as exc:
        raise ValueError("unsupported reference profile: {}".format(profile_id)) from exc
    return EngineeringProposal(
        proposal_id=uuid4().hex,
        case_id=case_id,
        objective=objective,
        profile_id=profile_id,
        profile_name=profile["name"],
        requirements=profile["requirements"],
    )


__all__ = [
    "ENGINEERING_PROPOSAL_SCHEMA_VERSION",
    "RequirementProposal",
    "RequirementDecision",
    "EngineeringProposal",
    "build_reference_design_proposal",
    "available_reference_design_profiles",
    "validate_approved_specification",
]
