"""Engineering case: the declared target a device is required to achieve.

A new Case starts empty and in draft state. It does not invent engineering
requirements, device parameters, or acceptance criteria.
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


def case():
    """Create a new, empty engineering case in draft state."""
    return Case()
