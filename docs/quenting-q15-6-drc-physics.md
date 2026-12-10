# Q15.6 — Process DRC and physics evidence integration

Status: **Implementation on draft PR #387; CI acceptance pending**

## Host-configured KLayout DRC

The project-backed Studio workflow can request the existing `run_klayout_drc` adapter against one exact saved GDSII export. The adapter receives only host-configured executable, rule-deck and output paths; the browser cannot submit shell fragments or arbitrary paths.

Required host configuration:

- `QUENTING_KLAYOUT_EXECUTABLE`
- `QUENTING_DRC_DECK_PATH`
- `QUENTING_DRC_OUTPUT_ROOT`
- `QUENTING_DRC_PDK_DIGEST`

The configured PDK digest must exactly match the saved PDK manifest. Otherwise the request is blocked before the executable is invoked. The deck file is hashed, and the run record binds that digest to the exact GDSII byte digest, layout digest and PDK identity/digest.

The KLayout adapter retains its `.lyrdb` report. Quenting stores report metadata in the list view and transfers report bytes only through the explicit DRC detail/download endpoint. Retained report output is bounded to 1.3 MB to fit the current project result store.

A non-zero process exit is recorded as failed even if a partial report exists. A zero exit means only that the deck process completed and emitted a report. It is not evidence of zero violations; the report must be interpreted against the process owner's acceptance criteria. No LVS flow is integrated.

## Physics model already available

The existing Studio/API exposes:
- ideal single-transmon charge-basis spectrum analysis against explicit synthetic target frequency and anharmonicity;
- deterministic EJ/EC parameter fitting against those same targets.

These are ideal circuit-model calculations. They are not coupled-chip simulation, geometry-derived parameter extraction, electromagnetic/thermal analysis, measured calibration or fabrication optimization.

## Evidence boundary

No real KLayout host execution or trusted foundry DRC deck is available in the current automated verification environment. Unit tests use a mocked runner. PDK source authenticity remains caller-declared. DRC execution and report storage are software integration capabilities, not foundry qualification. LVS, coupled-chip physics, EM, thermal and measured-data validation remain external or future integration gates.
