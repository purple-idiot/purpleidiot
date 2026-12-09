# Q4.3 — Normalized Findings and Measurements

## Purpose

Q4.3 defines a domain-neutral representation for findings and numeric measurements emitted by verification providers. The normalized record provides consistent identifiers, severity categories, typed values and source references while retaining provider-native details for audit and domain interpretation.

## Contracts

- `NormalizedFinding` carries a stable finding ID, normalized code/severity/message, source references, native severity/code/message and a JSON-compatible native payload.
- Normalized severity is one of `critical`, `high`, `medium`, `low`, `info` or `unknown`. Native severity is preserved verbatim; this contract does not infer mappings from provider-specific labels.
- `VerificationMeasurement` carries a quantity, finite numeric value, explicit unit, source references and optional native quantity/value/unit plus native payload. No unit conversion or dimensional inference is performed.
- Both record types bind to an executed `VerificationExecutionRecord` by its ID and digest, exact check identity and exact target revision.
- `VerificationResultSet` groups findings and measurements for one exact execution, rejects cross-execution records and duplicate IDs, and canonicalizes item order for reproducible digests.
- Source references are required and unique within each record. Native provider fields and payload remain available alongside normalized fields.

## Trust and domain boundaries

The host/provider adapter supplies the result records and source references. UEIF validates shape, execution linkage and deterministic identity; it does not parse arbitrary provider logs, execute tools, fabricate source locations, or decide whether a finding is acceptable. TACTO and Quenting remain responsible for domain-specific severity interpretation, units, limits and engineering disposition.

A normalized severity is a classification label, not a safety certification. A numeric measurement is retained with its explicit unit; no implicit conversion is made. A result set is evidence associated with an execution, not independent proof that the underlying design is correct.

## Acceptance evidence

Focused tests cover native-field preservation, source references, unit retention, finite numeric validation, severity validation, exact execution binding, deterministic result-set ordering and digest identity, and rejection of unexecuted/cross-execution result records. Repository CI validates Python 3.9–3.13 and optional extras.

## Non-goals

- Provider-specific parser implementations or inferred severity mappings.
- Unit conversion, tolerance interpretation or engineering acceptance thresholds.
- Automatic log scraping or artifact access.
- Physical sign-off, certification or release approval.
