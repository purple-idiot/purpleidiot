-- PH-10.3.5.2: cross-process presence and expiring typing leases.
CREATE TABLE IF NOT EXISTS picho_live_chat_presence (
    conversation_id UUID NOT NULL REFERENCES picho_live_chat_conversations(id) ON DELETE CASCADE,
    principal_email TEXT NOT NULL,
    principal_role TEXT NOT NULL CHECK (principal_role IN ('customer','operator')),
    tenant_id UUID REFERENCES picho_tenants(id) ON DELETE CASCADE,
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    typing_until TIMESTAMPTZ,
    PRIMARY KEY (conversation_id,principal_role,principal_email),
    CHECK ((principal_role='customer' AND tenant_id IS NOT NULL)
        OR (principal_role='operator' AND tenant_id IS NULL))
);
CREATE INDEX IF NOT EXISTS picho_live_chat_presence_expiry_idx
    ON picho_live_chat_presence (last_seen_at);
