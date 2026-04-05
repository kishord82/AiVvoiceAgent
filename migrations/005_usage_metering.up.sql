SET search_path TO vaya, public;

CREATE TABLE usage_records (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    record_type VARCHAR(30) NOT NULL CHECK (record_type IN ('call_minute', 'llm_token', 'stt_minute', 'tts_character', 'recording_storage', 'api_call')),
    quantity NUMERIC(12,4) NOT NULL,
    unit_cost NUMERIC(10,6) NOT NULL DEFAULT 0,
    total_cost NUMERIC(12,6) NOT NULL DEFAULT 0,
    session_id UUID REFERENCES call_sessions(id),
    provider VARCHAR(50),
    tier VARCHAR(20),
    metadata JSONB NOT NULL DEFAULT '{}',
    recorded_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE usage_daily_summary (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    date DATE NOT NULL,
    total_calls INTEGER NOT NULL DEFAULT 0,
    total_minutes NUMERIC(10,2) NOT NULL DEFAULT 0,
    contained_calls INTEGER NOT NULL DEFAULT 0,
    escalated_calls INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0,
    tier0_calls INTEGER NOT NULL DEFAULT 0,
    tier1_calls INTEGER NOT NULL DEFAULT 0,
    tier2_calls INTEGER NOT NULL DEFAULT 0,
    tier3_calls INTEGER NOT NULL DEFAULT 0,
    total_cost NUMERIC(12,6) NOT NULL DEFAULT 0,
    avg_latency_ms INTEGER,
    avg_sentiment FLOAT,
    peak_concurrent INTEGER NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE(tenant_id, date)
);

CREATE TABLE feature_flags (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    is_enabled BOOLEAN NOT NULL DEFAULT false,
    tenant_overrides JSONB NOT NULL DEFAULT '{}',
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_usage_tenant ON usage_records(tenant_id);
CREATE INDEX idx_usage_recorded ON usage_records(recorded_at DESC);
CREATE INDEX idx_usage_type ON usage_records(tenant_id, record_type);
CREATE INDEX idx_usage_daily_tenant ON usage_daily_summary(tenant_id, date DESC);
CREATE INDEX idx_feature_flags_name ON feature_flags(name);

ALTER TABLE usage_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE usage_daily_summary ENABLE ROW LEVEL SECURITY;

CREATE POLICY usage_isolation ON usage_records
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);
CREATE POLICY usage_daily_isolation ON usage_daily_summary
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

CREATE TRIGGER usage_daily_updated_at BEFORE UPDATE ON usage_daily_summary FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER feature_flags_updated_at BEFORE UPDATE ON feature_flags FOR EACH ROW EXECUTE FUNCTION update_updated_at();
