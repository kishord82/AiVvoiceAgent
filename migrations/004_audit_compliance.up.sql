SET search_path TO audit, public;

-- Immutable hash-chain audit log
CREATE TABLE audit_log (
    id BIGSERIAL PRIMARY KEY,
    event_id UUID NOT NULL DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL,
    actor_id UUID,
    actor_type VARCHAR(20) NOT NULL CHECK (actor_type IN ('user', 'system', 'ai', 'supervisor', 'admin')),
    action VARCHAR(100) NOT NULL,
    resource_type VARCHAR(50) NOT NULL,
    resource_id VARCHAR(255),
    reason TEXT,
    ip_address INET,
    session_id UUID,
    correlation_id UUID,
    details JSONB NOT NULL DEFAULT '{}',
    prev_hash VARCHAR(64),
    current_hash VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Recording metadata
CREATE TABLE vaya.recordings (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES vaya.tenants(id),
    session_id UUID NOT NULL REFERENCES vaya.call_sessions(id),
    channel VARCHAR(10) NOT NULL CHECK (channel IN ('caller', 'agent', 'mixed')),
    format VARCHAR(10) NOT NULL DEFAULT 'wav',
    duration_seconds INTEGER NOT NULL DEFAULT 0,
    file_size_bytes BIGINT NOT NULL DEFAULT 0,
    storage_path VARCHAR(500) NOT NULL,
    encryption_key_id VARCHAR(100) NOT NULL,
    checksum_sha256 VARCHAR(64) NOT NULL,
    retention_until TIMESTAMPTZ NOT NULL,
    is_deleted BOOLEAN NOT NULL DEFAULT false,
    deleted_at TIMESTAMPTZ,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Consent records (DPDP/HIPAA)
CREATE TABLE vaya.consent_records (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES vaya.tenants(id),
    caller_phone VARCHAR(20) NOT NULL,
    consent_type VARCHAR(30) NOT NULL CHECK (consent_type IN ('recording', 'data_processing', 'ai_interaction', 'marketing')),
    is_granted BOOLEAN NOT NULL,
    granted_at TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ,
    ip_address INET,
    consent_method VARCHAR(20) NOT NULL CHECK (consent_method IN ('voice', 'sms', 'web', 'api')),
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- PHI access log (separate from general audit)
CREATE TABLE audit.phi_access_log (
    id BIGSERIAL PRIMARY KEY,
    event_id UUID NOT NULL DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL,
    actor_id UUID NOT NULL,
    actor_type VARCHAR(20) NOT NULL,
    action VARCHAR(50) NOT NULL,
    resource_type VARCHAR(50) NOT NULL,
    resource_id VARCHAR(255) NOT NULL,
    reason TEXT NOT NULL,
    ip_address INET,
    session_id UUID,
    prev_hash VARCHAR(64),
    current_hash VARCHAR(64) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_audit_tenant ON audit.audit_log(tenant_id);
CREATE INDEX idx_audit_action ON audit.audit_log(action);
CREATE INDEX idx_audit_created ON audit.audit_log(created_at DESC);
CREATE INDEX idx_audit_resource ON audit.audit_log(resource_type, resource_id);
CREATE INDEX idx_recordings_tenant ON vaya.recordings(tenant_id);
CREATE INDEX idx_recordings_session ON vaya.recordings(session_id);
CREATE INDEX idx_consent_tenant ON vaya.consent_records(tenant_id, caller_phone);
CREATE INDEX idx_phi_access_tenant ON audit.phi_access_log(tenant_id);
CREATE INDEX idx_phi_access_created ON audit.phi_access_log(created_at DESC);

ALTER TABLE vaya.recordings ENABLE ROW LEVEL SECURITY;
ALTER TABLE vaya.consent_records ENABLE ROW LEVEL SECURITY;

CREATE POLICY recording_isolation ON vaya.recordings
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);
CREATE POLICY consent_isolation ON vaya.consent_records
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

-- Hash-chain trigger for audit log
CREATE OR REPLACE FUNCTION audit.compute_audit_hash()
RETURNS TRIGGER AS $$
DECLARE
    prev_record RECORD;
BEGIN
    SELECT current_hash INTO prev_record FROM audit.audit_log ORDER BY id DESC LIMIT 1;
    NEW.prev_hash := COALESCE(prev_record.current_hash, '0000000000000000000000000000000000000000000000000000000000000000');
    NEW.current_hash := encode(
        digest(
            NEW.prev_hash || NEW.event_id::text || NEW.tenant_id::text || NEW.action || NEW.created_at::text,
            'sha256'
        ),
        'hex'
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER audit_hash_chain BEFORE INSERT ON audit.audit_log
    FOR EACH ROW EXECUTE FUNCTION audit.compute_audit_hash();

-- Hash-chain trigger for PHI access log
CREATE OR REPLACE FUNCTION audit.compute_phi_hash()
RETURNS TRIGGER AS $$
DECLARE
    prev_record RECORD;
BEGIN
    SELECT current_hash INTO prev_record FROM audit.phi_access_log ORDER BY id DESC LIMIT 1;
    NEW.prev_hash := COALESCE(prev_record.current_hash, '0000000000000000000000000000000000000000000000000000000000000000');
    NEW.current_hash := encode(
        digest(
            NEW.prev_hash || NEW.event_id::text || NEW.tenant_id::text || NEW.action || NEW.created_at::text,
            'sha256'
        ),
        'hex'
    );
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER phi_hash_chain BEFORE INSERT ON audit.phi_access_log
    FOR EACH ROW EXECUTE FUNCTION audit.compute_phi_hash();
