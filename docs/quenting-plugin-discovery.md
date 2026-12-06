# Quenting Installed Plugin Discovery and Trust Lifecycle — Q3.6

Status: implementation submitted for review; acceptance depends on the pull-request CI matrix.

## Entry-point declaration

Third-party packages may declare plugins through Python package metadata:

```toml
[project.entry-points."idiot.quenting.platform_models"]
my-model = "my_quantum_plugin:plugin"
```

The entry point value is a Python import target. Listing it does not import that target.

## Discover without importing

```python
from idiot import quenting

catalog = quenting.PlatformPluginCatalog()
for candidate in catalog.discover():
    print(candidate.distribution, candidate.version, candidate.name, candidate.value)
```

Discovery reads entry-point declarations and distribution metadata only. It does
not call `EntryPoint.load()`, instantiate plugins, inspect plugin capabilities
or choose a platform. The returned metadata is not proof that the plugin works
or is compatible with a device.

## Explicitly approve and load

```python
# The application obtains approval from its own trust/review workflow.
candidate = user_selected_candidate
plugin = catalog.load(candidate, approved=True)

registry = quenting.PlatformModelRegistry()
registry.register(plugin)
```

Without explicit approval, `load` raises `PermissionError`. The host application
must make the approval decision; the boolean is an explicit acknowledgement,
not a cryptographic trust token.

**Security boundary:** loading an entry point imports and executes third-party
Python code in the current process. This API does not sandbox code, verify
signatures, install dependencies, review packages or isolate credentials. The
host application is responsible for package provenance, review, environment
isolation and trust policy. Do not load untrusted packages into a privileged
process.

## Platform and model selection

Discovery does not select or prioritize a platform. A package may publish
multiple model entry points, and multiple packages may target the same platform.
The application presents candidates and requires the user to select a specific
model ID after loading and registration. No default platform or automatic
fallback is introduced.

## Limitations

The entry-point declaration exposes distribution, version, name, group and import
target. It does not expose model capabilities without importing the plugin.
Capability inspection occurs only after explicit loading. Discovery does not
resolve dependencies, download packages, invoke solvers, connect hardware or
claim physical-model validation.
