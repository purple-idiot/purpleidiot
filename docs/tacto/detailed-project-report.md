# TACTO — Detailed Project Report (DPR)

**Project:** TACTO Product-Engineering Workspace  
**Parent framework:** Purple Idiot  
**Project type:** Python-first software product / opt-in framework module  
**Report status:** Baseline DPR  
**Baseline date:** 2026-12-05  
**Implementation status:** Initial product-engineering baseline merged; future enhancements remain subject to separate approval  
**Release context:** Purple Idiot 0.2.0 alpha

---

## 1. Executive summary

TACTO is a product-engineering workspace developed as an opt-in module of the Purple Idiot modular development framework. It is intended to help product teams organise the lifecycle from product definition through architecture, engineering BOM, verification records, manufacturing preparation, sourcing, procurement and goods receipt.

The initial baseline is implemented and merged into the Purple Idiot repository. It includes product requirements and specifications, hardware/software architecture, BOM and BOM revision history, verification plans and operator-reported runs, lifecycle gates and reviews, DFM/DFA, manufacturing operations and work instructions, tooling, pilot lots, production-readiness reviews, NCR/CAPA, engineering change control, CRM contacts, supplier links, inventory ledger, quote comparison, purchase orders and goods receipts. A local Studio interface is available at `/tacto`.

TACTO's principal benefit is the structured connection of engineering records that are often fragmented across documents and spreadsheets. It can be used to define a product, organise its design information, prepare a BOM and maintain the supporting records required for sourcing and manufacturing preparation.

The baseline is local, offline-first and single-user. It does not replace CAD/EDA, simulation, physical testing, product certification, a full PLM/ERP/MES/QMS platform or factory execution. Those boundaries are deliberate and must remain clear in any deployment or commercial representation.

## 2. Project background and rationale

Product development involves multiple disciplines and hand-offs. Requirements inform architecture; architecture informs component selection and BOM; BOM informs sourcing and procurement; verification evaluates requirements; manufacturing planning evaluates assembly and production readiness; quality and engineering change processes manage issues and revisions.

When these records are held in separate spreadsheets, documents and communication channels, teams can lose traceability, duplicate information, overlook revision dependencies or confuse an engineering BOM with a purchasing order.

The project establishes a lightweight structured workspace that keeps these records related without requiring a large enterprise deployment at the outset.

## 3. Project identity and ecosystem context

### 3.1 Purple Idiot

Purple Idiot is the parent Python-first modular development framework. Its core runtime provides module lifecycle, registration and discovery, dependency ordering, provider registration, configuration and event services. Other framework capabilities include AI, Creative and FRS modules.

### 3.2 TACTO

TACTO is a domain product hosted by Purple Idiot. It is explicitly opt-in and is not loaded by the default `idiot.create()` built-in module set. Its public entry point is `from idiot import Tacto`. The framework provides the runtime boundary; TACTO provides the product-engineering domain model, service and workspace workflows.

The distribution is `purple-idiot`; the Python import namespace is `idiot`. TACTO is not a separate distribution in the current baseline.

## 4. Project objectives

### 4.1 Primary objectives

1. Provide a structured product definition with requirements and specifications.
2. Capture hardware/software subsystem and component architecture.
3. Create a revision-aware engineering BOM linked to architecture components.
4. Maintain requirement-to-architecture/BOM/verification traceability.
5. Plan verification and record operator-reported outcomes and evidence references.
6. Record lifecycle gate definitions and human review decisions.
7. Organise manufacturing planning and production-readiness records.
8. Maintain NCR/CAPA and engineering change workflows.
9. Connect supplier contacts, BOM sourcing, quotes, POs, receipts and inventory movements.
10. Provide a local Studio interface and a Python API within Purple Idiot.

### 4.2 Success criteria for the initial baseline

- All defined TACTO phases and Studio workbenches in the baseline are merged into the framework's main branch.
- Product and BOM records persist in a versioned local workspace.
- Domain validation rejects invalid cross-references and invalid quantities before persistence.
- Revision and append-only records preserve the intended history for supported workflows.
- Procurement operations reconcile incoming and received quantities against PO lines.
- The package builds, installs and passes the repository CI matrix across supported Python versions.
- Documentation describes delivered capabilities and explicitly states deferred scope.

## 5. Scope

### 5.1 Delivered scope

| Work package | Delivered outcome |
|---|---|
| Phases 1–2 | Opt-in module lifecycle, product identity, requirements, specifications, local workspace and product revisions |
| Phase 3 | Product subsystems and hardware/software architecture components |
| Phase 4 | Structured BOM, supplier-source metadata, alternates and BOM revision history |
| Phase 5 | Verification cases, procedures, acceptance criteria and plan revisions |
| Phase 6 | Append-only operator-reported verification runs and external evidence references |
| Phase 7 | Concept/Feasibility/EVT/DVT/PVT/MP lifecycle gates and human reviews |
| Phase 8 | DFM/DFA, manufacturing operations, work instructions, tooling, pilot lots and production-readiness reviews |
| Phase 9 | NCR/CAPA, change-impact records, engineering change requests and change orders |
| Studio UI.1 | Local TACTO workspace shell and product/quality/change workflows |
| Studio UI.2 | Product definition, architecture, BOM, verification, lifecycle and manufacturing workbenches |
| Studio UI.3.1–3.4 | CRM contacts, BOM supplier links, inventory ledger and stock reports |
| Studio UI.3.5 | Supplier quote snapshots/comparison, purchase-order lifecycle and goods receipts |

### 5.2 Excluded scope

- CAD/EDA authoring, PCB layout, mechanical CAD and schematic capture.
- Electrical, mechanical, thermal, RF or manufacturing simulation.
- Automated physical testing, test equipment control or independent evidence verification.
- Product certification, regulatory submission or electronic signatures.
- Live supplier data, supplier portal, external PO dispatch or payment processing.
- Invoice/accounting, tax, freight, landed-cost calculations and stock valuation.
- Multi-level MRP, warehouse management hardware and factory execution.
- External PLM/ERP/MES/QMS integration.
- Authenticated multi-user collaboration, roles and approval permissions.
- Bulk workspace import/export and general edit/delete for every historical record.

## 6. Proposed solution and operating workflow

The solution organises product development as a connected sequence:

**Product definition → Requirements → Architecture → BOM → Sourcing → Verification → Lifecycle review → Manufacturing preparation → Procurement/receiving → Readiness review.**

The sequence is not a fully automated stage-gate engine. It is a recordkeeping and traceability workflow. Human owners decide whether a requirement, design, verification result or readiness criterion is acceptable.

### 6.1 Example programme: Aster One smartphone

The following fictional smartphone programme demonstrates the project workflow. It is an example only; it does not represent a selected or validated design.

1. Create the Aster One product record and define the product family and use case.
2. Capture requirements for display, compute, power, camera, connectivity, mechanical envelope, software, safety and manufacturing.
3. Define architecture subsystems: Compute, Display, Power, Camera, RF/Connectivity, Audio, Mechanical, PCB/Assembly and Software/Firmware.
4. Add components under each subsystem, linking them to requirements.
5. Create BOM lines with quantities, units, reference designators, lifecycle state and alternates.
6. Add supplier contacts and BOM supplier relationships.
7. Record quotations and compare offers only within the same currency.
8. Create local purchase orders and record partial/final goods receipts.
9. Define verification cases and record operator-reported runs and evidence references.
10. Record DFM/DFA assessments, manufacturing operations, work instructions, tooling and pilot lots.
11. Record lifecycle, quality and production-readiness reviews.

### 6.2 Illustrative smartphone BOM structure

| Subsystem | BOM family | Example line items |
|---|---|---|
| Compute | Main compute | Application processor, RAM, storage |
| Power | Power system | Battery pack, PMIC, charging/protection components |
| Display | Display assembly | AMOLED panel, touch controller, display driver |
| Camera | Camera assembly | Rear camera module(s), front camera, flash |
| RF/connectivity | Radio system | Modem/RF components, antennas, connectivity modules |
| Audio | Audio system | Speakers, microphones, audio codec |
| Mechanical | Enclosure | Frame, covers, buttons, seals, fasteners |
| PCB/assembly | Interconnect | Main PCB, flex circuits, connectors |
| Software/firmware | Software components | Boot firmware, device drivers, OS components |

The actual BOM must be produced from the selected architecture and engineering source files. Quantities, manufacturer part numbers, lifecycle status, alternates, costs, lead times and supplier selections must be verified by the programme's engineering and sourcing owners.

## 7. Technical solution architecture

### 7.1 Framework layer

Purple Idiot runtime hosts TACTO as an explicitly registered module. It owns lifecycle and module registry contracts.

### 7.2 Domain layer

TACTO domain records model products, requirements, specifications, subsystems, architecture components, BOM items, verification, lifecycle, manufacturing, quality, change control and procurement relationships. Product aggregates validate references before accepted mutations.

### 7.3 Service layer

The TACTO service is the application-facing facade for creating domain records, creating/opening workspaces and saving/loading products. The module binds the service to the Purple Idiot runtime lifecycle.

### 7.4 Persistence layer

The current workspace uses local JSON files:

- Versioned workspace manifest.
- Product documents under a products directory.
- Stable product identifiers.
- Product and BOM revision histories.
- Atomic-style temporary-file replacement for writes.

The baseline does not use a central database server. It is not designed for concurrent multi-user transactions.

### 7.5 Studio layer

The optional Studio host provides a local web interface and API routes for TACTO workbenches. It is loopback-bound by default and is intended for local use.

## 8. Implementation status and repository evidence

The initial development sequence was merged through the following pull requests:

| Pull request | Delivery |
|---|---|
| [#157](https://github.com/purple-idiot/purpleidiot/pull/157) | TACTO product-engineering architecture foundation and Phases 1–9 |
| [#159](https://github.com/purple-idiot/purpleidiot/pull/159) | Verification and manufacturing Studio workbenches |
| [#160](https://github.com/purple-idiot/purpleidiot/pull/160) | CRM, BOM supplier links and inventory ledger |
| [#161](https://github.com/purple-idiot/purpleidiot/pull/161) | Supplier quotes, purchase orders and goods receipts |
| [#162](https://github.com/purple-idiot/purpleidiot/pull/162) | Documentation and baseline closeout |

**Main branch baseline:** `164cd5a3f70063e48d609ad99b6e38f45dc3260c`.

**Post-merge verification:** [GitHub Actions run #47537396339](https://github.com/purple-idiot/purpleidiot/actions/runs/47537396339) completed successfully on the exact main commit. All five matrix jobs passed for Python 3.9, 3.10, 3.11, 3.12 and 3.13. The workflow included package builds and audits, clean installations, compilation, unit tests, import smoke tests and optional-extra/Studio asset checks.

No version bump, Git tag, formal release or PyPI publication was performed in this baseline closeout.

## 9. Feasibility assessment

### 9.1 Technical feasibility

**Assessment: Feasible for the defined baseline.** The module is implemented within the existing framework architecture, uses Python and local JSON persistence, and has passed the supported CI matrix. The scope is intentionally limited to engineering records and local workflow management.

Future multi-user, integration, CAD/EDA and automation capabilities require separate architecture and validation work.

### 9.2 Operational feasibility

**Assessment: Feasible for a small local team or individual engineering workspace.** A user can run the package and Studio locally, create product records and manage the documented workflow. Operational discipline is required for backups, external evidence storage, record ownership and review decisions.

The baseline is not suitable for concurrent multi-user production operations without additional security, transaction and governance capabilities.

### 9.3 Economic feasibility

The initial implementation is based on the existing Purple Idiot Python codebase and local file storage. The framework has no mandatory base runtime third-party dependencies. The current evidence does not establish a full implementation budget, support cost, hosting cost or commercial pricing model.

A reliable financial estimate must be prepared after defining:
- staffing and labour rates,
- desired future integrations,
- deployment and security requirements,
- support and maintenance obligations,
- test infrastructure and any third-party software/services,
- data migration and training requirements.

No unsupported currency amount is asserted in this report.

### 9.4 Commercial feasibility

TACTO addresses a recognisable need for structured engineering records, especially for small hardware/product teams that want a lighter starting point than a large enterprise system. Commercial viability, market size, willingness to pay, competitive positioning and support obligations have not been validated by the implementation baseline. These require customer discovery and pilot usage.

## 10. Resource and responsibility plan

A typical product programme using TACTO may involve:

| Role | Responsibility |
|---|---|
| Product owner | Product scope, priorities and programme decisions |
| Systems/product engineer | Requirements, architecture and cross-domain traceability |
| Electronics engineer | Electronic components, interfaces and electrical design validation |
| Mechanical engineer | Enclosure, fit, materials and mechanical validation |
| Firmware/software engineer | Software architecture, versions and software verification |
| Sourcing/procurement | Supplier contacts, quotations, PO and receipt records |
| Manufacturing engineer | DFM/DFA, operations, tooling and pilot-build planning |
| Quality/reliability engineer | Verification evidence, NCR/CAPA and quality review |
| TACTO administrator/developer | Workspace setup, backups, configuration and framework integration |

TACTO does not assign these roles automatically or enforce separation of duties. The programme organisation must appoint accountable owners.

## 11. Implementation and future work plan

The initial baseline is complete. The following is a proposed follow-on roadmap, not an approved schedule or committed delivery:

| Proposed workstream | Purpose | Priority consideration |
|---|---|---|
| Documentation and onboarding refinement | Improve adoption and consistent data entry | High |
| Workspace backup/export and reporting | Improve portability and programme reporting | High |
| Record correction/supersession | Preserve audit history while supporting controlled corrections | High |
| User identity and permissions | Support teams and reviewer accountability | Required before multi-user deployment |
| BOM enhancements | Improve structured assemblies, alternates and lifecycle management | Based on pilot feedback |
| CAD/EDA interchange | Connect engineering source artefacts and identifiers | Requires tool-specific requirements |
| Cost and sourcing analytics | Controlled cost roll-up and sourcing analysis | Requires currency/tax/freight policy |
| External PLM/ERP/MES integration | Connect existing enterprise systems | Requires customer/system selection |
| Deployment hardening | Secure hosted or networked deployments | Required before remote use |

Each workstream should have a separate design, acceptance criteria, test plan and explicit approval before implementation.

## 12. Risk register

| Risk | Impact | Mitigation / control |
|---|---|---|
| Incorrect or incomplete engineering data | Invalid BOM or unsafe design decisions | Require domain-owner review and external engineering validation |
| Confusion between recorded and verified evidence | False confidence in test status | Clearly label operator-reported records and evidence references |
| Stale supplier quotations | Poor sourcing decisions | Reconfirm quote validity with supplier before ordering |
| Cross-currency comparison errors | Misleading cost ranking | Compare within currency groups; no inferred FX conversion |
| Local workspace loss | Loss of engineering history | Back up the complete workspace and test restoration |
| Concurrent writes | Data corruption or lost updates | Operate as single-user until concurrency controls exist |
| Unauthorised access to Studio | Exposure or modification of product data | Keep loopback-only; add security before network exposure |
| Unauthenticated reviewer attribution | Weak accountability | Host organisation verifies identities outside current baseline |
| Scope overstatement | Users expect CAD/ERP/certification functions | Maintain explicit product boundaries in documentation |
| Integration complexity | Cost and schedule growth | Scope each external integration separately |

## 13. Quality assurance and acceptance

The completed baseline was validated through the repository's automated workflow on the exact merged main commit. All five Python matrix jobs passed.

For an operational pilot, acceptance should additionally include a representative product exercise:

1. Create a new workspace and product.
2. Enter a sample requirement and specification set.
3. Create subsystems and architecture components.
4. Build a structured BOM with quantities, units, designators and alternates.
5. Record supplier contacts and BOM sourcing links.
6. Enter quotes in at least two currencies and confirm comparisons remain currency-separated.
7. Create and issue a draft PO, record a partial receipt and complete the receipt.
8. Verify on-hand and incoming ledger projections.
9. Create verification cases and record pass/fail/blocked outcomes with evidence references.
10. Create manufacturing, quality and change-control records.
11. Close and reopen a backup copy of the workspace to confirm recoverability.
12. Review that the product team understands the difference between a TACTO record and an externally verified engineering or procurement action.

## 14. Budget framework

This DPR does not claim a validated project cost. The initial baseline is already implemented in the repository; future costs depend on the approved roadmap and operating model.

A subsequent budget should separate:

- **Software engineering:** feature design, implementation, review and maintenance.
- **Quality engineering:** automated tests, integration tests and release verification.
- **Security:** authentication, authorization, audit attribution and deployment hardening.
- **Infrastructure:** hosting, backups, monitoring and storage, if required.
- **Integrations:** CAD/EDA, PLM, ERP, MES, supplier and accounting systems.
- **Adoption:** onboarding, training, documentation and support.
- **Product engineering pilot:** actual hardware components, supplier samples, prototype fabrication and test equipment for a product such as Aster One. These are costs of the example product programme, not costs of TACTO software itself.

Hardware prototype costs must be estimated from an approved engineering BOM and current supplier quotations. They must not be conflated with the TACTO software budget.

## 15. Deliverables

### Delivered

- TACTO opt-in module integrated into Purple Idiot.
- Product definition, requirements and specification records.
- Hardware/software architecture and structured BOM.
- Verification planning and operator-reported execution records.
- Lifecycle gates and human review records.
- Manufacturing planning and readiness records.
- NCR/CAPA and engineering change-control records.
- CRM, supplier sourcing, inventory ledger, quote comparison, POs and goods receipts.
- Local TACTO Studio interface.
- Repository CI validation across Python 3.9–3.13.
- Product roadmap, changelog, developer guide and review register.

### Proposed future deliverables

Subject to separate approval: multi-user security, enhanced workspace portability, controlled historical correction, richer reporting, CAD/EDA and enterprise integrations, and hosted deployment capabilities.

## 16. Conclusion and recommendation

TACTO has achieved its initial objective: provide a connected, local product-engineering workspace within the Purple Idiot framework, capable of managing product definition, architecture, BOM preparation, verification records, manufacturing planning, sourcing and local procurement records.

The recommended next step is to use TACTO on one representative product programme—such as the illustrative Aster One smartphone workflow—while validating usability, data completeness, traceability, backup/restore and BOM quality with actual engineering owners.

The next development phase should be prioritised from pilot findings. Multi-user operation, external integrations, CAD/EDA connectivity and remote deployment should not be assumed to exist until they have been separately designed, implemented, tested and approved.

---

## 17. Reference documents

- [TACTO User Guide](user-guide.md)
- [TACTO Product Details](product-details.md)
- [Purple Idiot repository](https://github.com/purple-idiot/purpleidiot)
- [Purple Idiot architecture](../architecture.md)
- [Product roadmap](../roadmap.md)
- [Master repository review register](../master-repository-review-register.md)
- [Post-merge CI run #47537396339](https://github.com/purple-idiot/purpleidiot/actions/runs/47537396339)
