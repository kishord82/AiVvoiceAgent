package models

import (
	"time"
)

type FeatureFlag struct {
	ID              string    `json:"id"`
	Name            string    `json:"name"`
	Description     string    `json:"description"`
	Enabled         bool      `json:"enabled"`
	GlobalEnabled   bool      `json:"global_enabled"`
	TenantID        *string   `json:"tenant_id,omitempty"` // NULL for global flags
	CreatedAt       time.Time `json:"created_at"`
	UpdatedAt       time.Time `json:"updated_at"`
}

type FeatureFlagUpdateRequest struct {
	Enabled *bool `json:"enabled" binding:"required"`
}

type FeatureFlagListResponse struct {
	Flags []FeatureFlag `json:"flags"`
	Total int64         `json:"total"`
}

type FeatureFlagCheckRequest struct {
	Name     string `json:"name" binding:"required"`
	TenantID string `json:"tenant_id,omitempty"`
}

type FeatureFlagCheckResponse struct {
	Name    string `json:"name"`
	Enabled bool   `json:"enabled"`
}
