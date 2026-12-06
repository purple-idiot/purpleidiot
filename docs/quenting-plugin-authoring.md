# Quenting Platform Plugin Authoring Guide — Q3.5

Status: **Verified and merged** in PR #187; CI run `47660263125` passed all ten jobs across Python 3.9–3.13, including packaging audits and MPS optional-extra tests.

## Design

Quenting core stays platform-agnostic. A plugin describes one model and its
capabilities; the application chooses the platform and exact model ID. There is
no framework-wide default, implicit fallback or automatic plugin import.

The public contract is structural. A plugin implements:

- `capabilities`: a `PlatformModelCapabilities` value.
- `validate(device)`: returns a `PlatformModelValidationReport`.
- `evaluate(device)`: explicitly computes and returns a `PlatformModelResult`.

Plugins do not need to inherit from a Quenting base class.

## Authoring workflow

1. **Create a separate Python package.** Keep provider dependencies optional and
   do not add vendor libraries to Quenting's core dependencies.
2. **Declare identity and scope.** Give the model a stable reverse-domain-style
   `model_id`, semantic version, explicitly selected supported platform,
   required/optional parameter requirements and output specifications.
3. **Preserve units.** The Q3.3 contract compares exact unit strings. Convert
   values only inside your model when a documented conversion is intentional;
   record the conversion and source units in diagnostics/provenance.
4. **Validate inputs.** Start with
   `quenting.validate_platform_model_inputs(capabilities, device)`, then add
   model-specific checks for parameter ranges, supported device revisions,
   reference-data applicability and assumptions. Return issues rather than
   silently substituting defaults.
5. **Evaluate only when requested.** Registry selection validates and returns
   the plugin; it does not call `evaluate`. The application invokes evaluation
   explicitly.
6. **Validate outputs.** Construct a `PlatformModelResult`, then call
   `quenting.validate_platform_model_result(capabilities, device, result)`.
   Reject invalid outputs. Preserve model/version/device identity, declared
   units, qubit scope, uncertainty semantics and JSON-safe diagnostics.
7. **Test independently.** Cover valid and invalid devices, missing parameters,
   unit/scope mismatch, unsupported revisions, boundary values, result identity,
   output declarations, uncertainty meaning and reference fixtures.
8. **Document evidence.** Distinguish synthetic fixtures, published reference
   data, user-supplied measurements and hardware observations. Cite source
   versions and conditions. Never claim experimental validation without
   independent comparison evidence.
9. **Register explicitly.** The host application installs/trusts the package,
   imports the plugin, calls `registry.register(plugin)`, lists available
   capabilities and asks the user to select a model ID.

## Minimal lifecycle

```python
from idiot import quenting
from my_platform_plugin import MyModel

registry = quenting.PlatformModelRegistry()
registry.register(MyModel(config=application_configuration))

for capabilities in registry.list_models():
    print(capabilities.model_id, capabilities.platform)

# The application obtains the device and chosen model ID from the user.
selected = registry.select(user_selected_model_id, device)
result = selected.evaluate(device)  # explicit; never implicit on selection
report = quenting.validate_platform_model_result(
    selected.capabilities, device, result
)
if not report.valid:
    raise ValueError(report.issues)
```

## Template and runnable example

- Copyable starter: `examples/quenting/platform_plugin/plugin_template.py`.
- Synthetic lifecycle example: `examples/quenting/platform_plugin/plugin.py`
  and `run_example.py`.
- The example requires an explicit `--platform` argument. It copies a synthetic
  input to an output and is not a physical model or prediction.
- Run from the repository root after `python -m pip install -e .`:
  `python -m examples.quenting.platform_plugin.run_example --platform photonic`.

## Packaging and trust boundary

The Q3.4 registry stores plugin instances explicitly supplied by the host. It
does not search entry points, dynamically import packages, download code,
resolve dependencies, manage credentials or sandbox untrusted plugins. Plugin
installation, code review, dependency isolation and user trust decisions belong
to the application/deployment. A future plugin catalogue can be designed
separately without changing the structural model contract.

## Q3.5 non-goals

No physical Hamiltonian, device solver, calibration fit, unit-conversion
framework, uncertainty propagation, hardware access or experimentally
validated reference model is included. The example uses synthetic data only.
