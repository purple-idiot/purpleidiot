# Purple Idiot Studio (local UI)

The first Studio increment provides a local dashboard and a Character Studio interface shell.

## Install and launch

Install the optional UI dependencies:

```bash
pip install "purple-idiot[studio]"
```

Start the local application:

```bash
purple-idiot-studio
```

The launcher binds only to `127.0.0.1`, selects an available port, and opens the local URL in the default browser. Stop it with Ctrl+C in the terminal.

## Current scope

- Dashboard navigation for Creative, Storyboards, Media Lab and Asset Library.
- Responsive dark Character Studio layout with prompt editor, preview placeholder and character inspector.
- Local health endpoint at `/health`.
- Static frontend assets included in the Python package.
- FastAPI and Uvicorn are optional; the core Purple Idiot install remains dependency-free.

## Not connected yet

This is a UI shell, not a completed character authoring workflow. Character creation, persistence, proposal preview/accept/reject, image generation providers, gallery assets and project selection are not wired to the Creative service yet. The preview area is deliberately a placeholder until the host controller is connected in a later increment.

The server is loopback-only by default. Do not change the bind address to expose it to a network without adding authentication and an explicit security review.
