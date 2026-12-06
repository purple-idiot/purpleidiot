"""Synthetic example plugin for the Quenting platform plugin contract.

This plugin only copies one declared input value to a declared output. It is
an API/lifecycle demonstration, not a physical model or a prediction.
"""
from idiot import quenting


class SyntheticParameterPassthroughPlugin:
    """A configurable, deliberately non-physical example plugin.

    The caller must choose the platform and parameter contract explicitly.
    No platform is selected by default.
    """

    def __init__(
        self,
        model_id,
        platform,
        parameter_name,
        parameter_unit,
        output_name="passthrough_value",
        version="0.1.0",
    ):
        self.capabilities = quenting.PlatformModelCapabilities(
            model_id=model_id,
            version=version,
            platform=platform,
            required_parameters=(
                quenting.ParameterRequirement(parameter_name, parameter_unit),
            ),
            outputs=(quenting.ModelOutputSpec(output_name, parameter_unit),),
        )
        self.parameter_name = parameter_name
        self.output_name = output_name

    def validate(self, device):
        """Return the core contract report; no values are inferred."""
        return quenting.validate_platform_model_inputs(self.capabilities, device)

    def evaluate(self, device):
        """Return a synthetic pass-through result, not a physical prediction."""
        report = self.validate(device)
        if not report.valid:
            raise ValueError("device is incompatible: {}".format(", ".join(report.issues)))

        parameter = next(
            item for item in device.parameters
            if item.name == self.parameter_name and item.qubit is None
        )
        result = quenting.PlatformModelResult(
            model_id=self.capabilities.model_id,
            model_version=self.capabilities.version,
            device_id=device.device_id,
            platform=device.platform,
            outputs=(
                quenting.PlatformModelOutput(
                    self.output_name, parameter.value, parameter.unit
                ),
            ),
            diagnostics=(("example_kind", "synthetic_parameter_passthrough"),),
        )
        result_report = quenting.validate_platform_model_result(
            self.capabilities, device, result
        )
        if not result_report.valid:
            raise ValueError(
                "example plugin produced an invalid result: {}".format(
                    ", ".join(result_report.issues)
                )
            )
        return result
