"""Deterministic EJ/EC fitting against synthetic ideal-transmon targets."""
import math

from .chip_spec import ChipSpecification
from .physics_analysis import analyze_reference_transmon_spectrum
from .transmon_physics import transmon_spectrum


def _evaluate(ej_ghz, ec_ghz, charge_offset, charge_cutoff, levels):
    spectrum = transmon_spectrum(
        ej_ghz,
        ec_ghz,
        charge_offset=charge_offset,
        charge_cutoff=charge_cutoff,
        levels=levels,
    )
    return (
        (spectrum.transition_frequencies_GHz[0], spectrum.anharmonicity_GHz),
        spectrum,
    )


def _fit_one(target_frequency, target_anharmonicity, initial_ej, initial_ec,
             charge_offset, charge_cutoff, levels, tolerance_ghz, max_iterations):
    ej = float(initial_ej)
    ec = float(initial_ec)
    iterations = 0

    for iterations in range(max_iterations + 1):
        values, spectrum = _evaluate(
            ej, ec, charge_offset, charge_cutoff, levels
        )
        residual = (
            values[0] - target_frequency,
            values[1] - target_anharmonicity,
        )
        if max(abs(residual[0]), abs(residual[1])) <= tolerance_ghz:
            return ej, ec, spectrum, iterations, True, residual
        if iterations == max_iterations:
            break

        h_ej = max(abs(ej) * 1e-5, 1e-7)
        h_ec = max(abs(ec) * 1e-5, 1e-7)
        plus_ej, _ = _evaluate(ej + h_ej, ec, charge_offset, charge_cutoff, levels)
        minus_ej, _ = _evaluate(ej - h_ej, ec, charge_offset, charge_cutoff, levels)
        plus_ec, _ = _evaluate(ej, ec + h_ec, charge_offset, charge_cutoff, levels)
        minus_ec, _ = _evaluate(ej, ec - h_ec, charge_offset, charge_cutoff, levels)

        j00 = (plus_ej[0] - minus_ej[0]) / (2.0 * h_ej)
        j10 = (plus_ej[1] - minus_ej[1]) / (2.0 * h_ej)
        j01 = (plus_ec[0] - minus_ec[0]) / (2.0 * h_ec)
        j11 = (plus_ec[1] - minus_ec[1]) / (2.0 * h_ec)
        determinant = j00 * j11 - j01 * j10
        if not math.isfinite(determinant) or abs(determinant) < 1e-14:
            break

        delta_ej = (-residual[0] * j11 + j01 * residual[1]) / determinant
        delta_ec = (j10 * residual[0] - j00 * residual[1]) / determinant
        current_norm = max(abs(residual[0]), abs(residual[1]))
        step = 1.0
        accepted = False
        while step >= 1e-6:
            candidate_ej = ej + step * delta_ej
            candidate_ec = ec + step * delta_ec
            if candidate_ej > 0.0 and candidate_ec > 0.0:
                candidate_values, _ = _evaluate(
                    candidate_ej, candidate_ec,
                    charge_offset, charge_cutoff, levels,
                )
                candidate_norm = max(
                    abs(candidate_values[0] - target_frequency),
                    abs(candidate_values[1] - target_anharmonicity),
                )
                if candidate_norm < current_norm:
                    ej, ec = candidate_ej, candidate_ec
                    accepted = True
                    break
            step *= 0.5
        if not accepted:
            break

    values, spectrum = _evaluate(ej, ec, charge_offset, charge_cutoff, levels)
    residual = (
        values[0] - target_frequency,
        values[1] - target_anharmonicity,
    )
    return (
        ej, ec, spectrum, iterations,
        max(abs(residual[0]), abs(residual[1])) <= tolerance_ghz,
        residual,
    )


def optimize_reference_transmon_parameters(
    specification, *, charge_offset=0.0, charge_cutoff=16, levels=4,
    tolerance_GHz=1e-6, max_iterations=12,
):
    """Fit EJ/EC per transmon to synthetic f01 and anharmonicity targets.

    This is an ideal single-transmon parameter fit. It is not a physical
    fabrication optimization, coupled-chip simulation or EM optimization.
    """
    if isinstance(tolerance_GHz, bool) or not isinstance(tolerance_GHz, (int, float)) or not math.isfinite(tolerance_GHz) or tolerance_GHz <= 0:
        raise ValueError("tolerance_GHz must be finite and positive")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) or max_iterations < 1:
        raise ValueError("max_iterations must be a positive integer")

    initial_report = analyze_reference_transmon_spectrum(
        specification,
        charge_offset=charge_offset,
        charge_cutoff=charge_cutoff,
        levels=levels,
    )
    results = []
    for item in initial_report["results"]:
        target_frequency = item["target_frequency_GHz"]
        target_anharmonicity = item["target_anharmonicity_MHz"] / 1000.0
        (
            ej, ec, spectrum, iterations, converged, residual,
        ) = _fit_one(
            target_frequency,
            target_anharmonicity,
            item["derived_EJ_GHz"],
            item["derived_EC_GHz"],
            charge_offset,
            charge_cutoff,
            levels,
            float(tolerance_GHz),
            max_iterations,
        )
        results.append({
            "component_id": item["component_id"],
            "target_frequency_GHz": target_frequency,
            "target_anharmonicity_MHz": item["target_anharmonicity_MHz"],
            "initial_EJ_GHz": item["derived_EJ_GHz"],
            "initial_EC_GHz": item["derived_EC_GHz"],
            "optimized_EJ_GHz": ej,
            "optimized_EC_GHz": ec,
            "optimized_EJ_over_EC": ej / ec,
            "predicted_frequency_GHz": spectrum.transition_frequencies_GHz[0],
            "predicted_anharmonicity_MHz": spectrum.anharmonicity_GHz * 1000.0,
            "frequency_residual_MHz": residual[0] * 1000.0,
            "anharmonicity_residual_MHz": residual[1] * 1000.0,
            "iterations": iterations,
            "solver_converged": spectrum.converged,
            "target_fit_converged": converged,
            "spectrum": spectrum.as_dict(),
        })

    return {
        "schema_version": 1,
        "analysis_type": "ideal_transmon_parameter_fit",
        "design_id": specification.design_id,
        "design_name": specification.name,
        "source_specification_digest": specification.digest(),
        "parameter_source": "synthetic_reference",
        "model_settings": {
            "charge_offset": charge_offset,
            "charge_cutoff": charge_cutoff,
            "levels": levels,
            "tolerance_GHz": float(tolerance_GHz),
            "max_iterations": max_iterations,
            "optimizer": "finite_difference_newton_with_backtracking",
        },
        "results": results,
        "optimization_status": (
            "converged"
            if all(item["target_fit_converged"] and item["solver_converged"] for item in results)
            else "not_converged"
        ),
        "scope": "ideal_single_transmon_parameter_fit_not_coupled_chip_or_em_or_fabrication_optimization",
        "not_optimized": [
            "qubit-qubit coupling and coupler geometry",
            "readout resonators and feedline",
            "loss, decoherence and drive dynamics",
            "fabrication variation and junction process",
            "electromagnetic and thermal fields",
            "foundry design rules and physical layout",
        ],
    }


__all__ = ["optimize_reference_transmon_parameters"]
