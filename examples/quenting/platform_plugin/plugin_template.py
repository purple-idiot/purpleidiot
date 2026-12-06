"""Copy this file into your plugin package and implement your model.

The platform and parameter contract are required constructor inputs. This
starter deliberately does not choose a default hardware family.
"""
from idiot import quenting


class YourPlatformModelPlugin:
    """Starter scaffold; the host application supplies its platform choice."""

    def __init__(
        self,
        platform,
        parameter_name,
        parameter_unit,
        output_name,
        model_id="your-org.your-model",
        version="0.1.0",
    ):
        self.capabilities = quenting.PlatformModelCapabilities(
            model_id=model_id,
            version=version,
            platform=platform,
            required_parameters=(
                quenting.ParameterRequirement(parameter_name, parameter_unit),
            ),
            outputs=(
                quenting.ModelOutputSpec(output_name, parameter_unit),
            ),
        )
        self.parameter_name = parameter_name
        self.output_name = output_name

    def validate(self, device):
        """Add model-specific checks after shared contract validation."""
        report = quenting.validate_platform_model_inputs(self.capabilities, device)
        if not report.valid:
            return report
        # TODO: validate model assumptions, parameter ranges, device revision,
        # reference-data applicability and any required calibration provenance.
        return report

    def evaluate(self, device):
        """Implement the model and return a PlatformModelResult."""
        report = self.validate(device)
        if not report.valid:
            raise ValueError("device is incompatible: {}".format(", ".join(report.issues)))

        # TODO: calculate declared outputs using documented model equations.
        # Preserve units, uncertainty semantics, source provenance and diagnostics.
        # Construct a PlatformModelResult and validate it with
        # quenting.validate_platform_model_result before returning it.
        raise NotImplementedError("implement your model evaluation")
