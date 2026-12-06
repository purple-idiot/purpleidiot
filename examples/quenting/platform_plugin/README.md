# Quenting platform plugin authoring example

This source-checkout example demonstrates the Q3.3 plugin contract and Q3.4
registry. It is deliberately synthetic: the plugin copies one declared input
value to an output with the same unit. It is not a solver, calibration method,
hardware adapter or prediction.

## Run

Install the project in editable mode from the repository root:

```bash
python -m pip install -e .
python -m examples.quenting.platform_plugin.run_example --platform neutral_atom
```

The `--platform` argument is required. The example has no default platform;
choose one explicitly from the CLI's supported choices. The named platform is
only a synthetic fixture for exercising the API.

## Lifecycle

1. Construct a `DeviceDigitalTwin` with explicitly sourced parameter data.
2. Instantiate `SyntheticParameterPassthroughPlugin` with the selected platform.
3. Register it with `PlatformModelRegistry`.
4. Discover it using `list_models()`.
5. Select it by exact model ID; the registry validates device compatibility.
6. Call `evaluate(device)` explicitly and inspect the result envelope.

## Authoring your own plugin

Copy `plugin_template.py` into your own package. Replace the placeholder
platform and parameter declarations with your user-configured contract. Add
model-specific validation, implement `evaluate`, validate the returned
`PlatformModelResult`, and document the reference datasets, assumptions,
uncertainty semantics and limitations. See
[the authoring guide](../../../../docs/quenting-plugin-authoring.md).

Do not register untrusted code automatically. The registry accepts plugin
instances supplied by the application; installation, imports, trust decisions
and lifecycle management remain application responsibilities.
