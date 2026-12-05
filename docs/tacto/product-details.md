# TACTO — Product Details Document

**Product name:** TACTO  
**Product category:** Product-engineering lifecycle and manufacturing-preparation workspace  
**Framework:** Purple Idiot  
**Implementation language:** Python-first  
**Current baseline:** Initial product-engineering baseline merged to `main`, 2026-12-05  
**Release context:** Purple Idiot 0.2.0 alpha  
**Document status:** Product definition for the implemented baseline

---

## 1. Product overview

TACTO is a structured workspace for managing the information and decisions involved in developing a physical or software-enabled product. It connects product definition, requirements, specifications, system architecture, components, engineering BOM, verification planning and records, lifecycle reviews, manufacturing planning, quality workflows, engineering change control, sourcing and procurement records.

TACTO is designed to reduce fragmentation between engineering disciplines. Rather than keeping requirements, architecture, BOM, test plans, supplier notes and manufacturing preparation in unrelated spreadsheets and documents, TACTO keeps linked product records in a consistent local workspace.

TACTO's current value is strongest in **product definition, engineering traceability, structured BOM preparation and development/manufacturing recordkeeping**. It can help a team take a product concept through an engineering definition and prepare the information needed for sourcing and pilot manufacturing. It does not independently design, simulate, test, certify or manufacture the product.

## 2. Relationship with Purple Idiot

Purple Idiot is the parent modular development framework and ecosystem. Its core runtime supplies lifecycle management, module registration and discovery, dependency ordering, provider registration, configuration and event services. Built-in framework capabilities include AI, Creative and FRS modules.

TACTO is a domain module within this framework:

- It is implemented in the Purple Idiot repository under `src/idiot/tacto`.
- It exposes the public entry point `from idiot import Tacto`.
- It is explicitly opt-in; it is not registered by default by `idiot.create()`.
- Its module service owns product-engineering operations and workspace access.
- It can be used programmatically or through the local Studio page at `/tacto`.

The distribution is named `purple-idiot`; the Python import namespace is `idiot`. TACTO is not a separate framework distribution. It is one product-engineering capability in the broader Purple Idiot ecosystem.

## 3. Product vision and positioning

**Vision:** Make disciplined product engineering accessible through a connected, understandable workflow that links what a product must do to how it is structured, sourced, verified and prepared for manufacture.

**Positioning:** A lightweight, offline-first product-engineering workspace for teams that need structured requirements, architecture, BOM, verification, manufacturing and sourcing records without starting with a large enterprise PLM/ERP deployment.

**Core proposition:** Keep product engineering information connected from product intent through architecture, BOM, verification, sourcing and manufacturing preparation.

### Intended users

- Product owners and product managers.
- Hardware and systems engineers.
- Electronics, mechanical and embedded/software engineers.
- Engineering programme managers.
- Sourcing and procurement coordinators.
- Manufacturing and industrialisation engineers.
- Quality and reliability engineers.
- Small product-development teams and independent hardware developers.

TACTO provides records and workflow structure. It does not replace the professional judgement, technical authority or statutory responsibilities of these users.

## 4. Problems addressed

Product teams commonly face fragmented information:

1. Requirements are separated from architecture and test planning.
2. Components in a BOM may not be traceable to system-level requirements.
3. Supplier information is copied across spreadsheets and becomes inconsistent.
4. Engineering BOM changes and purchasing actions can become mixed together.
5. Verification outcomes and evidence references are difficult to track over revisions.
6. Manufacturing findings, work instructions and pilot-lot records are disconnected from product design.
7. Quality issues and engineering changes are not always traceable to affected components or verification cases.

TACTO addresses these workflow and recordkeeping gaps through linked domain objects, revision histories and explicit human decisions.

## 5. Product objectives

### Primary objectives

- Define products, families, requirements and specifications.
- Decompose a product into subsystems and hardware/software architecture components.
- Prepare a structured, revision-aware engineering BOM.
- Link requirements to architecture and BOM records.
- Plan verification and retain operator-reported runs and evidence references.
- Define lifecycle gates and retain review decisions.
- Record DFM/DFA findings, manufacturing operations, work instructions, tooling, pilot lots and readiness reviews.
- Record NCR/CAPA and engineering change workflows.
- Maintain supplier contacts, BOM sourcing links, quotes, purchase orders, receipts and stock movements.
- Keep the initial experience local, understandable and dependency-light.

### Non-objectives

TACTO is not intended, in its current baseline, to replace CAD/EDA, PLM, ERP, MRP, MES, QMS, simulation software, test automation, warehouse systems, supplier portals or regulatory certification services.

## 6. Functional capability catalogue

| Capability | Current implementation |
|---|---|
| Product definition | Product identity, type, family, description and revisions |
| Requirements | Categorised requirements, priorities, status and verification method |
| Specifications | Typed scalar specification values, units, category and notes |
| Architecture | Hardware/software subsystems and architecture components |
| Traceability | Requirement links to subsystem, component and verification records |
| Engineering BOM | BOM items, quantities, units, designators, lifecycle, alternates and supplier-source metadata |
| BOM revisions | Sequential BOM revision history linked to product revisions |
| Verification planning | Cases, methods, procedures, acceptance criteria and plan revisions |
| Verification records | Append-only operator-reported runs and external evidence references |
| Lifecycle management | Concept, Feasibility, EVT, DVT, PVT and MP gates and human review decisions |
| Manufacturing planning | DFM/DFA assessments, operations, work instructions and tooling |
| Pilot production | Pilot-lot records pinned to product and BOM revisions |
| Production readiness | Criteria, findings, tooling and lot references with human decisions |
| Quality | NCR and CAPA records |
| Change control | Impact assessments, engineering change requests and controlled change orders |
| CRM | Workspace-local contact directory |
| Sourcing | Reusable contact-to-BOM supplier relationships |
| Inventory | Append-only stock movements and derived stock-position reports |
| Procurement | Supplier quote snapshots, same-currency comparison, PO lifecycle and goods receipts |
| User interface | Local Studio product-engineering workbenches |

## 7. Product workflow

The intended end-to-end workflow is:

1. **Define:** establish product identity, intended use, requirements and specifications.
2. **Architect:** create subsystems and components, and link them to requirements.
3. **Structure:** create BOM lines for the components and materials needed.
4. **Source:** record supplier relationships and manually entered quotations.
5. **Plan verification:** define test, analysis, inspection or demonstration cases and acceptance criteria.
6. **Develop and review:** record verification attempts, issues, lifecycle decisions and engineering changes.
7. **Prepare manufacturing:** record DFM/DFA findings, operations, work instructions, tooling and pilot lots.
8. **Procure and receive:** create local purchase orders, record goods receipts and reconcile inventory movements.
9. **Assess readiness:** record production-readiness criteria and human review decisions.

The workflow is connected by product IDs and cross-references, but TACTO does not automatically perform the physical or external business activities represented by those records.

## 8. Technical architecture

### 8.1 Purple Idiot runtime

The host application creates a Purple Idiot runtime and explicitly registers `Tacto()`. The runtime initializes the module and exposes the TACTO service through its module registry. Registration occurs before runtime startup.

### 8.2 TACTO domain and service

The TACTO module boundary is defined in `idiot.tacto`. The service facade creates domain records, exposes workspace operations and binds to the runtime lifecycle. Product aggregates validate references and supported mutations before persistence.

### 8.3 Workspace persistence

The initial workspace is file-backed:

- `workspace.json` — workspace manifest and schema marker.
- `products/` — one JSON document per product.
- Product and workspace data use schema version 1 in the current baseline.
- Product IDs are stable opaque identifiers.
- Product revisions and BOM revisions are retained as domain history.
- Writes use a temporary file, flush/fsync and replacement strategy.

There is no mandatory database service in the initial TACTO baseline. The workspace is local and single-user; it is not a concurrent multi-user database.

### 8.4 Studio interface

TACTO is available through the optional Purple Idiot Studio host at `/tacto`. Studio provides product selection/creation and workbenches for product definition, architecture, BOM, verification, lifecycle, manufacturing, quality/change control, CRM, sourcing and procurement.

Studio currently binds to loopback. It is a local development/authoring host, not a remotely secured multi-user application.

### 8.5 Integration boundaries

TACTO uses explicit records and references for external evidence and controlled documents. It does not bundle or operate external CAD/EDA, simulation, supplier, accounting, ERP, PLM, MES, warehouse or test-instrument systems.

## 9. Data and traceability model

The central aggregate is the product. It owns or references:

- Product requirements and specifications.
- Subsystems and architecture components.
- BOM revisions and BOM items.
- Verification cases, runs and evidence references.
- Lifecycle gates and reviews.
- Manufacturing assessments, operations, instructions, tooling, pilot lots and readiness reviews.
- NCR/CAPA records.
- Engineering change requests, impact records and change orders.

Workspace-level CRM and procurement records connect suppliers and quotations to product BOM items and stock movements. Engineering BOM revision history is distinct from procurement records. A quote or purchase order does not silently rewrite an engineering BOM revision.

## 10. Smartphone example: product structure

A smartphone programme demonstrates how TACTO can be used across hardware and software disciplines.

| Product subsystem | Example component classes |
|---|---|
| Compute | SoC, RAM, storage, PMIC |
| Display | AMOLED panel, touch controller, display driver |
| Power | Battery pack, charging IC, protection components |
| Camera | Camera modules, sensors, flash |
| RF and connectivity | Modem/RF components, antennas, Wi-Fi/Bluetooth |
| Audio | Speakers, microphones, codec |
| Mechanical | Frame, enclosure, buttons, seals, fasteners |
| PCB and assembly | Main board, flex circuits, connectors |
| Software and firmware | Boot firmware, kernel drivers, OS components |

The team creates requirements and specifications, decomposes the architecture, then creates BOM lines with quantity per device, unit, reference designator, lifecycle status and sourcing details. Supplier contacts and quotes are added separately. Verification and manufacturing records are linked back to the same product.

This example illustrates the workflow only. Exact part numbers, dimensions, interfaces, component quantities, costs, supplier status and compliance evidence must come from the actual engineering programme.

## 11. Security, governance and operating assumptions

- TACTO is local and single-user in the current baseline.
- Studio is loopback-only by default.
- No user identity, role-based permission system or approval authority is provided by TACTO itself.
- Reviewer/operator names are recorded as supplied values; they are not authenticated identities.
- External evidence and document URIs are references; TACTO does not validate the contents of the referenced files.
- Local JSON files are not encrypted by the TACTO workspace layer.
- The host team is responsible for operating-system permissions, backups, retention, access controls and secure storage.
- Network exposure requires authentication, authorization, CSRF protection and deployment hardening.

## 12. Current product boundaries

Not included in the completed baseline:

- CAD/EDA authoring, 2D/3D drawing, PCB layout or schematic capture.
- Simulation, electrical/mechanical analysis or automated design-rule checking.
- Physical test execution, instrument integration or automatic evidence validation.
- Product certification or regulatory submission.
- Live supplier inventory/pricing, supplier portal or supplier PO transmission.
- Invoices, accounting, tax, freight, landed cost, payments or stock valuation.
- Multi-level MRP, warehouse automation or external ERP/PLM/MES/QMS integrations.
- Authenticated multi-user roles, approval permissions or concurrent workspace transactions.
- Bulk workspace import/export and general destructive editing of all historical records.

## 13. Product status and delivery baseline

The initial TACTO product-engineering baseline is complete and merged into Purple Idiot `main`.

Merged delivery sequence:

- [PR #157](https://github.com/purple-idiot/purpleidiot/pull/157) — TACTO architecture foundation and Phases 1–9.
- [PR #159](https://github.com/purple-idiot/purpleidiot/pull/159) — verification and manufacturing workbenches.
- [PR #160](https://github.com/purple-idiot/purpleidiot/pull/160) — CRM, BOM supplier links and inventory ledger.
- [PR #161](https://github.com/purple-idiot/purpleidiot/pull/161) — supplier quotes, purchase orders and goods receipts.
- [PR #162](https://github.com/purple-idiot/purpleidiot/pull/162) — documentation and baseline closeout.

The post-merge workflow on commit `164cd5a3f70063e48d609ad99b6e38f45dc3260c` passed all five supported Python versions in [CI run #47537396339](https://github.com/purple-idiot/purpleidiot/actions/runs/47537396339).

This is an alpha development baseline, not a declaration of a public production release. No version bump, tag, PyPI publication or formal release was performed as part of the closeout.

## 14. Future product opportunities

The following are potential follow-on directions, not delivered commitments:

- Controlled editing/supersession of historical engineering records.
- Workspace import/export and structured reports.
- Multi-user identity, roles, review permissions and audit attribution.
- Richer BOM structures, approved manufacturer part catalogues and lifecycle alerts.
- Cost roll-up, configurable currencies and controlled landed-cost calculations.
- Engineering file attachments and integrations with CAD/EDA systems.
- Supplier communication and external procurement integration.
- Manufacturing execution, quality-system and ERP/PLM integrations.
- Project dashboards, readiness analytics and portfolio-level views.

Each opportunity requires its own design, threat review, implementation plan and acceptance criteria.

## 15. Related documents

- [TACTO User Guide](user-guide.md)
- [TACTO Detailed Project Report](detailed-project-report.md)
- [Purple Idiot architecture](../architecture.md)
- [Purple Idiot developer guide](../user-guide.md)
- [Product roadmap](../roadmap.md)
- [Master repository review register](../master-repository-review-register.md)

---

**TACTO is the product-engineering workspace. Purple Idiot is the modular framework that hosts and powers it.**
