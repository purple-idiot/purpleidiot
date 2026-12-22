# Picho

Picho is the web-hosting and business-email brand being developed by Purple Idiot Technologies.

The initial product is **Picho Hosting**. Business email is a later product milestone.

## Current implementation

### PH-01 — VPS foundation

- FastAPI control-plane skeleton with liveness and database-readiness endpoints.
- PostgreSQL service on a private Docker network.
- Nginx reverse proxy.
- Docker Compose deployment for a single VPS.
- Non-root, read-only control-plane container.
- Loopback-only HTTP binding for the initial environment.

### PH-02 — Operator authentication baseline

- Bootstrap operator credential exchange.
- Short-lived HMAC-SHA256 signed bearer tokens.
- Protected operator identity endpoint.
- Fail-closed behavior when authentication secrets are not configured.
- Automated authentication tests.

### PH-03 — AI-native deployment API baseline

- Authenticated deployment-intent submission and status lookup.
- Tenant-scoped persistence and idempotency keys.
- Transactional deployment-intent audit events.
- Strict runtime and repository URL validation.
- Python SDK for the shared control-plane API.
- Workload execution remains disabled; requests are recorded, not built or deployed.

PH-02 and PH-03 are engineering foundations, not a production-ready customer hosting launch. Customer signup, multi-user organizations, MFA, password recovery, billing, domains, production TLS, mailbox hosting and customer workload provisioning remain future milestones.

## Quick start

Requirements:

- Ubuntu Server 24.04 LTS (recommended VPS baseline).
- Docker Engine and the Docker Compose plugin.
- A non-root operator account with permission to run Docker.

From the repository root:

```bash
cd products/picho/deploy
cp .env.example .env
```

Edit `.env` and set strong unique values for every placeholder. Generate the authentication signing secret with:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Start the environment:

```bash
docker compose up -d --build
docker compose ps
```

Verify the local endpoints:

```bash
curl --fail http://127.0.0.1:8080/health/live
curl --fail http://127.0.0.1:8080/health/ready
```

Stop the environment:

```bash
docker compose down
```

Persistent PostgreSQL data is kept in the named `picho_pgdata` volume. `docker compose down -v` deletes that volume and must not be used where data needs to be retained.

## PH-03 migration

Before using deployment endpoints, apply the SQL migration through the controlled operator migration process:

```bash
docker compose exec -T db psql -U picho -d picho < ../control-plane/migrations/001_deployments.sql
```

Run the command from `products/picho/deploy`. This creates the deployment-intent table and tenant-scoped idempotency constraint. The API does not run schema migrations automatically.

## Deployment boundary

The HTTP listener binds to `127.0.0.1` by default. Do not expose the control-plane API or database directly to the public internet. Cloudflare Tunnel, DNS automation, customer-domain routing and origin policy remain planned work.

Never mount `/var/run/docker.sock` into the control-plane API. Future workload provisioning must be performed by a separately isolated, narrowly permissioned worker with explicit authorization and resource limits.

The deployment API accepts repository metadata and a constrained runtime selection only. It does not accept shell commands, Docker arguments, secret values or arbitrary environment injection. A queued deployment means the intent was recorded; it does not mean a build started or a website is live.

## Hosting modes

The product architecture supports two future service modes:

- **Shared:** customer sites run in separately identified and resource-limited workloads on shared host capacity. Shared does not mean sharing a writable filesystem or process namespace.
- **Dedicated:** a customer receives a separately allocated workload boundary and dedicated resource allocation. The exact isolation level (container, VM, or dedicated VPS) will be stated in the plan and enforced by the provisioner.

Neither customer workload mode is enabled by PH-01, PH-02 or PH-03.
