# Quenting Q4.3 — Versioned Pulse Schedule Interchange

## Scope

Q4.3 adds a vendor-neutral JSON interchange representation for Quenting pulse schedules. It serializes absolute-time events, pulse parameters and optional Q4.1 sampled amplitude envelopes.

## Contract

- Schema identifier: `PULSE_SCHEDULE_SCHEMA_VERSION = 2`. Version 2 records the explicit `combine_same_qubit_drives` opt-in flag; version 1 remains importable and defaults this flag to false.
- `PulseSchedule.to_dict()` returns a JSON-compatible mapping.
- `PulseSchedule.to_json()` emits deterministic compact JSON with sorted keys and non-finite numbers disallowed.
- `PulseSchedule.from_dict()` and `from_json()` reconstruct the schedule through the same validation rules as normal API construction.
- Unknown or missing fields and unsupported schema versions are rejected. Same-qubit overlap validation is applied during import as well.

## Limits

This format is a Quenting-owned neutral interchange contract, not a vendor-specific schedule adapter or a claim of compatibility with any external control stack. It does not provide credentials, transport, hardware submission or calibration semantics. Schema version 1 contains pulse timing, target, amplitude, phase, detuning and optional sampled amplitude envelope only.
