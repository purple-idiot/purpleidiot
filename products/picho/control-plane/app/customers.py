"""Customer account and tenant-owned site persistence for PH-05."""
from __future__ import annotations
import hashlib, hmac, os, re, secrets
from typing import Any
from uuid import uuid4
import psycopg
from psycopg.rows import dict_row

_ITERATIONS = 310_000
_SLUG = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,46}[a-z0-9])?$")

def _connect():
    return psycopg.connect(host=os.getenv("PGHOST","127.0.0.1"), port=int(os.getenv("PGPORT","5432")),
        dbname=os.getenv("PGDATABASE","picho"), user=os.getenv("PGUSER","picho"),
        password=os.getenv("PGPASSWORD",""), connect_timeout=3, row_factory=dict_row)

def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, _ITERATIONS)
    return chr(36).join(["pbkdf2_sha256", str(_ITERATIONS), salt.hex(), digest.hex()])

def verify_password(password: str, encoded: str) -> bool:
    try:
        algorithm, rounds, salt_hex, digest_hex = encoded.split(chr(36), 3)
        if algorithm != "pbkdf2_sha256": return False
        calculated = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(rounds)).hex()
        return hmac.compare_digest(calculated, digest_hex)
    except (ValueError, TypeError): return False

def create_customer(email: str, password: str, workspace_name: str, workspace_slug: str) -> dict[str, Any]:
    if not _SLUG.fullmatch(workspace_slug): raise ValueError("invalid_workspace_slug")
    customer_id, tenant_id = str(uuid4()), str(uuid4())
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("INSERT INTO picho_customers (id,email,password_hash) VALUES (%s,%s,%s) RETURNING id,email",
                (customer_id, email.strip().lower(), hash_password(password)))
            customer = cursor.fetchone()
            cursor.execute("INSERT INTO picho_tenants (id,name,slug) VALUES (%s,%s,%s) RETURNING id,name,slug",
                (tenant_id, workspace_name.strip(), workspace_slug))
            tenant = cursor.fetchone()
            cursor.execute("INSERT INTO picho_tenant_memberships (tenant_id,customer_id,role) VALUES (%s,%s,'owner')",
                (tenant_id, customer_id))
    return {"customer_id":str(customer["id"]), "email":customer["email"], "tenant_id":str(tenant["id"]),
        "tenant_name":tenant["name"], "tenant_slug":tenant["slug"], "role":"customer"}

def authenticate_customer(email: str, password: str) -> dict[str, str] | None:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT c.id AS customer_id,c.email,c.password_hash,t.id AS tenant_id
                FROM picho_customers c JOIN picho_tenant_memberships m ON m.customer_id=c.id
                JOIN picho_tenants t ON t.id=m.tenant_id WHERE LOWER(c.email)=LOWER(%s)
                ORDER BY m.created_at ASC LIMIT 1""", (email.strip(),))
            record = cursor.fetchone()
    if record is None or not verify_password(password, record["password_hash"]): return None
    return {"sub":record["email"], "role":"customer", "tenant_id":str(record["tenant_id"]),
        "customer_id":str(record["customer_id"])}

def list_sites(tenant_id: str) -> list[dict[str, Any]]:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT id,name,slug,plan,status,created_at FROM picho_sites
                WHERE tenant_id=%s ORDER BY created_at DESC""", (tenant_id,))
            return list(cursor.fetchall())

def create_site(tenant_id: str, name: str, slug: str, plan: str) -> dict[str, Any]:
    if not _SLUG.fullmatch(slug): raise ValueError("invalid_site_slug")
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""INSERT INTO picho_sites (id,tenant_id,name,slug,plan) VALUES (%s,%s,%s,%s,%s)
                RETURNING id,name,slug,plan,status,created_at""", (str(uuid4()),tenant_id,name.strip(),slug,plan))
            return cursor.fetchone()


def list_customers() -> list[dict[str, Any]]:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT c.id,c.email,c.created_at,COUNT(DISTINCT m.tenant_id) AS tenant_count
                FROM picho_customers c LEFT JOIN picho_tenant_memberships m ON m.customer_id=c.id
                GROUP BY c.id ORDER BY c.created_at DESC""")
            return list(cursor.fetchall())


def list_tenants() -> list[dict[str, Any]]:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT t.id,t.name,t.slug,t.created_at,
                COUNT(DISTINCT m.customer_id) AS customer_count,COUNT(DISTINCT s.id) AS site_count
                FROM picho_tenants t LEFT JOIN picho_tenant_memberships m ON m.tenant_id=t.id
                LEFT JOIN picho_sites s ON s.tenant_id=t.id
                GROUP BY t.id ORDER BY t.created_at DESC""")
            return list(cursor.fetchall())


def list_all_sites() -> list[dict[str, Any]]:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT s.id,s.name,s.slug,s.plan,s.status,s.created_at,t.name AS tenant_name,t.slug AS tenant_slug
                FROM picho_sites s JOIN picho_tenants t ON t.id=s.tenant_id
                ORDER BY s.created_at DESC""")
            return list(cursor.fetchall())


def get_workspace(tenant_id: str) -> dict[str, Any] | None:
    with _connect() as connection:
        with connection.cursor() as cursor:
            cursor.execute("""SELECT id,name,slug,created_at FROM picho_tenants WHERE id=%s""",(tenant_id,))
            return cursor.fetchone()
