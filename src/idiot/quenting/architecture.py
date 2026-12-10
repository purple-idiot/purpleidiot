"""Requirements-to-architecture bridge for supported quantum reference profiles."""
from dataclasses import replace

from .chip_spec import ChipSpecification, build_two_qubit_transmon_reference
from .proposal import validate_approved_specification


def build_chip_specification_from_approved_requirements(
    approved_requirements, *, parameter_source
):
    """Build a process-neutral ChipSpecification from an approved requirement set.

    The current profile generator only supports explicit opt-in to the
    illustrative synthetic values in the Q13 two-qubit transmon reference.
    It does not infer or claim calibrated electrical/process parameters.
    """
    approved = validate_approved_specification(approved_requirements)
    if parameter_source != "synthetic_reference":
        raise ValueError(
            "the only supported parameter_source is 'synthetic_reference'; "
            "user-supplied physical targets are not implemented yet"
        )
    if approved["profile_id"] != "two_qubit_transmon_reference":
        raise ValueError("no chip specification generator exists for this profile")

    proposal_id = approved["proposal_id"]
    specification = build_two_qubit_transmon_reference(
        design_id="quenting-" + proposal_id[:12],
        revision="r{}".format(approved["proposal_revision"]),
        name=approved["design_name"],
    )
    provenance = dict(specification.provenance)
    provenance.update({
        "generator": "build_chip_specification_from_approved_requirements",
        "source_approved_requirements_digest": approved["specification_digest"],
        "source_proposal_id": proposal_id,
        "source_case_id": approved["case_id"],
        "parameter_source": "synthetic_reference",
        "parameter_classification": "synthetic_design_target",
        "physical_readiness": "not_process_qualified",
    })
    return replace(specification, provenance=provenance)


__all__ = ["build_chip_specification_from_approved_requirements"]
