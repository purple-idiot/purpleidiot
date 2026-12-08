# UEIF Q2.2 — Workbench Workspace and Project Onboarding

Status: Complete; merged in [PR #304](https://github.com/purple-idiot/purpleidiot/pull/304).
Prerequisite: Q2.1 architecture merged.
Implementation branch: `ueif/q2-2-workspace-onboarding`.

## Delivered surface

The existing Studio host gains an EDA Workbench at `/eda` and shared project APIs:

- `GET /api/eda/products/tacto` — list TACTO product sources.
- `GET /api/eda/projects` — list onboarded EDA projects.
- `POST /api/eda/projects/tacto` — onboard a TACTO product by `product_id`.
- `POST /api/eda/projects/quenting` — import a Quenting logical-netlist JSON document with explicit `design_id` and `revision`.
- `GET /api/eda/projects/{project_id}` — retrieve a project manifest and source identity.

The Studio home page links to the shared workbench. The page supports TACTO product selection, Quenting JSON file import, project listing and manifest inspection.

## Domain ownership and supported onboarding

### TACTO

The workbench loads the selected Product from the existing TACTO workspace and invokes `idiot.tacto.ueif`. It snapshots canonical product JSON bytes and stores the UEIF manifest. TACTO remains the source of truth; the EDA snapshot does not rewrite the Product.

### Quenting

The current Quenting Studio project registry stores project metadata and does not itself persist a canonical `Netlist` payload. Therefore Q2.2 does not misrepresent those metadata records as EDA-ready designs. The workbench accepts an explicit serialized Quenting logical-netlist document, validates it with `Netlist.from_dict` and the Quenting connectivity validator, then invokes `idiot.quenting.ueif`.

A future selector for saved Quenting netlists requires a domain-owned netlist persistence/source API. It is not inferred from unrelated project metadata.

## Storage and identity

- EDA state is isolated under the Studio root's `eda/` directory.
- Project manifests and source identity are stored in an atomic JSON registry.
- Canonical domain payload snapshots are content-addressed by SHA-256 under `eda/payloads/`.
- Manifests use an opaque `workspace://eda/payloads/{sha256}.json` reference; API responses never expose absolute filesystem paths.
- TACTO identity is Product ID plus its recorded design revision.
- Quenting identity is the supplied design ID plus revision.
- Re-onboarding identical source content for the same identity returns the existing EDA project.
- Reusing a source identity/revision with different bytes is rejected; the existing snapshot is not silently overwritten.
- Payload snapshots are capped at 2 MiB and verified by digest when read by trusted in-process services.

## Explicit non-goals

Q2.2 does not implement adapter registration/selection, job submission, background execution, artifact result downloads, evidence review, provider credentials, remote/cloud workspaces, or vendor integrations. Those remain later Q2 milestones.

## Acceptance criteria

1. TACTO Product onboarding creates a valid UEIF manifest and immutable payload snapshot.
2. Quenting import accepts only the declared netlist schema and requires successful logical-connectivity validation.
3. Project identity and source revision are preserved and duplicate onboarding is deterministic.
4. Different content cannot replace an already onboarded source revision.
5. Manifest and payload state survive Studio restart.
6. Project APIs return no absolute filesystem paths and reject unknown input fields.
7. Workbench UI and assets are served by the existing Studio host.
8. Existing Studio, TACTO and Quenting Q7 regression tests remain green.
9. Python 3.9–3.13 and MPS optional-extra CI pass.
