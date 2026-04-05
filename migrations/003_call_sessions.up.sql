SET search_path TO vaya, public;

CREATE TABLE call_sessions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    call_sid VARCHAR(100) NOT NULL,
    direction VARCHAR(10) NOT NULL CHECK (direction IN ('inbound', 'outbound')),
    caller_phone VARCHAR(20) NOT NULL,
    called_number VARCHAR(20) NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'ringing' CHECK (status IN (
        'ringing', 'connected', 'in_progress', 'supervised', 'transferred',
        'completed', 'failed', 'abandoned', 'voicemail'
    )),
    language VARCHAR(10) NOT NULL DEFAULT 'hi-IN',
    persona_id UUID REFERENCES voice_personas(id),
    primary_intent VARCHAR(100),
    confidence FLOAT,
    sentiment_score FLOAT DEFAULT 0.0,
    sentiment_label VARCHAR(20) DEFAULT 'neutral',
    containment_result VARCHAR(20) CHECK (containment_result IN ('contained', 'transferred', 'escalated', 'abandoned')),
    llm_tier_used INTEGER DEFAULT 0,
    total_tokens_used INTEGER DEFAULT 0,
    duration_seconds INTEGER DEFAULT 0,
    latency_p50_ms INTEGER,
    latency_p95_ms INTEGER,
    barge_in_count INTEGER DEFAULT 0,
    false_barge_in_count INTEGER DEFAULT 0,
    filler_count INTEGER DEFAULT 0,
    supervisor_id UUID,
    escalation_reason TEXT,
    recording_path VARCHAR(500),
    transcript JSONB NOT NULL DEFAULT '[]',
    entities JSONB NOT NULL DEFAULT '{}',
    actions_completed JSONB NOT NULL DEFAULT '[]',
    metadata JSONB NOT NULL DEFAULT '{}',
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    ended_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Conversation turns (individual exchanges)
CREATE TABLE conversation_turns (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID NOT NULL REFERENCES call_sessions(id) ON DELETE CASCADE,
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    turn_number INTEGER NOT NULL,
    speaker VARCHAR(10) NOT NULL CHECK (speaker IN ('caller', 'agent', 'supervisor')),
    transcript TEXT NOT NULL,
    intent VARCHAR(100),
    confidence FLOAT,
    sentiment_score FLOAT,
    sentiment_label VARCHAR(20),
    llm_tier INTEGER,
    tokens_used INTEGER DEFAULT 0,
    latency_ms INTEGER,
    decision_source VARCHAR(20) CHECK (decision_source IN ('config', 'cache', 'llm_tier1', 'llm_tier2', 'llm_tier3', 'human')),
    was_barge_in BOOLEAN DEFAULT false,
    entities JSONB NOT NULL DEFAULT '{}',
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Supervisor actions
CREATE TABLE supervisor_actions (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    session_id UUID NOT NULL REFERENCES call_sessions(id) ON DELETE CASCADE,
    tenant_id UUID NOT NULL REFERENCES tenants(id),
    supervisor_id UUID NOT NULL,
    action_type VARCHAR(30) NOT NULL CHECK (action_type IN (
        'listen', 'whisper', 'pause', 'resume', 'takeover', 'release', 'note'
    )),
    message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_sessions_tenant ON call_sessions(tenant_id);
CREATE INDEX idx_sessions_status ON call_sessions(tenant_id, status) WHERE status IN ('ringing', 'connected', 'in_progress', 'supervised');
CREATE INDEX idx_sessions_caller ON call_sessions(tenant_id, caller_phone);
CREATE INDEX idx_sessions_started ON call_sessions(started_at DESC);
CREATE INDEX idx_turns_session ON conversation_turns(session_id);
CREATE INDEX idx_turns_tenant ON conversation_turns(tenant_id);
CREATE INDEX idx_supervisor_session ON supervisor_actions(session_id);

ALTER TABLE call_sessions ENABLE ROW LEVEL SECURITY;
ALTER TABLE conversation_turns ENABLE ROW LEVEL SECURITY;
ALTER TABLE supervisor_actions ENABLE ROW LEVEL SECURITY;

CREATE POLICY session_isolation ON call_sessions
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);
CREATE POLICY turn_isolation ON conversation_turns
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);
CREATE POLICY supervisor_isolation ON supervisor_actions
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

CREATE TRIGGER sessions_updated_at BEFORE UPDATE ON call_sessions FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER turns_updated_at BEFORE UPDATE ON conversation_turns FOR EACH ROW EXECUTE FUNCTION update_updated_at();
