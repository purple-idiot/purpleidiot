# Q11.2 — Unified Quenting Studio workspaces

## Scope

Q11.2 adds a single project-aware Studio landing surface at `/quenting/studio`. The existing circuit/layout workbench remains available at `/quenting`; Studio home now links to the unified landing page.

The landing page provides:
- Local project listing and creation.
- Explicit project activation, metadata editing, archive/restore and revision history.
- Eight workspace entries: circuit, algorithms, physics/device models, pulse engineering, layout, laboratory, characterization and manufacturing/quality.
- Clear capability classification: interactive Studio UI versus Python API only.
- Project-context handoff from the dashboard to the existing workbench.

## Current workspace availability

| Workspace | Studio state | Current behavior |
| --- | --- | --- |
| Circuit & simulation | Interactive | Opens the existing local simulation workbench with project context |
| Chip layout | Interactive | Opens the existing generic geometry planner with project context |
| Algorithms | Python API | Identifies `idiot.quenting.algorithms`; no dedicated Studio editor yet |
| Physics & device models | Python API | Identifies provider-neutral physics APIs; no dedicated Studio editor yet |
| Pulse engineering | Python API | Identifies pulse APIs; no dedicated Studio editor yet |
| Laboratory | Python API | Identifies lab/instrument contracts; connected operation still requires explicit adapters |
| Characterization | Python API | Identifies characterization and analysis APIs; no dedicated Studio editor yet |
| Manufacturing & quality | Python API | Identifies genealogy/process/quality APIs; no dedicated Studio editor yet |

The UI never labels a Python API as an interactive workspace or a disconnected instrument as connected. Q11.3 will add result/evidence management; this milestone does not persist simulation outputs as project artifacts.

## Platform selection

Project platform metadata is optional. The workbench architecture selector has no preselected platform, and both simulation and layout requests require an explicitly selected supported platform. A project platform is copied into the selector only when it matches a supported option; users can change it.

## API

- `GET /api/quenting/studio/workspaces` returns the workspace capability directory.
- Project lifecycle operations use the Q11.1 `/api/quenting/projects` endpoints.
- Existing `/api/quenting/simulate` and `/api/quenting/layout` remain the interactive workbench APIs and now reject omitted/unsupported platform selection.

## Acceptance

- Serve the unified Studio page and JavaScript assets.
- Display all eight workspaces with accurate availability classification.
- Support project create/select/activate/archive/restore/edit and revision inspection through the page.
- Carry the active project ID into circuit/layout workbench navigation.
- Keep API-only domains visibly distinct from interactive UI.
- Reject simulation/layout requests without an explicit supported platform.
- Preserve the existing workbench route and the Creative/TACTO Studio areas.
