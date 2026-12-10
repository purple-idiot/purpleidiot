"""Project-facing ideal transmon spectrum analysis for synthetic reference targets."""
from .chip_spec import ChipSpecification
from .transmon_physics import transmon_spectrum


def analyze_reference_transmon_spectrum(
    specification, *, charge_offset=0.0, charge_cutoff=16, levels=4
):
    """Run the ideal single-transmon solver for each synthetic transmon target.

    EJ/EC are estimated from target f01 and alpha using the leading-order
    transmon approximation. The exact charge-basis solver then reports the
    resulting frequency/anharmonicity residuals; it does not force a target fit.
    """
    if not isinstance(specification, ChipSpecification):
        raise TypeError("specification must be a ChipSpecification")
    if specification.provenance.get("parameter_source") != "synthetic_reference":
        raise ValueError("ideal reference analysis requires explicit synthetic reference targets")

    results = []
    for component in specification.components:
        if component.kind != "transmon":
            continue
        parameters = component.parameters
        if parameters.get("parameter_classification") != "synthetic_design_target":
            raise ValueError("transmon target parameters are not classified as synthetic design targets")
        target_frequency = parameters.get("target_frequency_ghz")
        target_anharmonicity_mhz = parameters.get("target_anharmonicity_mhz")
        if (
            isinstance(target_frequency, bool)
            or not isinstance(target_frequency, (int, float))
            or target_frequency <= 0
        ):
            raise ValueError("transmon target_frequency_ghz must be positive")
        if (
            isinstance(target_anharmonicity_mhz, bool)
            or not isinstance(target_anharmonicity_mhz, (int, float))
            or target_anharmonicity_mhz >= 0
        ):
            raise ValueError("transmon target_anharmonicity_mhz must be negative")

        target_anharmonicity_ghz = float(target_anharmonicity_mhz) / 1000.0
        ec_ghz = -target_anharmonicity_ghz
        ej_ghz = (float(target_frequency) + ec_ghz) ** 2 / (8.0 * ec_ghz)
        spectrum = transmon_spectrum(
            ej_ghz,
            ec_ghz,
            charge_offset=charge_offset,
            charge_cutoff=charge_cutoff,
            levels=levels,
        )
        spectrum_document = spectrum.as_dict()
        predicted_frequency = spectrum.transition_frequencies_GHz[0]
        predicted_anharmonicity_mhz = spectrum.anharmonicity_GHz * 1000.0
        results.append({
            "component_id": component.component_id,
            "target_frequency_GHz": float(target_frequency),
            "target_anharmonicity_MHz": float(target_anharmonicity_mhz),
            "parameter_derivation": "leading_order_transmon_approximation",
            "derived_EJ_GHz": ej_ghz,
            "derived_EC_GHz": ec_ghz,
            "predicted_frequency_GHz": predicted_frequency,
            "frequency_residual_MHz": (predicted_frequency - float(target_frequency)) * 1000.0,
            "predicted_anharmonicity_MHz": predicted_anharmonicity_mhz,
            "anharmonicity_residual_MHz": (
                predicted_anharmonicity_mhz - float(target_anharmonicity_mhz)
            ),
            "solver_converged": spectrum.converged,
            "spectrum": spectrum_document,
        })

    if not results:
        raise ValueError("chip specification contains no transmon components")
    return {
        "schema_version": 1,
        "analysis_type": "ideal_transmon_spectrum",
        "design_id": specification.design_id,
        "design_name": specification.name,
        "source_specification_digest": specification.digest(),
        "parameter_source": "synthetic_reference",
        "model_settings": {
            "charge_offset": charge_offset,
            "charge_cutoff": charge_cutoff,
            "levels": levels,
        },
        "results": results,
        "solver_status": (
            "converged" if all(item["solver_converged"] for item in results)
            else "not_converged"
        ),
        "scope": "ideal_single_transmon_circuit_model_not_coupled_system_or_em_or_fabrication_validation",
        "not_modelled": [
            "qubit-qubit coupling",
            "readout resonators and feedline",
            "loss, decoherence and drive dynamics",
            "fabrication variation and junction process",
            "electromagnetic and thermal fields",
            "foundry design rules",
        ],
    }


__all__ = ["analyze_reference_transmon_spectrum"]
