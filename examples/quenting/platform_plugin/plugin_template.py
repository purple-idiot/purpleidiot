"""Copy this file to start a Quenting platform-model plugin.

Replace the TODOs with your model's documented inputs, implementation,
validation rules and reference-data checks. Never label synthetic output as
measured or physically validated.
"""
from idiot import quenting


class YourPlatformModelPlugin:
    """Starter scaffold; configure the platform explicitly in your own package."""

    def __init__(self):
        # TODO: choose a supported platform in your application/plugin config.
        # Do not hard-code a Quenting-wide default.
        self.capabilities = quenting.PlatformModelCapabilities(
            model_id="your-org.your-model",
            version="0.1.0",
            platform="REPLACE_WITH_USER_SELECTED_PLATFORM",
            required_parameters=(
                quenting.ParameterRequirement("replace_me", "replace_me"),
            ),
            outputs=(
                quenting.ModelOutputSpec("replace_me", "replace_me"),
            ),
        )

    def validate(self, device):
        """Add model-specific checks after the shared contract validation."""
        report = quenting.validate_platform_model_inputs(self.capabilities, device)
        if not report.valid:
            return report
        # TODO: validate model assumptions and reference-data applicability.
        return report

    def evaluate(self, device):
        """Implement the model and return a PlatformModelResult."""
        report = self.validate(device)
        if not report.valid:
            raise ValueError("device is incompatible: {}".format(", ".join(report.issues)))

        # TODO: calculate declared outputs using documented model equations.
        # Preserve units, uncertainty semantics, source provenance and diagnostics.
        # Return quenting.PlatformModelResult(...).
        raise NotImplementedError("implement your model evaluation")
