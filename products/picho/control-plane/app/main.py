"""Picho Hosting control-plane service for PH-01 and PH-02."""

import os

import psycopg
from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.auth import (
    TOKEN_TTL_SECONDS,
    _auth_config,
    authenticate_bootstrap_user,
    current_identity,
    issue_access_token,
)

app = FastAPI(
    title="Picho Hosting Control Plane",
    version="0.2.0",
    description="Picho infrastructure control plane. Customer workload provisioning is not enabled.",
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
        "phase": "PH-02",
        "hosting_modes": ["shared", "dedicated"],
        "customer_provisioning_enabled": False,
        "cloudflare_integration": "planned",
        "mail_hosting": "planned",
        "authentication": "operator_bootstrap",
    }


@app.post("/api/v1/auth/token", tags=["authentication"])
def create_token(request: TokenRequest) -> dict[str, object]:
    """Exchange the configured bootstrap operator credentials for a short-lived token."""
    identity = authenticate_bootstrap_user(request.email, request.password)
    _, _, secret = _auth_config()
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


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8000)
