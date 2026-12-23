# PH-MAIL-06 — Operator mail operations and abuse controls

## Status

**Operator control-plane foundation implemented; database audit-action compatibility fixed in this milestone.** This milestone covers operator visibility and controlled lifecycle actions. It does not qualify SMTP delivery, public ingress, abuse detection efficacy, or production mail operations.

## Operator capabilities

The existing operator Mail Operations page and API provide:

- Fleet overview counts for domains, mailboxes, suspended mailboxes, pending/processing provisioning jobs and dead-letter jobs.
- Tenant-aware domain and mailbox inventory.
- Domain suspension and reactivation. Suspending a domain queues suspension for its active mailboxes; reactivation requires verified DNS and queues mailbox reactivation.
- Individual mailbox suspension and reactivation.
- Provisioning queue inspection with bounded result limits and sanitized error codes.
- Explicit retry of dead-letter provisioning jobs, with attempts and lease state reset.
- Audit history for domain, mailbox and provisioning lifecycle actions. Audit metadata excludes message bodies, credentials and DKIM private keys.

All operator routes require the operator role. Customer-facing routes remain tenant-scoped and do not expose the global operator inventory.

## Database consistency fix

The operator API already emitted `domain_suspended`, `domain_reactivated` and `mail_provisioning_retried` audit events, but migration 018's audit-action CHECK constraint did not permit those values. This caused the corresponding operator actions to fail at transaction commit.

Migration 023 adds the missing action values while retaining an explicit allow-list. The change does not relax tenant foreign keys, metadata JSON validation or the existing audit schema.

## Abuse-response behavior and limitations

- Operators can suspend a domain or mailbox to stop future authentication/delivery through the adapter-managed recipient maps.
- Suspension is asynchronous: the API queues durable provisioning work and the operator must verify that the worker completed it.
- Dead-letter jobs require an explicit operator retry; they are not silently replayed forever.
- The existing Postfix baseline denies unauthenticated relay, requires authenticated TLS submission and applies message-size and queue-lifetime limits.
- Rspamd is wired fail-closed through the milter. Its current score thresholds are initial defaults and require representative traffic testing.
- Per-account outbound rate limits, complaint/feedback-loop automation, queue-depth alert delivery and a customer-visible quarantine/release workflow are not claimed as complete by this milestone.

## Verification

- Migration validation must apply migration 023 to a database created from the full migration history.
- Integration tests must exercise operator domain suspension/reactivation and dead-letter retry, verifying the associated audit rows and provisioning jobs.
- Existing authorization tests must continue to reject customer access to operator endpoints.
- CI must pass before PH-MAIL-06 is marked complete.

## Release boundary

Keep `PICHO_MAIL_SERVICE_ENABLED=false`, the Compose `mail` profile disabled and public SMTP/IMAP ports closed. PH-MAIL-08 remains the production qualification gate and requires live isolated-host tests, abuse/queue monitoring, external deliverability validation and backup/restore evidence.
