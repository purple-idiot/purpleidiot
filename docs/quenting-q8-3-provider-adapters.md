# Quenting Q8.3 — Multi-provider QPU Adapter Registry

Status: implementation in progress; no vendor integration is claimed by the provider-neutral registry alone.

## Product decision

Quenting supports a multi-provider ecosystem rather than a single selected vendor. IBM Quantum, Quantinuum, IonQ, AWS Braket, Azure Quantum, IQM, Rigetti, QuEra, OQC and future providers may coexist as independently installable adapters. This is an extensibility target list, not a claim that any named vendor adapter is bundled, configured, sandbox-tested or operational.

The Quenting core does not prefer a vendor. The host application or user explicitly registers available provider packages and selects both a provider and a device. A provider may be used only when its adapter is installed, configured and authorized.

## Public API

Exported from `idiot.quenting`:

- `QPU_PROVIDER_ADAPTER_SCHEMA_VERSION`
- `QPUProviderInfo` — stable provider ID, display name, adapter version, integration status and optional package/documentation metadata.
- `QPUDevice` — provider-owned device ID, availability declaration and typed Q8.1 capabilities.
- `QPUProviderAdapter` — async device-listing and explicit adapter-factory protocol.
- `QPUProviderRegistry` — explicit registration, listing, lookup, replacement, removal, device listing and runner creation.

## Selection and lifecycle

- Providers are registered explicitly by the host. There is no automatic entry-point loading or execution of third-party code.
- Duplicate registration fails unless the host explicitly requests replacement.
- Provider and device identifiers are exact, lowercase identifiers. No fuzzy matching is performed.
- Device listing is an explicit provider call and returns validated typed device records.
- Runner creation requires exact provider and device IDs. The returned Q8.1 `InstrumentAdapterRunner` is not connected.
- Connection, identification, configuration, execution, cancellation and disconnection remain explicit host actions through the Q8.1 lifecycle.
- Adapter capabilities must declare the exact selected provider and device. Mismatches fail closed.
- No default provider, device, region, account, queue or fallback is selected.
- Provider results continue through the shared typed Q8.1 measurement, provenance and execution-result contract; scheduling remains handled by Q8.2.

## Provider package strategy

Vendor SDKs remain optional dependencies in separate adapter packages. A provider package implements `QPUProviderAdapter`, declares its own SDK/API compatibility and provides contract tests. The Quenting core does not import vendor SDKs. A provider can be added without changing the core registry or another provider package.

The initial compatibility target includes IBM Quantum, Quantinuum, IonQ, AWS Braket, Azure Quantum, IQM, Rigetti, QuEra and OQC. Actual adapters are delivered independently as official API documentation, package compatibility and authorized sandbox/test access are verified. Provider status must distinguish not-configured, preview, sandbox-verified and unavailable states. A simulator or fake adapter is never labelled as a live provider.

## Security boundary

Provider configuration must contain non-secret settings and host-managed credential references, not raw secrets. Q8.3 does not implement a credential vault, authentication, secret rotation or audit ledger; those are Q8.5 responsibilities. Provider SDKs must not be loaded implicitly. Live submission remains subject to explicit Q8.1 authorization and safety declarations.

## Acceptance tests

`tests/test_quenting_q8_3_provider_adapters.py` covers multiple registered providers, explicit replacement and removal, typed device listing, malformed and cross-provider devices, exact selection, no implicit connection, invalid identifiers/configuration and provider/device mismatch rejection.

The Q8.3 release gate additionally requires optional provider packages to supply provider-specific contract tests and documented sandbox evidence before their status can be marked sandbox-verified. Live hardware execution is opt-in and separately evidenced. Core CI does not require vendor SDKs, credentials or hardware.

## Current limitations

This milestone establishes the multi-provider core contract and registration boundary. It does not bundle vendor SDKs or assert that the listed providers are currently connected or tested. Device-listing and runner creation require an explicitly registered provider implementation. Q8.4 will add simulator/vendor-sandbox hardware-in-the-loop validation; Q8.5 will harden credential references, least privilege, redaction and audit.


## Initial CI evidence

Latest-head PR CI run [#47833150009](https://github.com/purple-idiot/purpleidiot/actions/runs/47833150009) passed all ten jobs across Python 3.9–3.13 and all five MPS optional-extra jobs. Python 3.11 ran 1,364 repository tests (23 skipped), including all 16 focused Q8.3 provider-registry tests. Wheel/sdist package audits, clean-install checks and public import smoke tests passed. This validates the provider-neutral registry contract only; no vendor sandbox or physical QPU execution is claimed. Merge, post-merge CI and tracker deployment remain pending.
