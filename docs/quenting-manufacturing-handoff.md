# Quenting manufacturing handoff index

`build_manufacturing_handoff_manifest()` creates a deterministic review index
from a Q12 evidence bundle after `verify_reference_evidence_bundle()` passes.
It carries design identity, evidence classification, artifact media types and
SHA-256 digests into a concise handoff JSON document.

The manifest is an evidence index for engineering and manufacturing review. It
does not include a qualified mask set, process recipe, PDK mapping, materials
plan or MES/foundry submission. Physical qualification stays `not_established`,
foundry sign-off stays `blocked`, PDK selection stays `unselected`, and no
manufacturing submission occurs. A deterministic digest detects local content
changes; it does not authenticate a publisher or qualify a design.

The handoff uses existing Q12.1–Q12.6 software evidence and does not introduce
a new roadmap milestone. External process qualification and production release
still require independently supplied foundry, PDK and manufacturing evidence.
