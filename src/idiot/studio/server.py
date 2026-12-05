"""FastAPI host for the local Purple Idiot Studio UI."""

from __future__ import annotations

import logging
import socket
import threading
import webbrowser
from pathlib import Path

try:
    from fastapi import FastAPI
    from fastapi.responses import FileResponse, JSONResponse, Response
    from fastapi.staticfiles import StaticFiles
except ImportError as exc:  # pragma: no cover
    raise ImportError(
        "Purple Idiot Studio requires the optional dependencies. "
        "Install them with: pip install purple-idiot[studio]"
    ) from exc

from .workspace import StudioWorkspace
from .tacto import TactoStudioWorkspace
from ..creative import CharacterNotFoundError, CharacterRuntimeError

logger = logging.getLogger("idiot.studio")
_STATIC_DIR = Path(__file__).with_name("static")


def _error_payload(exc: Exception) -> dict:
    """Keep the concrete exception identity and its original message."""
    return {
        "detail": {
            "error": type(exc).__name__,
            "message": str(exc),
        }
    }


def create_app(data_dir=None, *, ai_service=None, visual_candidate_retention_seconds=7 * 24 * 60 * 60) -> FastAPI:
    """Create the local Studio API and UI without starting a server."""
    root = Path(data_dir).expanduser() if data_dir is not None else (
        Path.home() / ".purpleidiot" / "studio" / "default"
    )
    try:
        workspace = StudioWorkspace(
            root, ai_service=ai_service,
            visual_candidate_retention_seconds=visual_candidate_retention_seconds,
        )
    except (OSError, ValueError) as exc:
        raise RuntimeError(
            "Could not open the local Purple Idiot Studio workspace: {}".format(exc)
        ) from exc

    app = FastAPI(title="Purple Idiot Studio", version="0.2.0", docs_url=None, redoc_url=None)
    app.state.studio_workspace = workspace
    tacto_workspace = TactoStudioWorkspace(root / "tacto")
    app.state.tacto_workspace = tacto_workspace

    # HTTP status is transport metadata. The response always preserves the
    # concrete Python exception type and message for the Studio developer UI.
    @app.exception_handler(CharacterNotFoundError)
    async def character_not_found_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=404, content=_error_payload(exc))

    @app.exception_handler(CharacterRuntimeError)
    async def character_runtime_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=409, content=_error_payload(exc))

    async def input_error_handler(request, exc):
        logger.warning("%s: %s", type(exc).__name__, exc)
        return JSONResponse(status_code=400, content=_error_payload(exc))

    app.add_exception_handler(TypeError, input_error_handler)
    app.add_exception_handler(ValueError, input_error_handler)

    @app.exception_handler(Exception)
    async def unexpected_error_handler(request, exc):
        logger.exception("Unhandled Studio exception", exc_info=(type(exc), exc, exc.__traceback__))
        return JSONResponse(status_code=500, content=_error_payload(exc))

    @app.get("/health")
    async def health():
        return {"status": "ok", "application": "purple-idiot-studio"}

    @app.get("/api/project")
    async def get_project():
        return workspace.project_payload()

    @app.post("/api/characters")
    async def create_character(payload: dict):
        return workspace.create_character(payload)

    @app.post("/api/characters/{character_id}/open")
    async def open_character(character_id: str):
        return workspace.open_character(character_id)

    @app.post("/api/characters/{character_id}/proposals")
    async def create_proposal(character_id: str, payload: dict):
        return workspace.propose(character_id, payload)

    @app.post("/api/characters/{character_id}/visual-proposals")
    def create_visual_proposal(character_id: str, payload: dict):
        return workspace.create_visual_proposal(character_id, payload)

    @app.get("/api/characters/{character_id}/visual-proposals")
    async def list_visual_proposals(character_id: str):
        return workspace.list_visual_proposals(character_id)

    @app.get("/api/visual-candidates/{candidate_id}/preview")
    async def preview_visual_candidate(candidate_id: str):
        content, mime_type = workspace.visual_preview(candidate_id)
        return Response(
            content=content, media_type=mime_type,
            headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )

    @app.post("/api/visual-proposals/{proposal_id}/candidates/{candidate_id}/approve")
    def approve_visual_candidate(proposal_id: str, candidate_id: str):
        return workspace.approve_visual_candidate(proposal_id, candidate_id)

    @app.post("/api/visual-proposals/{proposal_id}/candidates/{candidate_id}/reject")
    def reject_visual_candidate(proposal_id: str, candidate_id: str):
        return workspace.reject_visual_candidate(proposal_id, candidate_id)

    @app.post("/api/visual-proposals/{proposal_id}/reject")
    def reject_visual_proposal(proposal_id: str):
        return workspace.reject_visual_candidate(proposal_id)

    @app.post("/api/visual-proposals/cleanup")
    def cleanup_visual_proposals():
        return {"expired_candidate_ids": workspace.cleanup_visual_proposals()}

    @app.get("/api/proposals/{proposal_id}/preview")
    async def preview_proposal(proposal_id: str):
        return workspace.preview(proposal_id)

    @app.post("/api/proposals/{proposal_id}/accept")
    async def accept_proposal(proposal_id: str):
        return workspace.accept(proposal_id)

    @app.post("/api/proposals/{proposal_id}/reject")
    async def reject_proposal(proposal_id: str):
        return workspace.reject(proposal_id)

    @app.post("/api/characters/{character_id}/restore")
    async def restore_version(character_id: str, payload: dict):
        return workspace.restore(character_id, payload.get("version"))

    @app.get("/api/tacto/products")
    async def tacto_products():
        return tacto_workspace.products()

    @app.post("/api/tacto/products")
    async def tacto_create_product(payload: dict):
        return tacto_workspace.create_product(payload)

    @app.get("/api/tacto/products/{product_id}")
    async def tacto_get_product(product_id: str):
        return tacto_workspace.get_product(product_id)

    @app.post("/api/tacto/products/{product_id}/requirements")
    async def tacto_add_requirement(product_id: str, payload: dict):
        return tacto_workspace.add_requirement(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/specifications")
    async def tacto_add_specification(product_id: str, payload: dict):
        return tacto_workspace.add_specification(product_id, payload)

    @app.put("/api/tacto/products/{product_id}")
    async def tacto_update_product_details(product_id: str, payload: dict):
        return tacto_workspace.update_product_details(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/subsystems")
    async def tacto_add_subsystem(product_id: str, payload: dict):
        return tacto_workspace.add_subsystem(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/architecture-components")
    async def tacto_add_architecture_component(product_id: str, payload: dict):
        return tacto_workspace.add_architecture_component(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/bom-items")
    async def tacto_add_bom_item(product_id: str, payload: dict):
        return tacto_workspace.add_bom_item(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/ncr")
    async def tacto_add_ncr(product_id: str, payload: dict):
        return tacto_workspace.add_ncr(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/capa")
    async def tacto_add_capa(product_id: str, payload: dict):
        return tacto_workspace.add_capa(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/change-requests")
    async def tacto_add_change_request(product_id: str, payload: dict):
        return tacto_workspace.add_change_request(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/change-requests/{request_id}/decision")
    async def tacto_decide_change_request(product_id: str, request_id: str, payload: dict):
        return tacto_workspace.decide_change_request(product_id, request_id, payload)

    @app.post("/api/tacto/products/{product_id}/change-orders")
    async def tacto_add_change_order(product_id: str, payload: dict):
        return tacto_workspace.add_change_order(product_id, payload)


    @app.post("/api/tacto/products/{product_id}/verification-cases")
    async def tacto_add_verification_case(product_id: str, payload: dict):
        return tacto_workspace.add_verification_case(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/verification-runs")
    async def tacto_add_verification_run(product_id: str, payload: dict):
        return tacto_workspace.add_verification_run(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/lifecycle-gates")
    async def tacto_add_lifecycle_gate(product_id: str, payload: dict):
        return tacto_workspace.add_lifecycle_gate(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/lifecycle-gate-reviews")
    async def tacto_review_lifecycle_gate(product_id: str, payload: dict):
        return tacto_workspace.review_lifecycle_gate(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/manufacturing-assessments")
    async def tacto_add_manufacturing_assessment(product_id: str, payload: dict):
        return tacto_workspace.add_manufacturing_assessment(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/manufacturing-operations")
    async def tacto_add_manufacturing_operation(product_id: str, payload: dict):
        return tacto_workspace.add_manufacturing_operation(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/work-instructions")
    async def tacto_add_work_instruction(product_id: str, payload: dict):
        return tacto_workspace.add_work_instruction(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/tooling")
    async def tacto_add_tooling_record(product_id: str, payload: dict):
        return tacto_workspace.add_tooling_record(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/pilot-lots")
    async def tacto_add_pilot_lot(product_id: str, payload: dict):
        return tacto_workspace.add_pilot_lot(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/production-readiness-reviews")
    async def tacto_add_production_readiness_review(product_id: str, payload: dict):
        return tacto_workspace.add_production_readiness_review(product_id, payload)

    @app.get("/tacto", include_in_schema=False)
    async def tacto_index():
        return FileResponse(_STATIC_DIR / "tacto.html")

    @app.get("/", include_in_schema=False)
    async def index():
        return FileResponse(_STATIC_DIR / "index.html")

    @app.get("/canvas", include_in_schema=False)
    async def canvas():
        return FileResponse(_STATIC_DIR / "canvas.html")


    @app.get("/api/tacto/contacts")
    async def tacto_contacts():
        return tacto_workspace.contacts()

    @app.post("/api/tacto/contacts")
    async def tacto_add_contact(payload: dict):
        return tacto_workspace.add_contact(payload)

    @app.get("/api/tacto/products/{product_id}/supply-chain/suppliers")
    async def tacto_supplier_links(product_id: str):
        return tacto_workspace.supplier_links(product_id)

    @app.post("/api/tacto/products/{product_id}/supply-chain/suppliers")
    async def tacto_add_supplier_link(product_id: str, payload: dict):
        return tacto_workspace.add_supplier_link(product_id, payload)

    @app.get("/api/tacto/products/{product_id}/supply-chain/stock")
    async def tacto_stock_report(product_id: str):
        return tacto_workspace.stock_report(product_id)

    @app.get("/api/tacto/products/{product_id}/supply-chain/movements")
    async def tacto_stock_movements(product_id: str):
        return tacto_workspace.stock_movements(product_id)

    @app.post("/api/tacto/products/{product_id}/supply-chain/movements")
    async def tacto_add_stock_movement(product_id: str, payload: dict):
        return tacto_workspace.add_stock_movement(product_id, payload)


    @app.get("/api/tacto/products/{product_id}/procurement/quotes")
    async def tacto_supplier_quotes(product_id: str, bom_item_id: str = None):
        return tacto_workspace.supplier_quotes(product_id, bom_item_id)

    @app.post("/api/tacto/products/{product_id}/procurement/quotes")
    async def tacto_add_supplier_quote(product_id: str, payload: dict):
        return tacto_workspace.add_supplier_quote(product_id, payload)

    @app.get("/api/tacto/products/{product_id}/procurement/quote-comparison/{bom_item_id}")
    async def tacto_compare_supplier_quotes(product_id: str, bom_item_id: str):
        return tacto_workspace.compare_supplier_quotes(product_id, bom_item_id)

    @app.get("/api/tacto/products/{product_id}/procurement/purchase-orders")
    async def tacto_purchase_orders(product_id: str):
        return tacto_workspace.purchase_orders(product_id)

    @app.post("/api/tacto/products/{product_id}/procurement/purchase-orders")
    async def tacto_create_purchase_order(product_id: str, payload: dict):
        return tacto_workspace.create_purchase_order(product_id, payload)

    @app.post("/api/tacto/products/{product_id}/procurement/purchase-orders/{order_id}/action")
    async def tacto_update_purchase_order(product_id: str, order_id: str, payload: dict):
        return tacto_workspace.update_purchase_order(product_id, order_id, payload)

    @app.post("/api/tacto/products/{product_id}/procurement/purchase-orders/{order_id}/receipts")
    async def tacto_receive_goods(product_id: str, order_id: str, payload: dict):
        return tacto_workspace.receive_goods(product_id, order_id, payload)

    @app.get("/api/tacto/products/{product_id}/procurement/goods-receipts")
    async def tacto_goods_receipts(product_id: str):
        return tacto_workspace.goods_receipts(product_id)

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
