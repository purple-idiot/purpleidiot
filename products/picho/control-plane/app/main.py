"""Picho Hosting control-plane service for PH-01, PH-02 and PH-03."""

import os
from pathlib import Path
from uuid import UUID

import psycopg
from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.auth import (
    TOKEN_TTL_SECONDS,
    auth_config,
    authenticate_bootstrap_user,
    current_identity,
    issue_access_token,
)
from app.deployments import create_deployment, get_deployment, list_deployments
from app.schemas import DeploymentRequest

app = FastAPI(
    title="Picho Hosting Control Plane",
    version="0.3.1",
    description=(
        "Picho infrastructure control plane. Deployment intents can be recorded; "
        "customer workload provisioning is not enabled."
    ),
)


class TokenRequest(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: str = Field(min_length=1, max_length=1024)


def database_is_ready() -> bool:
    """Return whether PostgreSQL accepts a simple query."""
    try:
        with psycopg.connect(
            host=os.getenv("PGHOST", "127.0.0.1"),
            port=int(os.getenv("PGPORT", "5432")),
            dbname=os.getenv("PGDATABASE", "picho"),
            user=os.getenv("PGUSER", "picho"),
            password=os.getenv("PGPASSWORD", ""),
            connect_timeout=2,
        ) as connection:
            connection.execute("SELECT 1")
    except (psycopg.Error, ValueError):
        return False
    return True


@app.get("/health/live", tags=["health"])
def liveness() -> dict[str, str]:
    """Process liveness; intentionally independent of external dependencies."""
    return {"status": "ok", "service": "picho-control-plane"}


@app.get("/health/ready", tags=["health"])
def readiness() -> dict[str, str]:
    """Readiness requires a successful PostgreSQL connectivity check."""
    if not database_is_ready():
        raise HTTPException(status_code=503, detail="database_unavailable")
    return {"status": "ready", "service": "picho-control-plane"}


@app.get("/api/v1/platform", tags=["platform"])
def platform_info() -> dict[str, object]:
    """Describe the current product boundary without exposing infrastructure secrets."""
    return {
        "product": "Picho Hosting",
        "phase": "PH-03",
        "hosting_modes": ["shared", "dedicated"],
        "customer_provisioning_enabled": False,
        "deployment_intents_enabled": True,
        "cloudflare_integration": "planned",
        "mail_hosting": "planned",
        "authentication": "operator_bootstrap",
    }


@app.post("/api/v1/auth/token", tags=["authentication"])
def create_token(request: TokenRequest) -> dict[str, object]:
    """Exchange the configured bootstrap operator credentials for a short-lived token."""
    identity = authenticate_bootstrap_user(request.email, request.password)
    _, _, secret = auth_config()
    token = issue_access_token(identity["sub"], identity["role"], secret)
    return {
        "access_token": token,
        "token_type": "bearer",
        "expires_in": TOKEN_TTL_SECONDS,
    }


@app.get("/api/v1/auth/me", tags=["authentication"])
def read_current_identity(identity: dict = Depends(current_identity)) -> dict[str, str]:
    """Return the authenticated operator identity."""
    return {"email": identity["sub"], "role": identity["role"]}


@app.post("/api/v1/deployments", status_code=202, tags=["deployments"])
def submit_deployment(
    request: DeploymentRequest,
    idempotency_key: str = Header(
        alias="Idempotency-Key",
        min_length=8,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]+$",
    ),
    identity: dict = Depends(current_identity),
) -> dict[str, object]:
    """Persist a deployment intent. This endpoint never provisions a workload."""
    try:
        record, created = create_deployment(identity["sub"], idempotency_key, request)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "deployment_id": str(record["id"]),
        "status": record.get("status", "queued"),
        "provisioning_enabled": False,
        "created": created,
        "message": (
            "Deployment intent recorded; workload execution is not enabled."
            if created
            else "Matching deployment intent already exists."
        ),
    }


@app.get("/api/v1/deployments", tags=["deployments"])
def read_deployments(
    limit: int = Query(default=50, ge=1, le=100),
    identity: dict = Depends(current_identity),
) -> list[dict[str, object]]:
    """List only deployments owned by the authenticated principal."""
    return list_deployments(identity["sub"], limit)


@app.get("/api/v1/deployments/{deployment_id}", tags=["deployments"])
def read_deployment(
    deployment_id: UUID,
    identity: dict = Depends(current_identity),
) -> dict[str, object]:
    """Read one deployment only when it belongs to the authenticated principal."""
    record = get_deployment(identity["sub"], deployment_id)
    if record is None:
        raise HTTPException(status_code=404, detail="deployment_not_found")
    return record


app.mount("/", StaticFiles(directory=Path(__file__).resolve().parent.parent / "console", html=True), name="picho-console")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
