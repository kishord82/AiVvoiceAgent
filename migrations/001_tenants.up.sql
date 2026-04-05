-- Vaya: Tenant Management
SET search_path TO vaya, public;

CREATE TABLE tenants (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) NOT NULL UNIQUE,
    tenant_class VARCHAR(20) NOT NULL DEFAULT 'shared' CHECK (tenant_class IN ('shared', 'isolated', 'dedicated')),
    vertical VARCHAR(50) NOT NULL CHECK (vertical IN ('hospital', 'hotel', 'restaurant', 'generic')),
    region VARCHAR(50) NOT NULL DEFAULT 'in-mumbai',
    timezone VARCHAR(50) NOT NULL DEFAULT 'Asia/Kolkata',
    compliance_mode VARCHAR(20) NOT NULL DEFAULT 'dpdp' CHECK (compliance_mode IN ('hipaa', 'dpdp', 'gdpr', 'none')),
    subscription_tier VARCHAR(20) NOT NULL DEFAULT 'tier1' CHECK (subscription_tier IN ('tier1', 'tier2', 'tier3')),
    max_concurrent_calls INTEGER NOT NULL DEFAULT 5,
    max_monthly_minutes INTEGER NOT NULL DEFAULT 5000,
    is_active BOOLEAN NOT NULL DEFAULT true,
    config JSONB NOT NULL DEFAULT '{}',
    metadata JSONB NOT NULL DEFAULT '{}',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE tenant_api_keys (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    tenant_id UUID NOT NULL REFERENCES tenants(id) ON DELETE CASCADE,
    key_hash VARCHAR(255) NOT NULL,
    key_prefix VARCHAR(10) NOT NULL,
    name VARCHAR(100) NOT NULL,
    scopes TEXT[] NOT NULL DEFAULT '{}',
    is_active BOOLEAN NOT NULL DEFAULT true,
    expires_at TIMESTAMPTZ,
    last_used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX idx_tenants_slug ON tenants(slug);
CREATE INDEX idx_tenants_active ON tenants(is_active) WHERE is_active = true;
CREATE INDEX idx_tenant_api_keys_tenant ON tenant_api_keys(tenant_id);
CREATE INDEX idx_tenant_api_keys_prefix ON tenant_api_keys(key_prefix);

-- RLS
ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_api_keys ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON tenants
    USING (id = current_setting('app.current_tenant', true)::uuid OR current_setting('app.is_platform_admin', true)::text = 'true');

CREATE POLICY tenant_api_key_isolation ON tenant_api_keys
    USING (tenant_id = current_setting('app.current_tenant', true)::uuid OR current_setting('app.is_platform_admin', true)::text = 'true');

-- Updated_at trigger
CREATE OR REPLACE FUNCTION update_updated_at()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER tenants_updated_at BEFORE UPDATE ON tenants
    FOR EACH ROW EXECUTE FUNCTION update_updated_at();
