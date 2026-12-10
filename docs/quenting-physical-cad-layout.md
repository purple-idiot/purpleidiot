# Quenting physical CAD preview scope

The current CAD path accepts a technology-neutral logical `Netlist`, explicit
`NetlistLayoutBinding` records, and a `QuantumChipLayout`. The placement
validator checks that every component is bound once. The geometry exporter
validates generic bounds, declared circular qubit footprints, explicit PDK
layer mappings and metadata; the built-in GDSII writer serializes the
validated preview geometry deterministically.

The generic layout report now also rejects proper interior crossings between
unrelated straight coupler centerlines. Links sharing a logical endpoint are
treated as intentional junctions. This is a coarse centerline check: it does
not account for coupler width, endpoint touches, collinear overlap, bends,
obstacles or routing clearance.

These checks are not foundry DRC or LVS. The package does not provide
technology-qualified device geometries, mask bias/OPC, vias, enclosure and
spacing rule evaluation, density/antenna checks, electrical connectivity
extraction, parasitic extraction, sign-off deck execution, or foundry approval.
An emitted GDSII stream is a deterministic software artifact from declared
preview geometry, not a fabrication-ready mask set.
