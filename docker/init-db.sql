-- Enable required extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";

-- Create schemas
CREATE SCHEMA IF NOT EXISTS vaya;
CREATE SCHEMA IF NOT EXISTS audit;

-- Set search path
ALTER DATABASE vaya SET search_path TO vaya, public;
