CREATE TABLE IF NOT EXISTS verity.tenants (
    tenant_id TEXT PRIMARY KEY
);
CREATE TABLE IF NOT EXISTS verity.principals (
    principal_id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL REFERENCES verity.tenants(tenant_id),
    role TEXT NOT NULL CHECK (role IN ('reader', 'admin')),
    key_hash TEXT NOT NULL UNIQUE,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    UNIQUE (principal_id, tenant_id)
);
CREATE TABLE IF NOT EXISTS verity.source_owners (
    source_key TEXT PRIMARY KEY REFERENCES verity.sources(source_key),
    tenant_id TEXT NOT NULL REFERENCES verity.tenants(tenant_id),
    UNIQUE (source_key, tenant_id)
);
CREATE TABLE IF NOT EXISTS verity.source_grants (
    principal_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_key TEXT NOT NULL,
    PRIMARY KEY (principal_id, source_key),
    FOREIGN KEY (principal_id, tenant_id)
        REFERENCES verity.principals(principal_id, tenant_id),
    FOREIGN KEY (source_key, tenant_id)
        REFERENCES verity.source_owners(source_key, tenant_id)
);
CREATE TABLE IF NOT EXISTS verity.security_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    principal_id TEXT,
    tenant_id TEXT,
    route TEXT NOT NULL,
    decision TEXT NOT NULL CHECK (decision IN ('allow', 'deny')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS security_events_principal_idx
    ON verity.security_events(principal_id, created_at);
