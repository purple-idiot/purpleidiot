"""FastAPI host for the local Purple Idiot Studio UI."""

from __future__ import annotations

import socket
import threading
import webbrowser
from pathlib import Path

try:
    from fastapi import FastAPI
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles
except ImportError as exc:  # pragma: no cover - exercised by installation docs
    raise ImportError(
        "Purple Idiot Studio requires the optional dependencies. "
        "Install them with: pip install purple-idiot[studio]"
    ) from exc


_STATIC_DIR = Path(__file__).with_name("static")


def create_app() -> FastAPI:
    """Create the Studio app without starting a server or opening a browser."""
    app = FastAPI(
        title="Purple Idiot Studio",
        version="0.1.0",
        docs_url=None,
        redoc_url=None,
    )

    @app.get("/health")
    async def health():
        return {"status": "ok", "application": "purple-idiot-studio"}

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
    except ImportError as exc:  # pragma: no cover - optional dependency guard
        raise ImportError(
            "Purple Idiot Studio requires Uvicorn. "
            "Install it with: pip install purple-idiot[studio]"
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
