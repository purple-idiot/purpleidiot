"""Explicit registration and user selection for platform-model plugins.

The registry manages plugin instances supplied by the application. It does not
auto-select a platform, import arbitrary code, or execute a model during lookup.
"""
from .device_model import DeviceDigitalTwin
from .platform_model import (
    PlatformModelCapabilities,
    PlatformModelPlugin,
    PlatformModelValidationReport,
    validate_platform_model_inputs,
)


class PlatformModelRegistry:
    """In-memory registry for explicitly installed platform-model plugins.

    Multiple plugins may target the same platform. Applications choose a
    concrete model by its model_id; the registry never chooses a default.
    """

    def __init__(self):
        self._plugins = {}

    def register(self, plugin, replace=False):
        """Register a structural plugin instance and return its capabilities."""
        if not isinstance(replace, bool):
            raise TypeError("replace must be a boolean")
        if not isinstance(plugin, PlatformModelPlugin):
            raise TypeError(
                "plugin must expose capabilities, validate(device), and evaluate(device)"
            )
        capabilities = plugin.capabilities
        if not isinstance(capabilities, PlatformModelCapabilities):
            raise TypeError("plugin.capabilities must be PlatformModelCapabilities")
        model_id = capabilities.model_id
        if model_id in self._plugins and not replace:
            raise ValueError("a plugin is already registered for model_id: {}".format(model_id))
        self._plugins[model_id] = plugin
        return capabilities

    def unregister(self, model_id):
        """Remove a registered plugin by its stable model identifier."""
        if not isinstance(model_id, str) or not model_id.strip():
            raise ValueError("model_id must be a non-empty string")
        try:
            return self._plugins.pop(model_id)
        except KeyError as exc:
            raise KeyError("no platform model registered for: {}".format(model_id)) from exc

    def get(self, model_id):
        """Return one plugin by exact model identifier."""
        if not isinstance(model_id, str) or not model_id.strip():
            raise ValueError("model_id must be a non-empty string")
        try:
            return self._plugins[model_id]
        except KeyError as exc:
            raise KeyError("no platform model registered for: {}".format(model_id)) from exc

    def list_models(self, platform=None):
        """Return declared capabilities in stable order, optionally filtered."""
        if platform is not None and (
            not isinstance(platform, str) or not platform.strip()
        ):
            raise ValueError("platform must be a non-empty string or None")
        capabilities = (
            plugin.capabilities for plugin in self._plugins.values()
            if platform is None or plugin.capabilities.platform == platform
        )
        return tuple(sorted(capabilities, key=lambda item: item.model_id))

    def select(self, model_id, device):
        """Select an explicitly named plugin after validating device compatibility.

        Selection does not evaluate the model. The application must call
        evaluate(device) separately after reviewing the validation report.
        """
        if not isinstance(device, DeviceDigitalTwin):
            raise TypeError("device must be a DeviceDigitalTwin")
        plugin = self.get(model_id)
        contract_report = validate_platform_model_inputs(plugin.capabilities, device)
        if not contract_report.valid:
            raise ValueError(
                "device is incompatible with model {}: {}".format(
                    model_id, ", ".join(contract_report.issues)
                )
            )
        plugin_report = plugin.validate(device)
        if not isinstance(plugin_report, PlatformModelValidationReport):
            raise TypeError(
                "plugin.validate(device) must return PlatformModelValidationReport"
            )
        if (plugin_report.model_id != plugin.capabilities.model_id
                or plugin_report.device_id != device.device_id):
            raise ValueError("plugin validation report identity does not match selection")
        if not plugin_report.valid:
            raise ValueError(
                "plugin rejected device for model {}: {}".format(
                    model_id, ", ".join(plugin_report.issues)
                )
            )
        return plugin

    def __len__(self):
        return len(self._plugins)
