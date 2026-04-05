SET search_path TO vaya, public;

-- Static knowledge base (hours, directions, FAQs, policies)
CREATE TABLE knowledge_entries (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    category VARCHAR(50) NOT NULL,
    intent VARCHAR(100) NOT NULL,
    question TEXT NOT NULL,
    answer TEXT NOT NULL,
    answer_template TEXT,
    language VARCHAR(10) NOT NULL DEFAULT 'en',
    priority INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT true,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Provider directory (doctors, staff, departments)
CREATE TABLE providers (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    title VARCHAR(100),
    department VARCHAR(100),
    speciality VARCHAR(100),
    phone VARCHAR(20),
    email VARCHAR(255),
    schedule JSONB NOT NULL DEFAULT '{}',
    phonetic_aliases TEXT[] NOT NULL DEFAULT '{}',
    pronunciation_ssml TEXT,
    is_active BOOLEAN NOT NULL DEFAULT true,
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Departments
CREATE TABLE departments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    phone VARCHAR(20),
    extension VARCHAR(10),
    routing_rules JSONB NOT NULL DEFAULT '{}',
    hours JSONB NOT NULL DEFAULT '{}',
    is_active BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- Voice personas
CREATE TABLE voice_personas (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL DEFAULT 'Vaya',
    language VARCHAR(10) NOT NULL DEFAULT 'hi-IN',
    tts_provider VARCHAR(50) NOT NULL DEFAULT 'sarvam',
    tts_voice_id VARCHAR(100) NOT NULL,
    tts_style VARCHAR(50) NOT NULL DEFAULT 'neutral',
    speaking_rate FLOAT NOT NULL DEFAULT 0.9,
    greeting TEXT NOT NULL DEFAULT 'Namaste, main Vaya hoon. Aapki kya madad kar sakti hoon?',
    filler_phrases JSONB NOT NULL DEFAULT '["Ek second dijiye", "Main check karti hoon", "Bilkul, dekhti hoon"]',
    empathetic_phrases JSONB NOT NULL DEFAULT '["Main samajh sakti hoon", "Chinta mat kijiye", "Main aapki madad karungi"]',
    is_default BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_knowledge_tenant ON knowledge_entries(tenant_id);
CREATE INDEX idx_knowledge_intent ON knowledge_entries(tenant_id, intent) WHERE is_active = true;
CREATE INDEX idx_knowledge_category ON knowledge_entries(tenant_id, category);
CREATE INDEX idx_providers_tenant ON providers(tenant_id);
CREATE INDEX idx_providers_name_trgm ON providers USING gin(name gin_trgm_ops);
CREATE INDEX idx_departments_tenant ON departments(tenant_id);
CREATE INDEX idx_voice_personas_tenant ON voice_personas(tenant_id);

ALTER TABLE knowledge_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE providers ENABLE ROW LEVEL SECURITY;
ALTER TABLE departments ENABLE ROW LEVEL SECURITY;
ALTER TABLE voice_personas ENABLE ROW LEVEL SECURITY;

CREATE POLICY kb_isolation ON knowledge_entries
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);
CREATE POLICY provider_isolation ON providers
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);
CREATE POLICY department_isolation ON departments
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);
CREATE POLICY persona_isolation ON voice_personas
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid);

CREATE TRIGGER knowledge_entries_updated_at BEFORE UPDATE ON knowledge_entries FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER providers_updated_at BEFORE UPDATE ON providers FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER departments_updated_at BEFORE UPDATE ON departments FOR EACH ROW EXECUTE FUNCTION update_updated_at();
CREATE TRIGGER voice_personas_updated_at BEFORE UPDATE ON voice_personas FOR EACH ROW EXECUTE FUNCTION update_updated_at();
