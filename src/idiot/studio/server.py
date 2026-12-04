"""FastAPI host for the local Purple Idiot Studio UI."""

from __future__ import annotations

import socket
import threading
import webbrowser
from pathlib import Path

try:
    from fastapi import FastAPI, HTTPException
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "Purple Idiot Studio requires the optional dependencies. "
        "Install them with: pip install purple-idiot[studio]"
    ) from exc

from .workspace import StudioWorkspace
from ..creative import CharacterNotFoundError, CharacterRuntimeError

_STATIC_DIR = Path(__file__).with_name("static")


def create_app(data_dir=None) -> FastAPI:
    """Create the local Studio API and UI without starting a server."""
    root = Path(data_dir).expanduser() if data_dir is not None else (
        Path.home() / ".purpleidiot" / "studio" / "default"
    )
    try:
        workspace = StudioWorkspace(root)
    except (OSError, ValueError) as exc:
        raise RuntimeError("Could not open the local Purple Idiot Studio workspace: {}".format(exc)) from exc

    app = FastAPI(title="Purple Idiot Studio", version="0.2.0", docs_url=None, redoc_url=None)
    app.state.studio_workspace = workspace

    @app.get("/health")
    async def health():
        return {"status": "ok", "application": "purple-idiot-studio"}

    @app.get("/api/project")
    async def get_project():
        return workspace.project_payload()

    @app.post("/api/characters")
    async def create_character(payload: dict):
        try:
            return workspace.create_character(payload)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail={"error": type(exc).__name__, "message": str(exc)}) from exc

    @app.post("/api/characters/{character_id}/open")
    async def open_character(character_id: str):
        try:
            return workspace.open_character(character_id)
        except CharacterNotFoundError as exc:
            raise HTTPException(status_code=404, detail={"error": type(exc).__name__, "message": str(exc)}) from exc
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail={"error": type(exc).__name__, "message": str(exc)}) from exc

    @app.post("/api/characters/{character_id}/proposals")
    async def create_proposal(character_id: str, payload: dict):
        try:
            return workspace.propose(character_id, payload)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail={"error": type(exc).__name__, "message": str(exc)}) from exc

    @app.get("/api/proposals/{proposal_id}/preview")
    async def preview_proposal(proposal_id: str):
        try:
            return workspace.preview(proposal_id)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=404, detail={"error": type(exc).__name__, "message": str(exc)}) from exc

    @app.post("/api/proposals/{proposal_id}/accept")
    async def accept_proposal(proposal_id: str):
        try:
            return workspace.accept(proposal_id)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/proposals/{proposal_id}/reject")
    async def reject_proposal(proposal_id: str):
        try:
            return workspace.reject(proposal_id)
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/characters/{character_id}/restore")
    async def restore_version(character_id: str, payload: dict):
        try:
            return workspace.restore(character_id, payload.get("version"))
        except (TypeError, ValueError) as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/", include_in_schema=False)
    async def index():
        return FileResponse(_STATIC_DIR / "index.html")

    app.mount("/static", StaticFiles(directory=str(_STATIC_DIR)), name="static")
    return app


def _available_port(host: str = "127.0.0.1") -> int:
    """Ask the OS for an available local TCP port."""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def main() -> None:
    """Run Studio on loopback and open it in the default browser."""
    try:
        import uvicorn
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            "Purple Idiot Studio requires Uvicorn. "
            "Install them with: pip install purple-idiot[studio]"
        ) from exc
    host = "127.0.0.1"
    port = _available_port(host)
    url = "http://{}:{}".format(host, port)
    threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    print("Purple Idiot Studio is starting at {}".format(url))
    print("This server is only accessible from this computer. Press Ctrl+C to stop.")
    uvicorn.run(create_app(), host=host, port=port, log_level="info")


if __name__ == "__main__":  # pragma: no cover
    main()
