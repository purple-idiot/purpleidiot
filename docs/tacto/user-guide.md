# TACTO User Guide

**Document status:** Baseline user guide  
**Product:** TACTO, the product-engineering module of Purple Idiot  
**Repository:** [purple-idiot/purpleidiot](https://github.com/purple-idiot/purpleidiot)  
**Baseline:** Initial TACTO development baseline merged to `main` on 2026-12-05  
**Compatibility context:** Purple Idiot 0.2.0 alpha; Python 3.9–3.13 validated in CI

---

## 1. Purpose

TACTO helps a product team organise the engineering work that turns an idea into a defined, designed, documented and manufacturing-prepared product. It connects product requirements, specifications, architecture, components, a structured bill of materials (BOM), verification records, lifecycle reviews, manufacturing planning, quality records, engineering changes, supplier sourcing and procurement records.

TACTO is a product-engineering workspace, not a CAD package, electronics simulator, ERP, factory-control system or product-certification authority. It records engineering information, traceability, revisions and human decisions; specialist tools and accountable people remain responsible for design authoring, technical analysis, physical testing and release approvals.

This guide covers both the TACTO Studio workflow and the Python API. The worked example is a fictional smartphone programme called **Aster One**. Its component values are illustrative placeholders, not a validated design or purchasing recommendation.

## 2. TACTO and Purple Idiot

**Purple Idiot** is the Python-first modular development framework and ecosystem. Its core runtime manages application lifecycle, module registration and discovery, dependency ordering, provider registration, configuration and in-process events. Its built-in AI, Creative and FRS modules expose separate domain capabilities.

**TACTO** is an opt-in product-engineering module within Purple Idiot. It uses the framework's module lifecycle and public contracts, while owning its product-engineering domain model, service and workspace persistence.

Key distinctions:

- Distribution: `purple-idiot`; Python import namespace: `idiot`.
- TACTO public entry point: `from idiot import Tacto`.
- TACTO is not registered by `idiot.create()` by default. The host application explicitly registers it.
- TACTO can be used through its Python service or through the local Purple Idiot Studio interface.
- The initial TACTO workspace is local and file-backed; it does not require a database server or a live cloud service.

The wider Purple Idiot framework can host other modules without making TACTO a mandatory dependency of every application. See the [Purple Idiot repository](https://github.com/purple-idiot/purpleidiot), [framework architecture](../architecture.md), and [framework developer guide](../user-guide.md).

## 3. What you need

- Python 3.9 or newer. The repository's CI matrix validates Python 3.9, 3.10, 3.11, 3.12 and 3.13.
- The Purple Idiot package installed in the environment.
- A local directory for each TACTO workspace.
- For the browser interface, the optional Studio extra.

The base framework is designed to avoid mandatory third-party runtime dependencies. Studio is installed separately.

### Install from the repository

```bash
git clone https://github.com/purple-idiot/purpleidiot.git
cd purpleidiot
python -m venv .venv
```

Activate the environment:

**Windows PowerShell**
```powershell
.venv\Scripts\Activate.ps1
```

**Linux / macOS**
```bash
source .venv/bin/activate
```

Install the framework:

```bash
python -m pip install --upgrade pip
python -m pip install -e .
```

For the local browser-based Studio host:

```bash
python -m pip install -e ".[studio]"
purple-idiot-studio
```

The Studio host binds to loopback (`127.0.0.1`) and opens a local browser interface. Do not expose it to a network as-is.

## 4. Activate TACTO from Python

Create an application file such as `tacto_app.py`:

```python
from pathlib import Path

from idiot import Tacto, create

runtime = create()
runtime.register_module(Tacto())
runtime.start()

try:
    tacto = runtime.modules.get("tacto").service
    workspace = tacto.create_workspace(Path("workspaces/aster-one"))
    product = tacto.create_product(
        "Aster One",
        "smartphone",
        family="Aster",
        description="Illustrative smartphone product-development programme",
    )

    requirement = tacto.create_requirement(
        "Battery endurance",
        "The device shall meet the programme's agreed mixed-use endurance target.",
        category="performance",
        priority="high",
        verification_method="test",
    )
    product.add_requirement(requirement)

    specification = tacto.create_specification(
        "battery_capacity",
        5000,
        unit="mAh",
        category="power",
        notes="Illustrative target only; validate against the final product design.",
    )
    product.add_specification(specification)

    tacto.save_product(workspace, product)
finally:
    runtime.stop()
```

Run it:

```bash
python tacto_app.py
```

The normal runtime sequence is: create runtime, register TACTO, start runtime, use the service, save workspace records, and stop the runtime. Register modules before startup.

## 5. Create the product definition

Start by capturing the product identity:

- Product name and type.
- Product family.
- Description and intended use.
- Product requirements.
- Product specifications, including value, unit, category and notes.

Requirements should be clear, uniquely meaningful and capable of later verification. For example, avoid a vague requirement such as “good battery life”. Define a measurable statement and a verification method agreed by the engineering team.

Suggested Aster One requirement groups:

| Group | Example requirement |
|---|---|
| Performance | Defined mixed-use battery endurance |
| Display | Required display size, resolution and refresh behaviour |
| Compute | Processor performance and supported workloads |
| Connectivity | Cellular, Wi-Fi, Bluetooth and positioning requirements |
| Mechanical | Envelope, mass, ingress and durability targets |
| Camera | Image and video performance targets |
| Safety | Battery, thermal and electrical safety requirements |
| Software | OS, update, security and compatibility requirements |
| Manufacturing | Assembly, inspection and serviceability requirements |

These are planning categories. TACTO does not independently determine whether a requirement is technically achievable.

## 6. Build the architecture

Create product subsystems, then add hardware or software architecture components under the relevant subsystem. Components can store descriptions, manufacturer, part number, version, interfaces, attributes and linked requirement IDs.

Example subsystem/component sequence:

1. Create a **Display** subsystem.
2. Create a hardware component for the display panel.
3. Create a hardware component for the display driver IC.
4. Create a software component for the display driver.
5. Link each relevant component to the requirements it supports.

Python example:

```python
display = tacto.create_subsystem(
    "Display",
    "display",
    requirement_ids=(requirement.requirement_id,),
)
product.add_subsystem(display)

panel = tacto.create_architecture_component(
    "AMOLED display panel",
    "hardware",
    "display_panel",
    display.subsystem_id,
    manufacturer="Selected panel manufacturer",
    part_number="TBD",
    interfaces=("MIPI-DSI",),
    requirement_ids=(requirement.requirement_id,),
    attributes={"size_inch": 6.7, "resolution_class": "TBD"},
)
product.add_architecture_component(panel)
tacto.save_product(workspace, product)
```

Use real supplier/manufacturer identifiers only after they have been verified. Placeholder values such as `TBD` are useful during concept development but must not be mistaken for selected parts.

## 7. Prepare the BOM

A BOM line references an architecture component already present in the product. It records quantity, unit, optional reference designators, lifecycle status, notes, alternate item references and supplier-source metadata.

Example:

```python
supplier = tacto.create_bom_supplier(
    "Approved distributor candidate",
    supplier_part_number="TBD",
    lifecycle_status="active",
    unit_cost=None,
    currency="",
    lead_time_days=None,
)

bom_item = tacto.create_bom_item(
    panel.component_id,
    quantity=1,
    unit="each",
    supplier_sources=(supplier,),
    reference_designators=("DISP-001",),
    lifecycle_status="active",
    notes="Select exact panel after interface and mechanical validation.",
)
product.add_bom_item(
    bom_item,
    change_summary="Add display panel to the product BOM",
)
tacto.save_product(workspace, product)
```

BOM preparation sequence:

1. Complete enough architecture to identify the items to be purchased or manufactured.
2. Add one BOM line for each distinct component or material.
3. Enter quantity per product and a consistent unit of measure.
4. Add reference designators where applicable.
5. Record lifecycle status and alternates where justified.
6. Add supplier-source metadata when known.
7. Review quantities, duplicate designators, component links and alternates.
8. Save and review the BOM revision history.

A BOM is not automatically a validated manufacturing BOM. Check it with the responsible electrical, mechanical, firmware, manufacturing and sourcing engineers. TACTO validates its own data relationships and constraints; it does not check circuit correctness, pin compatibility, fit, tolerance stack-up, signal integrity, thermal performance or regulatory suitability.

## 8. Use TACTO Studio

Start the Studio host using the optional `studio` extra, then open **TACTO** from the local Studio home screen. The TACTO route is `/tacto`.

The main work areas are:

### Product definition
Create or select a product, then maintain its definition, requirements, specifications and product revisions.

### Architecture
Create subsystems and architecture components. Link them to requirements. The component form depends on an existing subsystem.

### Bill of materials
Create BOM lines from architecture components. Enter quantities, units, designators, lifecycle status, alternates and supplier-source details. The BOM editor becomes useful after architecture components exist.

### Verification
Create verification cases with method, objective, linked requirements, procedures and acceptance criteria. Record operator-reported runs and evidence references. Runs are append-only so a later attempt does not erase an earlier failure.

### Lifecycle
Define Concept, Feasibility, EVT, DVT, PVT and MP gates with entry and exit criteria. Record review decisions, reviewer attribution and rationale. TACTO stores the decision; it does not authenticate the reviewer or independently establish that evidence is valid.

### Manufacturing
Record DFM/DFA findings, manufacturing operations, work instructions, tooling, pilot lots and production-readiness reviews.

### Quality and engineering change
Record nonconformance reports (NCRs), corrective and preventive actions (CAPA), engineering change requests, impact assessments and controlled change orders.

### CRM, sourcing and procurement
The **CRM & ERP** workbench provides local contact records, BOM supplier links, inventory movements and reports, supplier quotation snapshots, purchase orders and goods receipts.

## 9. Supplier sourcing, quotes and procurement

Keep engineering BOM structure distinct from purchasing records.

- A BOM supplier source records sourcing information against an engineering BOM line.
- A CRM contact is a reusable workspace contact for a supplier, manufacturer, distributor or other organisation.
- A supplier quotation is a dated, manually entered offer snapshot.
- A purchase order is a local TACTO record created from selected quotations.
- A goods receipt records quantities received against an issued purchase order.

### Quote comparison

Record a quote against a BOM item and supplier contact. Capture supplier part number, unit price, currency, lead time, minimum order quantity, quote reference, validity date and notes.

Comparison ranks offers by unit price and then lead time **within each currency group only**. TACTO does not infer foreign-exchange rates, taxes, freight or landed cost. Validity dates are stored but do not automatically expire or revalidate a quote.

### Purchase orders

Create a draft PO from one or more active quotes. A PO is restricted to one supplier and one currency, and can contain at most one selected quote per BOM item. Issue a draft PO to post incoming quantities to the inventory ledger. Cancel a draft without inventory effects, or cancel an issued/partially received PO to reverse its outstanding incoming quantity.

PO states are draft, issued, partially received, received and cancelled. A PO is a local record; it is not sent to the supplier and is not a signed purchasing commitment.

### Goods receipt and stock

Receive against an issued or partially received PO. TACTO supports partial receipts and rejects receipt quantities above the outstanding PO-line quantity. Accepted receipts post stock receipt and incoming-quantity reduction movements. Stock reports derive on-hand, reserved, available and incoming quantities from ledger entries.

Units must match the BOM line unit; TACTO does not silently convert units. Manual inventory movements remain available for opening balances and movements not linked to a TACTO PO.

## 10. Smartphone worked example: Aster One

The following is an illustrative product structure, not a real component selection.

| Subsystem | Example architecture components | BOM planning notes |
|---|---|---|
| Compute | Application processor, PMIC, RAM, storage | Verify package, power, thermal and software compatibility |
| Display | AMOLED panel, touch controller, display driver | Verify mechanical stack, connector and display interface |
| Power | Battery cell/pack, charging IC, protection circuitry | Validate capacity, protection, charging and safety requirements |
| Camera | Main camera module, front camera, sensors | Confirm interfaces, optics, calibration and supply status |
| RF/connectivity | Cellular RF components, antennas, Wi-Fi/Bluetooth | RF design and certification remain external engineering tasks |
| Audio | Speakers, microphones, audio codec | Include acoustic and mechanical integration |
| Mechanical | Enclosure, frame, buttons, seals, fasteners | DFM/DFA and tolerance validation required |
| PCB/assembly | Main PCB, flex circuits, connectors | Use actual design outputs from ECAD and manufacturing engineering |
| Software | Boot firmware, kernel/driver components, OS packages | Track software components and versions where useful |

A practical sequence in TACTO is:

1. Create Aster One and define its target requirements.
2. Add subsystems such as Compute, Display, Power, Camera, RF, Audio and Mechanical.
3. Add the architecture components and link them to requirements.
4. Create BOM lines with quantity per phone, unit, designator and lifecycle status.
5. Add supplier sources and alternates after technical review.
6. Record supplier contacts and quotes in CRM & ERP.
7. Compare offers within each currency.
8. Create a draft PO when the sourcing decision is ready.
9. Record issue, receipt and stock movements.
10. Define verification cases, record actual operator-reported results, and use lifecycle/manufacturing reviews to document readiness.

The BOM quantities and sourcing decisions must be reviewed by the relevant engineering owners before procurement or production.

## 11. Data storage, backup and operating practice

A TACTO workspace is a local directory containing a versioned `workspace.json` manifest and a `products/` directory with one JSON document per product. The initial workspace and product document schema is version 1. Product records have stable opaque IDs and revision histories. Writes use a temporary file and replacement strategy to reduce the chance of a partially written product file.

Recommended operating practice:

- Keep one active writer for a workspace. The current baseline is not a concurrent multi-user system.
- Back up the complete workspace directory, not only an individual product file.
- Keep backup copies outside the active workspace.
- Test restoration periodically by opening a copy of the workspace.
- Keep external evidence files and controlled documents in their own managed storage; TACTO stores references to them.
- Do not treat a URI, checksum string or operator name as proof that an external file was inspected or that an operator was authenticated.

## 12. Important limitations

The current baseline does not provide:

- CAD/EDA drawing, schematic or PCB authoring.
- Mechanical CAD, simulation, electrical analysis or automated design-rule checking.
- Automated physical test execution, instrument control or evidence-file validation.
- Product certification or regulatory approval.
- Live supplier catalogue, inventory or pricing feeds.
- Supplier portal, email dispatch or external PO transmission.
- Invoice matching, accounting, tax, freight, landed-cost calculation or payment.
- Stock valuation, multi-level MRP or warehouse hardware integration.
- External PLM, ERP, MES or QMS synchronization.
- General edit/delete for every historical record, bulk workspace import/export, authenticated multi-user roles or approval permissions.

TACTO Studio is a local, loopback, single-user host. Network exposure requires a separately designed security layer, including authentication, authorization, CSRF protection and deployment hardening.

## 13. Further reading

- [TACTO Product Details](product-details.md)
- [TACTO Detailed Project Report](detailed-project-report.md)
- [Purple Idiot repository](https://github.com/purple-idiot/purpleidiot)
- [Purple Idiot architecture](../architecture.md)
- [Purple Idiot developer guide](../user-guide.md)
- [TACTO roadmap](../roadmap.md)
- [Master repository review register](../master-repository-review-register.md)

---

**TACTO — From product intent to engineering definition, BOM and manufacturing preparation.**  
**Built on Purple Idiot — Write less. Detect earlier. Fix faster.**
