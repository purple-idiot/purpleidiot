"""Independent runtime checks for the additive transmon consumer contract."""
import unittest
from dataclasses import dataclass

from idiot.quenting.transmon_contract import validate_transmon_spectrum


@dataclass(frozen=True)
class _Parameters:
    provenance: str = "synthetic test fixture"


@dataclass(frozen=True)
class _Spectrum:
    eigenenergies_GHz: tuple = (0.0, 5.0, 9.8)
    transition_frequencies_ghz: tuple = (5.0, 4.8)
    frequency_unit: str = "GHz"
    converged: bool = True
    convergence: tuple = ({"charge_cutoff": 8},)
    parameters: object = _Parameters()
    schema_version: str = "1.0"

    def as_dict(self):
        return {
            "schema_version": self.schema_version,
            "frequency_unit": self.frequency_unit,
            "eigenenergies_GHz": list(self.eigenenergies_GHz),
            "transition_frequencies_ghz": list(self.transition_frequencies_ghz),
            "converged": self.converged,
            "convergence": list(self.convergence),
            "parameters": {"provenance": self.parameters.provenance},
        }


class TransmonContractTests(unittest.TestCase):
    def test_accepts_traceable_converged_spectrum(self):
        result = _Spectrum()
        self.assertIs(validate_transmon_spectrum(result), result)

    def test_rejects_implicit_or_wrong_frequency_unit(self):
        with self.assertRaisesRegex(ValueError, "frequency_unit"):
            validate_transmon_spectrum(_Spectrum(frequency_unit="rad/us"))

    def test_rejects_unconverged_result(self):
        with self.assertRaisesRegex(ValueError, "converged"):
            validate_transmon_spectrum(_Spectrum(converged=False))

    def test_rejects_inconsistent_transition_count(self):
        with self.assertRaisesRegex(ValueError, "N-1"):
            validate_transmon_spectrum(_Spectrum(transition_frequencies_ghz=(5.0,)))

    def test_rejects_transition_not_matching_adjacent_energy_difference(self):
        with self.assertRaisesRegex(ValueError, "adjacent eigenenergy difference"):
            validate_transmon_spectrum(
                _Spectrum(transition_frequencies_ghz=(5.0, 4.7)))

    def test_rejects_unsupported_schema_version(self):
        with self.assertRaisesRegex(ValueError, "unsupported.*schema_version"):
            validate_transmon_spectrum(_Spectrum(schema_version="2.0"))

    def test_rejects_serialized_schema_mismatch(self):
        class Mismatch(_Spectrum):
            def as_dict(self):
                value = super().as_dict()
                value["schema_version"] = "2.0"
                return value

        with self.assertRaisesRegex(ValueError, "schema_version"):
            validate_transmon_spectrum(Mismatch())

    def test_mapping_inputs_receive_the_same_validation(self):
        payload = _Spectrum().as_dict()
        payload["transition_frequencies_ghz"] = [5.0, 4.7]
        with self.assertRaisesRegex(ValueError, "adjacent eigenenergy difference"):
            validate_transmon_spectrum(payload)


if __name__ == "__main__":
    unittest.main()
