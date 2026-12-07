# Quenting Device Calibration Data — Q3.10

Status: versioned calibration-record persistence and provenance contract implemented; physical calibration accuracy is not claimed.

## Purpose

Q3.10 provides a provider-neutral, versioned data contract for measured calibration values. It preserves parameter identity, value, unit, uncertainty, measurement method, source and timezone-aware timestamp. It is usable without selecting a hardware vendor or connecting to a physical device.

## Public API

```python
from idiot.quenting import CalibrationRecord, CalibrationSet

records = CalibrationSet()
records.add(CalibrationRecord(
    parameter="t1",
    value=85.0,
    unit="us",
    uncertainty=2.0,
    method="exponential_decay_fit",
    source="laboratory measurement batch 2026-12-06",
    timestamp_utc="2026-12-06T08:00:00Z",
))
payload = records.as_dict()
restored = CalibrationSet.from_dict(payload)
latest_t1 = restored.latest("t1")
```

## Contract

- Calibration-set schema version is explicit (`1.0`); unknown versions fail closed.
- Each record requires a parameter name, positive finite value, explicit unit, non-negative finite uncertainty, method, source and timezone-aware timestamp.
- Serialization preserves the exact declared value, unit, uncertainty and provenance; no unit conversion or uncertainty reinterpretation occurs.
- Record order is retained during serialization and restoration; adding a new record does not overwrite prior records.
- `latest(parameter)` selects the record with the latest timestamp for that parameter.
- Record payloads reject missing or unexpected fields to avoid silently dropping provenance.

## Boundaries and limitations

- The current exponential fit remains a zero-offset, single-exponential log-linear fit and reports R-squared; it does not estimate confidence intervals or uncertainty of fitted parameters.
- Calibration records are data/provenance records, not proof that a device is calibrated or that a model is physically accurate.
- This increment does not infer missing values, convert units, execute experiments, connect hardware, or automatically mutate a `DeviceDigitalTwin`.
- Platform-specific calibration procedures and predictive validation remain separate, explicitly selected work.

## Q3.10 tests

The dedicated test suite covers record round-trip, strict schema fields, timezone validation, version rejection, insertion-order preservation, latest-record selection and type validation.
