# Q7.1 — Technology-Neutral Netlist Foundation

Status: implementation and focused tests committed; full CI verification pending  
Scope: a versioned logical connectivity model for schematic/netlist workflows.

## Public API

- `NETLIST_SCHEMA_VERSION`: schema version for serialized logical netlists.
- `NetlistPin(name, direction, signal_type)`: named component pin; direction is input/output/inout/passive.
- `NetlistComponent(reference, kind, pins, properties)`: logical instance with a declared pin interface and finite JSON-compatible properties.
- `NetConnection(component, pin)`: a reference from a net to a component pin.
- `NetlistNet(name, connections, net_type)`: named connection joining component pins and top-level ports.
- `NetlistPort(name, direction, net_name)`: top-level input/output/inout interface.
- `Netlist(name, components, nets, ports)`: immutable versioned design document.
- `Netlist.validate()`: checks duplicate references, pin/net/port references, duplicate connections, multiple net assignment and minimum net connectivity. Unconnected pins are warnings.
- `Netlist.as_dict()`, `canonical_json()`, `digest()`, `from_dict()`: deterministic serialization, SHA-256 identity and strict schema round-trip.

## Design rules and validation boundary

Q7.1 checks logical structure only. It does not infer electrical behavior, impedance, voltage domains, timing, geometry, spacing, layers, enclosure, antenna rules, DRC/LVS, PDK compatibility or manufacturability. A passing report means only that the declared logical references and connectivity are internally consistent.

Component properties are finite JSON-compatible user metadata. The model does not prescribe a device library, symbol catalog, process technology or vendor. Net and component order are canonicalized for stable JSON and digest output; pin and connection order are canonicalized by their names/references.

## Tests

`tests/test_quenting_q7_1_netlist.py` covers valid connectivity, top-level ports, strict schema round-trip, insertion-order-independent canonical serialization, digest stability, missing component/pin/net references, underconnected nets, duplicate references/connections, multiple net assignments and invalid metadata/schema inputs.

## Next Q7 increments

- Q7.1 — technology-neutral logical netlist and interface model (this increment).
- Q7.2 — connect logical netlist instances to existing parametric physical placement and geometry records.
- Q7.3 — versioned PDK import contract and technology-layer metadata.
- Q7.4 — design-rule metadata and rule-deck provenance.
- Q7.5 — provider-neutral DRC/LVS adapter contracts and reproducible reports.
- Q7.6 — validated technology mapping and GDSII/OASIS export boundaries.
- Q7.7 — electromagnetic, optical, thermal and packaging analysis adapter contracts.
- Q7.8 — integrated physical-design/manufacturability release gate.

Q7.8 is the final numbered Q7 checkpoint; no Q7.9 is planned. A real PDK-backed fixture and independent sign-off remain external acceptance requirements for any technology-specific sign-off claim.

## Acceptance boundary

The schema reader rejects unknown/missing document fields and unsupported schema versions. Component properties reject non-finite numbers and non-JSON values. Validation reports structural errors separately from warnings for unused pins. The canonical representation and SHA-256 digest are stable across component/net/port insertion order.

This increment deliberately does not infer electrical behavior, voltage domains, impedance, current, timing, parasitics, pin electrical compatibility, device models or process-specific intent. Passing validation is not electrical verification, PDK compatibility, DRC/LVS or fabrication sign-off.
