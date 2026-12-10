"""Engineering case: a natural-language objective and guided discovery.

A new Case starts in draft state. It does not invent engineering requirements,
device parameters, or acceptance criteria. Discovery prompts are generic so the
same entry point can be used for different kinds of engineered products.
"""

from dataclasses import dataclass, field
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

    def __post_init__(self):
        if not isinstance(self.objective, str):
            raise TypeError("objective must be a string")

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
        }


def case(objective: str = "") -> Case:
    """Create a draft engineering case, optionally from a natural-language objective."""
    if not isinstance(objective, str):
        raise TypeError("objective must be a string")
    return Case(objective=objective)
