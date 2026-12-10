# Q13 — Platform and Process Selection Report

Date: 2026-12-10  
Decision status: **Recommended path identified; no provider, foundry or fabrication process is locked.**

## Executive recommendation

Use a two-track validation plan:

1. **No-cost first hardware smoke test:** IBM Quantum Open Plan. It provides up to 10 minutes of quantum-computer runtime per month. This is enough to test Quenting's circuit submission, transpilation, measurement and result-ingestion path without committing money.
2. **Primary repeatable superconducting hardware target:** IQM Garnet through Amazon Braket. It is a 20-qubit superconducting transmon processor with a square-lattice topology, tunable couplers, native PRX single-qubit gates and CZ two-qubit gates. Its Braket endpoint is in `eu-north-1`.
3. **Open physical design and simulation base:** QPDK (gdsfactory Quantum RF PDK). Integrate it as an optional dependency rather than reimplementing its mature transmon, resonator, coupler, routing and simulation component library.
4. **Process-specific candidate, not yet selected:** TII QFoundry Process v1.2 PDK. It includes process documentation, KLayout technology files and a DRC macro for superconducting aluminum-on-silicon fabrication. However, public PDK availability does not establish external fabrication eligibility, pricing or foundry access. TII's announced QPU cloud service was initially available to TII partners.

A QPU execution pilot validates Quenting's software-to-hardware workflow. It does **not** validate that Quenting's own layout can be fabricated, nor that the tested QPU was fabricated from our GDS. Those are separate acceptance tracks.

## 1. Hardware access comparison

| Platform | Real hardware and architecture | Access and cost | Assessment |
|---|---|---|---|
| IBM Quantum | Superconducting quantum-computer fleet; use a selected backend and record its current calibration snapshot. | Open Plan: free, up to 10 minutes of runtime per month. Pay-as-you-go starts at $96/minute. | Best zero-cost first smoke test. Monthly runtime is limited; do not use paid minutes until the pilot is stable. |
| IQM Garnet via AWS Braket | 20-qubit superconducting transmons, square lattice, tunable couplers; native PRX and CZ gates. Device region: `eu-north-1`. The Braket SDK can submit to a QPU in any supported device region from a different working region; it automatically creates a session in the target device region. | $0.30 per task + $0.00145 per shot. 1,000 shots in one task is approximately $1.75, excluding S3 and other AWS charges. | Recommended paid reference target: compact transmon device, direct match to the two-qubit circuit pilot, on-demand access. |
| Rigetti Cepheus-1-108Q via AWS Braket | 108 superconducting transmons across twelve 9-qubit chiplets, with tunable and intermodule couplers; native RX/RZ/CZ. Device region: `us-west-1`. Pulse-level control is available. | $0.30 per task + $0.000425 per shot. 1,000 shots in one task is approximately $0.725, excluding other AWS charges. | Strong low-cost alternative, but the multi-chip architecture is more complex than needed for the first two-qubit test. |
| TII in-house QPUs | TII announced systems in the 5–25-qubit range based on its own superconducting devices and fabrication capability. | Cloud service launched in February 2026; initial access was for TII partners. No public self-service price or open registration was confirmed. | Regional collaboration opportunity, not a dependable self-service pilot until TII confirms partner eligibility. |

### Cost notes

- Amazon Braket lists no upfront charge for on-demand QPU use. Per-task and per-shot charges are separate from S3 storage, notebooks and other AWS services.
- Avoid dedicated reservations for this pilot: listed hourly rates are thousands of US dollars per hour.
- One task with 1,000 shots is used for the examples above. If a workload submits many separate circuits, the per-task charge applies to each task.
- AWS device availability, calibration and queue state must be checked immediately before a run; a catalog listing is not a guarantee that a particular calibration or queue slot will remain available.

## 2. Physical design and process options

### QPDK — recommended open component and simulation foundation

QPDK is an open-source, generic superconducting quantum RF PDK. Its public package includes parametric transmon cells, resonators, capacitors, couplers, routing, sample test chips, analytical models and examples for electromagnetic simulation.

Important constraints:

- Current QPDK release reviewed: v0.4.4.
- Requires Python >=3.12 and <3.15; its main dependency is gdsfactory 9.51.x.
- It can be installed as an optional package; it must not become a mandatory dependency of Quenting's Python 3.9–3.13 base installation.
- QPDK explicitly states that it has no table of design rules. It is a reusable generic process design kit, not a foundry-specific manufacturing process.
- Its FEM examples use external solver workflows such as Palace/Meep and commercial options such as HFSS/COMSOL. Installing QPDK alone does not install or license those solvers.

**Decision:** integrate QPDK components and models through an optional adapter, pin the version, and preserve the Quenting process-neutral specification as the source of truth. Do not describe a QPDK layout as foundry-ready.

### TII QFoundry — strongest process-specific candidate found

The public TII QFoundry PDK repository identifies:

- PDK v2.1 and QFoundry Process v1.2.
- KLayout/KQCircuits workflow; stated KQCircuits compatibility v4.7+.
- A single-layer superconducting aluminum process on float-zone intrinsic silicon, with a separate high-resolution Josephson-junction lithography step.
- Process parameters for junction modeling, substrate properties, CPW geometry and fabrication.
- KLayout DRC macros, including a QFoundry-specific deck. The documented flow uses negative cells for superconducting metal/etch geometry and requires QFoundry-specific layer, floor-plan, write-field and junction conventions; Quenting's generic positive-geometry GDS export cannot be submitted unchanged.

This is materially closer to a real process than generic QPDK. It is MIT-licensed and publicly inspectable, but **that does not establish a right to submit a design for fabrication**.

Before selecting QFoundry, TII must confirm:

1. Whether an independent company or individual developer can access its fabrication service or submit a design.
2. Whether the published v1.2 process and DRC deck are current and approved for external tapeout.
3. Accepted design format, layer mapping, die/frame/launcher rules and submission checklist.
4. Fabrication price, minimum lot, schedule, packaging and wirebonding charges.
5. NDA/IP terms, design ownership, publication restrictions and data handling.
6. Whether TII partner status is required, and how an external applicant can qualify.

**Decision:** keep TII QFoundry as the first process-specific outreach candidate, but do not freeze it as the Quenting target until these questions are answered.

## 3. Recommended pilot sequence

### Pilot A — zero-cost QPU software proof

- Create an IBM Quantum account and use the Open Plan.
- Run a two-qubit Bell-state preparation and measurement circuit.
- Record backend name, timestamp, calibration snapshot, transpiled circuit, shot count, counts, job ID and raw result.
- Import the result into Quenting as measured hardware evidence.
- Keep simulator output and measured QPU output in separate evidence classes.

Acceptance: Quenting submits a real circuit, retrieves the result and preserves provenance without presenting simulator output as measured data.

### Pilot B — repeatable superconducting QPU validation

- Use IQM Garnet via AWS Braket as the recommended paid target.
- Start with one task and 1,000 shots; estimated QPU task cost approximately $1.75 before AWS ancillary charges.
- Query device topology, native gate set and current calibration immediately before transpilation.
- Run the same two-qubit experiment and compare results against the simulator and IBM run.
- Add a hard spend cap in the AWS account before increasing shot count.

Acceptance: reproducible task submission, device calibration capture, result ingestion, and a comparison report with uncertainty and backend-specific gate mapping.

### Pilot C — physical layout and EM path

- Integrate QPDK as an optional dependency in a separate Python 3.12+ environment.
- Generate a two-transmon layout using QPDK's actual parametric cells and routing, not a hand-drawn approximation.
- Export GDSII, read it back with KLayout, and record the exact PDK/package revision and layer map.
- Run an actual EM workflow using a configured solver and retain mesh, boundary conditions, solver version, convergence diagnostics and extracted capacitance/coupling results.
- Do not infer capacitance, coupling or resonator frequencies from geometry unless an actual solver or validated extraction model produced them.

Acceptance: real component geometry, native GDSII, independent KLayout read-back and at least one converged solver result.

### Pilot D — process-specific DRC and fabrication access

- Ask TII QFoundry to confirm external access and the validity of its public Process v1.2 PDK.
- If accepted, map the Quenting geometry to the QFoundry-specific layer/process model, then run the official QFoundry DRC deck against the exact exported GDSII.
- Resolve all violations and have the process owner review the mask and junction design.
- Only after written acceptance should a fabrication quote and submission be treated as actionable.

Acceptance: a real process-specific DRC report and written process-owner acceptance. Fabrication and measured-device qualification remain separate gates.

## 4. Host readiness checklist

Quenting cannot inspect the user's Windows machine through the repository connection. The following host checks must be run locally before declaring the host ready.

- [ ] Windows 11: confirm Python 3.12 or 3.13 is installed for the optional QPDK environment.
- [ ] Run `python -m idiot.quenting.host_preflight` from the Quenting project environment and retain the JSON output.
- [ ] Configure a trusted QFoundry DRC deck path only after confirming that the GDS layer polarity and mask semantics match the exact QFoundry process revision.
- [ ] Create a separate virtual environment for QPDK/gdsfactory; do not change Quenting's base dependency set.
- [ ] Install KLayout and verify the executable can be called from a terminal.
- [ ] Install QPDK v0.4.4 and its KLayout technology; verify the package version and layer map.
- [ ] For QFoundry evaluation, install KQCircuits v4.7+ through KLayout's package manager and import the QFoundry technology.
- [ ] For the AWS pilot, create an AWS account, configure credentials, enable Braket in the target device region and create an S3 bucket in that same region.
- [ ] Set a spend limit/budget alert before the first paid QPU task.
- [ ] For IBM's free pilot, create an IBM Quantum account and confirm Open Plan access.

## 5. Selection decision

| Decision | Current status |
|---|---|
| First free QPU smoke test | **IBM Quantum Open Plan recommended** |
| Primary paid QPU target | **IQM Garnet via Amazon Braket recommended** |
| Low-cost alternative QPU | Rigetti Cepheus-1-108Q via Amazon Braket |
| Open component/EM design foundation | **QPDK v0.4.4 recommended as optional integration** |
| Process-specific PDK candidate | TII QFoundry Process v1.2 — pending external access confirmation |
| Foundry/fabrication partner | Not selected |
| Actual physical device corresponding to Quenting's reference layout | Not selected |
| Solver executable and host readiness | Not verified on the user's machine |

## Sources reviewed

- IBM Quantum plans: https://www.ibm.com/quantum/products
- Amazon Braket pricing: https://aws.amazon.com/braket/pricing/
- Amazon Braket device and region list: https://docs.aws.amazon.com/braket/latest/developerguide/braket-devices.html
- IQM Garnet: https://www.iqmacademy.com/qpu/garnet/
- Rigetti Cepheus on Braket: https://aws.amazon.com/blogs/quantum-computing/amazon-braket-launches-rigetti-cepheus-1-108q-superconducting-device/
- QPDK docs: https://gdsfactory.github.io/quantum-rf-pdk/
- QPDK process customization: https://gdsfactory.github.io/quantum-rf-pdk/customizing.html
- QPDK source: https://github.com/gdsfactory/quantum-rf-pdk
- TII QFoundry PDK: https://github.com/tii-qfoundry/PDK_QFoundry
- TII QPU cloud announcement: https://www.tii.ae/news/tii-launches-cloud-service-providing-access-house-quantum-processing-units
