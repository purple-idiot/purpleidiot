"""Engineering case: a natural-language objective and guided discovery.

A new Case starts in draft state. It does not invent engineering requirements,
device parameters, or acceptance criteria. Discovery prompts are generic so the
same entry point can be used for different kinds of engineered products.
"""

from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4


@dataclass
class Case:
    """Container for one engineering objective and its verifiable requirements."""

    case_id: str = field(default_factory=lambda: uuid4().hex)
    status: str = "draft"
    objective: str = ""
    requirements: list = field(default_factory=list)
    constraints: list = field(default_factory=list)
    acceptance_criteria: list = field(default_factory=list)
    discovery_answers: list = field(default_factory=list)
    revision: int = 1

    def __post_init__(self):
        if not isinstance(self.objective, str):
            raise TypeError("objective must be a string")
        self.discovery_answers = list(self.discovery_answers)
        if not isinstance(self.revision, int) or self.revision < 1:
            raise ValueError("revision must be a positive integer")

    def discovery_questions(self):
        """Return the next human-led discovery prompts without inventing targets.

        The prompts are deliberately device-agnostic. Answers are not added to
        the case automatically; they must be reviewed and captured explicitly.
        """
        if not self.objective.strip():
            return [
                {
                    "id": "objective",
                    "question": "What do you want to design or achieve, in your own words?",
                    "purpose": "Capture the engineering objective in natural language.",
                }
            ]

        return [
            {
                "id": "users_and_context",
                "question": "Who will use the product, and in what environment or situation?",
                "purpose": "Establish intended users and operating context.",
            },
            {
                "id": "capabilities",
                "question": "What must the product be able to do? Describe the important use cases.",
                "purpose": "Identify required capabilities before assigning specifications.",
            },
            {
                "id": "measurable_outcomes",
                "question": "How will you judge whether each capability is good enough?",
                "purpose": "Turn desired outcomes into measurable requirements with your approval.",
            },
            {
                "id": "constraints",
                "question": "What limits must the design respect, such as size, power, cost, materials, compatibility, or regulations?",
                "purpose": "Capture design constraints without assuming their values.",
            },
            {
                "id": "verification",
                "question": "What evidence or test would convince you that the product meets the requirements?",
                "purpose": "Define acceptance and verification expectations.",
            },
        ]

    def answer_discovery_question(self, question_id, answer, actor="user"):
        """Record a human answer without inferring additional requirements.

        Repeated answers are appended as new revisions; earlier answers remain
        in the case history. Answering the initial objective prompt sets the
        case objective to the exact supplied text.
        """
        if not isinstance(question_id, str) or not question_id.strip():
            raise ValueError("question_id must be a non-empty string")
        if not isinstance(answer, str) or not answer.strip():
            raise ValueError("answer must be a non-empty string")
        if not isinstance(actor, str) or not actor.strip():
            raise ValueError("actor must be a non-empty string")
        question_id = question_id.strip()
        known_ids = {item["id"] for item in self.discovery_questions()}
        if question_id not in known_ids:
            raise KeyError("unknown discovery question: {}".format(question_id))
        answer = answer.strip()
        if question_id == "objective":
            self.objective = answer
        self.revision += 1
        record = {
            "question_id": question_id,
            "answer": answer,
            "actor": actor.strip(),
            "answered_at": datetime.now(timezone.utc).isoformat(),
            "revision": self.revision,
        }
        self.discovery_answers.append(record)
        return dict(record)

    def propose_reference_design(self, profile_id):
        """Create pending feature proposals for an explicitly selected profile.

        The profile is never selected implicitly. Every proposal starts pending;
        the caller must record an accept/reject decision before approval.
        """
        from .proposal import build_reference_design_proposal

        return build_reference_design_proposal(
            case_id=self.case_id,
            objective=self.objective,
            profile_id=profile_id,
        )

    @classmethod
    def from_dict(cls, value):
        """Restore a case snapshot while preserving its identity and answer history."""
        if not isinstance(value, dict):
            raise TypeError("case document must be a dictionary")
        if value.get("schema_version") != 1:
            raise ValueError("unsupported engineering case schema version")
        return cls(
            case_id=value["case_id"],
            status=value.get("status", "draft"),
            objective=value.get("objective", ""),
            requirements=list(value.get("requirements", ())),
            constraints=list(value.get("constraints", ())),
            acceptance_criteria=list(value.get("acceptance_criteria", ())),
            discovery_answers=list(value.get("discovery_answers", ())),
            revision=value.get("revision", 1),
        )

    def as_dict(self):
        """Return the current case definition without adding inferred values."""
        return {
            "schema_version": 1,
            "case_id": self.case_id,
            "status": self.status,
            "objective": self.objective,
            "requirements": list(self.requirements),
            "constraints": list(self.constraints),
            "acceptance_criteria": list(self.acceptance_criteria),
            "discovery_answers": [dict(item) for item in self.discovery_answers],
            "revision": self.revision,
        }


def case(objective: str = "") -> Case:
    """Create a draft engineering case, optionally from a natural-language objective."""
    if not isinstance(objective, str):
        raise TypeError("objective must be a string")
    return Case(objective=objective)
