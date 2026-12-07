# Quenting Q10.1 — Lot, Wafer, Die and Package Genealogy

## Purpose

Q10.1 introduces a provider-neutral, append-only genealogy graph for traceability from received lots through wafer, die and package entities. It complements existing BOM, fabrication-plan, yield and reliability records without turning Quenting into a manufacturing execution system.

## Public API

- `ManufacturingEntity`: a lot, wafer, die, package, assembly, material or caller-defined other entity, with immutable-by-interface attributes, explicit parent IDs, creation actor/time, source reference and evidence classification.
- `GenealogyEvent`: a receipt, process, inspection, split, merge or packaging event with input/output entity IDs, actor/time, source reference, evidence class and attributes.
- `ManufacturingTraceabilityGraph`: append-only entity/event registration, parent/child lineage queries, per-entity event lookup, validation and deterministic JSON export/restore.
- `TraceabilityReport`: entity/event counts, root entities, and validation issues.
- Every exported graph has a canonical SHA-256 digest. Restore verifies the digest, schema and parent/event references.

## Traceability rules

- Parent entities must exist before a child is recorded. This makes lineage acyclic by construction.
- Entity and event identifiers are unique and append-only within a graph.
- Event inputs/outputs must exist; outputs of a transformation must descend from at least one declared input.
- Receipt events may have no inputs, but must declare output entities.
- Timestamps must include a timezone. Evidence classification and source references are caller-supplied; no evidence class is inferred.
- Root entities (e.g. supplier lots) are expected and are reported separately from validation issues.

## Boundaries

This is a local in-memory traceability model and portable evidence format. It does not provide multi-user concurrency, persistent database storage, authentication, digital signatures, supplier verification, equipment integration, MES synchronization or regulatory certification. SHA-256 detects changes relative to a stored digest; it does not prove who created the record or that source data are true.

## Validation

`tests/test_quenting_q10_1_lot_genealogy.py` covers sample-lot → wafer → die → package lineage, event provenance, append-only identifiers, unknown-parent/reference rejection, tamper detection and portable round trips.
