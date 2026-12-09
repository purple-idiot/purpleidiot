# UEIF Q6.6 — Developer Guide and Samples

**Status:** In progress  
**Audience:** adapter authors and trusted host integrators.

This guide is the practical entry point for building, validating, distributing and integrating UEIF adapters. The Python SDK is the simplest in-process route. The language-neutral wire protocol is the optional route for implementations in C/C++, Rust, JavaScript or Dart.

## 1. Choose the integration boundary

| Situation | Recommended boundary |
|---|---|
| Python adapter, same trusted host process | AdapterBase and explicit AdapterRegistry registration |
| Third-party Python adapter package | AdapterDistributionService and administrator-approved local wheel |
| Adapter implemented in C/C++, Rust, JavaScript or Dart | ueif.adapter.v1 JSON Lines protocol behind a trusted host transport |
| Provider is an external EDA executable | Existing provider manifest and ProviderLifecycleService |
| Untrusted or remote adapter | Do not load directly; require a separately reviewed isolated host/runner boundary |

Do not add a foreign runtime or subprocess transport to UEIF core merely because a language is available. Select the boundary from a concrete integration requirement.

## 2. Python adapter quick start

Start from examples/eda_adapter/template.py. Implement the five EDAAdapter methods through AdapterBase:

- capabilities: immutable ToolCapabilities declaration.
- validate(request): side-effect-free provider-specific validation after calling the base validator.
- submit(request): submit a validated request and return a provider-scoped job ID.
- status(job_id): return a canonical UEIF job state.
- cancel(job_id): return a boolean indicating whether cancellation was accepted.

A minimal host registration is deliberately explicit:

    from idiot.eda import AdapterRegistry
    from my_adapter import MyAdapter

    registry = AdapterRegistry()
    registry.register(MyAdapter())

The registry does not import modules, scan packages or instantiate classes. The host owns adapter construction and trust decisions.

## 3. Validate before integration

Use the opt-in conformance evaluator with a disposable adapter and a non-production request:

    from idiot.eda import check_adapter_conformance

    report = check_adapter_conformance(adapter, disposable_request)
    if not report.passed:
        raise RuntimeError("adapter conformance failed: {}".format(report.failed_checks))

The evaluator invokes adapter methods and may cause side effects. It is not a sandbox, certification or hard-timeout mechanism. Run it in a test environment; process isolation and hard resource limits belong to the host.

## 4. Version compatibility

Use the stable UEIF API baseline and declare an inclusive same-major compatibility range for a distributed adapter. The host evaluates it before registration:

    from idiot.eda import negotiate_api_compatibility, UEIF_API_VERSION

    result = negotiate_api_compatibility(
        UEIF_API_VERSION, "1.0.0", "1.2.0"
    )
    if not result.compatible:
        raise RuntimeError(result.reason)

API compatibility is distinct from the serialized contract schema version, adapter version and EDA tool version. Do not infer compatibility from package version numbers.

## 5. Distribute a Python adapter

Q6.4 uses administrator-approved local wheel files. The trusted host stages a wheel, reviews its provenance/license, computes SHA-256, and constructs an AdapterDistributionManifest. The service verifies the wheel metadata and digest, creates a one-use plan and requires host-owned authorization/admin callbacks plus a durable audit sink.

    from idiot.eda import AdapterDistributionManifest, AdapterDistributionService

    manifest = AdapterDistributionManifest(
        adapter_id="vendor.adapter",
        distribution_name="vendor-eda-adapter",
        distribution_version="1.4.0",
        wheel_filename="vendor_eda_adapter-1.4.0-py3-none-any.whl",
        sha256="<64-character lowercase SHA-256 digest>",
        minimum_ueif_api="1.0.0",
        maximum_ueif_api="1.0.0",
    )

    service = AdapterDistributionService(
        package_root="/srv/ueif/approved-wheels",
        manifests=[manifest],
        authorize_install=trusted_admin_approval_callback,
        is_admin=trusted_admin_check,
        audit_store=durable_audit_store,
    )
    plan = service.plan_install("vendor.adapter")
    result = service.install(plan["plan_id"])

The callback names above represent trusted host functions; they must not be supplied by a project, model or browser request. Installation is not adapter activation. A successful result is installed_unverified. The host separately reviews and explicitly constructs/registers the adapter instance. Updates require a new approved wheel, manifest and explicit plan.

## 6. Foreign-language adapter route

The wire contract is documented in docs/ueif-q6-5-language-interoperability.md and machine-readable at schemas/ueif-adapter-wire-v1.schema.json.

A minimal Node.js synthetic example is in examples/eda_adapter/wire/javascript/adapter.mjs. It demonstrates initialize, submit, status, cancel and shutdown using only Node.js built-ins. It does not run an EDA tool and is not a production adapter.

The host must:
1. configure the exact runtime executable and adapter entry point;
2. start it only from an explicit trusted host action;
3. enforce time, memory, output and process-count limits;
4. exchange bounded JSON Lines messages and correlate response IDs;
5. terminate/reap the process on timeout, malformed protocol or host shutdown;
6. validate the handshake and API range;
7. run conformance in a disposable environment; and
8. explicitly authorize and register the resulting adapter.

The wire validator does not implement any of these process-management responsibilities.

## 7. Release checklist

- [ ] Adapter identity and version are stable and declared.
- [ ] Supported operations and media types are accurate.
- [ ] UEIF API compatibility range is tested.
- [ ] Validation rejects unsupported requests before provider side effects.
- [ ] Submit/status/cancel semantics match the UEIF lifecycle.
- [ ] Conformance tests pass using disposable fixtures.
- [ ] Package provenance, license and wheel digest are reviewed.
- [ ] Installation requires administrator approval and audit.
- [ ] No automatic import, entry-point scan or adapter registration is added.
- [ ] Runtime execution is host-configured and bounded.
- [ ] Provider success is not presented as physical sign-off or product certification.

## 8. Common failure modes

- A passing handshake is not proof that an adapter behaves correctly.
- A passing conformance run is not a sandbox or security certification.
- A package being installed does not mean its adapter is trusted, imported, registered or available.
- A provider version probe is not a live EDA smoke test.
- A successful adapter job is not physical design sign-off, foundry approval or certification.
- Never place secrets, arbitrary executable paths, shell fragments or credentials in adapter manifests or wire messages.
