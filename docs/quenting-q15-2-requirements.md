# Q15.2 — Approved engineering requirements

Status: **Studio and API implementation on `quenting/q15-quantum-lifecycle-closure`; CI acceptance pending**

## Purpose

Q15.2 turns the Q14 draft case into a reviewable proposal for an explicitly selected reference design profile. Each candidate requirement starts pending. The user supplies the design name and accepts or rejects each requirement independently.

The first available profile is the approved project reference case: a provider-neutral two-qubit superconducting transmon design. The profile catalog is discoverable, but no profile is selected automatically.

## API

```python
from idiot import quenting

case = quenting.case(
    "Design a provider-neutral two-qubit superconducting quantum chip."
)

# Discover profiles; this does not select one.
profiles = quenting.available_reference_design_profiles()

# Select the reference profile explicitly.
# Capture discovery answers explicitly. Repeated answers are revisioned.
case.answer_discovery_question(
    "users_and_context", "Laboratory researchers and chip designers."
)

proposal = case.propose_reference_design(
    "two_qubit_transmon_reference"
)

# Supply the user-owned design name.
proposal.set_design_name("Northstar Q2")

# Review every proposal and record an explicit decision.
for item in proposal.requirements:
    print(item.requirement_id, item.title, item.description)
    # The application presents Accept / Reject controls.
    # No decision is made automatically.

proposal.accept("transmon_qubit_pair", actor="product_director")
proposal.accept("qubit_coupling_element", actor="product_director")
proposal.accept("individual_readout_resonators", actor="product_director")
proposal.accept("shared_readout_feedline", actor="product_director")
proposal.accept("readout_io_bond_pads", actor="product_director")

if proposal.ready_for_specification:
    approved_requirements = proposal.to_approved_specification()
```

The example decisions above are illustrative application calls, not preselected defaults. A proposal created by Quenting has no design name and every requirement is pending.

## Current reference-profile proposals

The profile presents the physical elements already represented by the Q13 reference generator:

- two superconducting transmon qubits;
- a qubit-to-qubit coupling element;
- one readout resonator per qubit;
- a shared readout feedline;
- explicit readout input/output interfaces and bond-pad intent.

These are design-intent candidates for this reference profile. They are not process-qualified dimensions or electrical targets. Frequency, coupling, material, substrate, junction-process, die-size and PDK values are not inferred by Q15.2.

## Decision semantics

- `pending`: no user decision exists.
- `accepted`: the latest recorded decision accepts the proposal.
- `rejected`: the latest recorded decision rejects the proposal.
- Every decision appends a timezone-aware timestamp, declared actor, rationale, proposal revision and unique decision ID.
- A later decision does not erase the earlier decision; the history is retained.
- A rejected required item blocks approval of this profile. It does not silently remove a required physical dependency.
- A named proposal with all decisions resolved and no rejected required item becomes `approved`.
- The actor is recorded as supplied by the caller; Q15.2 does not authenticate identity or enforce permissions.

## Output boundary

`to_approved_specification()` produces a digest-bound, JSON-compatible approved requirements document. It does not generate a `ChipSpecification`, circuit, netlist, layout, GDSII, simulation result or fabrication package. Those are downstream Q15.3–Q15.7 stages.

The local Studio interface is available at `/quenting/design-intake`. It provides objective entry, discovery answer capture, explicit reference-profile selection, a design-name field and independent Yes/No decisions for each proposal. The page uses the same public domain API described above; it does not invent a second requirements model. Discovery answers do not automatically create requirements. Each case answer, proposal name change and decision is persisted as a new immutable project-scoped result artifact, linked to its parent artifact. Earlier revisions remain available. The current Studio is local and single-user; the actor label is caller-declared and is not an authenticated identity.

## Acceptance tests

Focused tests cover explicit profile selection, discovery answer capture/history, pending defaults, required name and decisions, accept/reject behavior, blocking on rejected required requirements, append-only decision history, digest changes, serialization round-trip, project isolation, immutable snapshot persistence, Studio page/script delivery and rejection of unknown inputs.
