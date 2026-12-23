# PH-MAIL-03 — Provisioning Adapter Contract

## Status

The control-plane provisioning outbox and isolated worker are implemented. This is the integration boundary for a separately operated Postfix/Dovecot provisioning adapter; it does not claim that a mail server has been deployed.

## Flow

1. A customer mailbox or alias lifecycle request is committed together with a durable provisioning job in PostgreSQL.
2. The worker claims one job with `FOR UPDATE SKIP LOCKED` and a 60-second lease.
3. The worker sends the job to the configured adapter over HTTPS.
4. Every request carries a stable `Idempotency-Key`, bearer token, timestamp and HMAC-SHA256 signature.
5. The adapter must validate the timestamp window, compare signatures in constant time, enforce idempotency, validate tenant/resource ownership and return 2xx only after the requested operation is durable.
6. The worker marks the job complete only after a successful adapter response. Mailbox creation, suspension, reactivation and deletion statuses are advanced only after adapter acknowledgement.
7. Failures retry with bounded exponential backoff. After 12 attempts the job enters the dead state for operator investigation.

## Adapter API contract

Base URL is configured by `PICHO_MAIL_PROVISIONER_URL`. The shared bearer/HMAC secret is configured by `PICHO_MAIL_PROVISIONER_TOKEN` and must be unique, high entropy and never committed.

| Action | Method | Path |
|---|---|---|
| mailbox_create | POST | `/v1/mailboxes` |
| mailbox_password_change | PATCH | `/v1/mailboxes/{resource_id}/password` |
| mailbox_quota_change | PATCH | `/v1/mailboxes/{resource_id}/quota` |
| mailbox_suspend | POST | `/v1/mailboxes/{resource_id}/suspend` |
| mailbox_reactivate | POST | `/v1/mailboxes/{resource_id}/reactivate` |
| mailbox_delete | DELETE | `/v1/mailboxes/{resource_id}` |
| alias_create | POST | `/v1/aliases` |
| domain_dkim_configure | POST | `/v1/domains/{resource_id}/dkim` |

For DKIM configuration, the worker decrypts the encrypted private key in memory using the separately configured 32-byte `PICHO_MAIL_DKIM_ENCRYPTION_KEY` and sends the PEM only over the authenticated TLS connection. The adapter must install the key with mail-server-only permissions and must never log it.

The JSON body is canonicalized with sorted keys and compact separators. The signature is:

`hex(HMAC-SHA256(secret, timestamp + "." + raw_body))`

Headers: `Authorization: Bearer <token>`, `Idempotency-Key`, `X-Picho-Timestamp`, `X-Picho-Signature`.

Mailbox password hashes use the Dovecot-compatible SHA512-CRYPT format (`$6# PH-MAIL-03 — Provisioning Adapter Contract

## Status

The control-plane provisioning outbox and isolated worker are implemented. This is the integration boundary for a separately operated Postfix/Dovecot provisioning adapter; it does not claim that a mail server has been deployed.

## Flow

1. A customer mailbox or alias lifecycle request is committed together with a durable provisioning job in PostgreSQL.
2. The worker claims one job with `FOR UPDATE SKIP LOCKED` and a 60-second lease.
3. The worker sends the job to the configured adapter over HTTPS.
4. Every request carries a stable `Idempotency-Key`, bearer token, timestamp and HMAC-SHA256 signature.
5. The adapter must validate the timestamp window, compare signatures in constant time, enforce idempotency, validate tenant/resource ownership and return 2xx only after the requested operation is durable.
6. The worker marks the job complete only after a successful adapter response. Mailbox creation, suspension, reactivation and deletion statuses are advanced only after adapter acknowledgement.
7. Failures retry with bounded exponential backoff. After 12 attempts the job enters the dead state for operator investigation.

## Adapter API contract

Base URL is configured by `PICHO_MAIL_PROVISIONER_URL`. The shared bearer/HMAC secret is configured by `PICHO_MAIL_PROVISIONER_TOKEN` and must be unique, high entropy and never committed.

| Action | Method | Path |
|---|---|---|
| mailbox_create | POST | `/v1/mailboxes` |
| mailbox_password_change | PATCH | `/v1/mailboxes/{resource_id}/password` |
| mailbox_quota_change | PATCH | `/v1/mailboxes/{resource_id}/quota` |
| mailbox_suspend | POST | `/v1/mailboxes/{resource_id}/suspend` |
| mailbox_reactivate | POST | `/v1/mailboxes/{resource_id}/reactivate` |
| mailbox_delete | DELETE | `/v1/mailboxes/{resource_id}` |
| alias_create | POST | `/v1/aliases` |
| domain_dkim_configure | POST | `/v1/domains/{resource_id}/dkim` |

For DKIM configuration, the worker decrypts the encrypted private key in memory using the separately configured 32-byte `PICHO_MAIL_DKIM_ENCRYPTION_KEY` and sends the PEM only over the authenticated TLS connection. The adapter must install the key with mail-server-only permissions and must never log it.

The JSON body is canonicalized with sorted keys and compact separators. The signature is:

`hex(HMAC-SHA256(secret, timestamp + "." + raw_body))`

Headers: `Authorization: Bearer <token>`, `Idempotency-Key`, `X-Picho-Timestamp`, `X-Picho-Signature`.

). The adapter must preserve the scheme marker and configure Dovecot SQL authentication to verify SHA512-CRYPT hashes; it must never receive plaintext mailbox passwords.

The adapter must reject stale timestamps, invalid signatures, unknown actions, cross-tenant resource references, malformed addresses, invalid quota values and unauthenticated relay configuration. It must never return or log password hashes or message bodies.

## Isolation and deployment

- The worker is an opt-in Compose profile: `docker compose --profile mail up -d mail-provisioner-worker`.
- The worker has no Docker socket, no privileged mode and no public listener.
- It is attached to the private database network and a separate egress-capable mail network.
- Without both adapter URL and token, it remains idle and does not consume queued jobs.
- The production adapter must be separately deployed, network-restricted and audited. Do not point it at an untrusted endpoint.

## Acceptance criteria

- Provisioning jobs are inserted transactionally with mailbox/alias lifecycle changes.
- Concurrent workers cannot claim the same active lease.
- Requests are idempotent and authenticated.
- Successful adapter acknowledgement advances mailbox lifecycle state.
- Transient failures retry; repeated failures become dead-letter jobs.
- Operator APIs expose job metadata only, never credential hashes or message contents.
- Integration tests exercise outbox insertion and lifecycle transitions.

## Not included in this milestone

This adapter contract is not the mail server itself. Postfix SMTP, Dovecot IMAP, Rspamd, DKIM key custody, DNS readiness, customer/operator mail UI, Roundcube, real inbound/outbound delivery, backup/restore and production deliverability remain subsequent work and require a dedicated mail host plus provider-policy checks.
