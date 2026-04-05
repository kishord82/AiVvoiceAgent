package models

import (
	"time"
)

type Tenant struct {
	ID           string                 `json:"id"`
	Name         string                 `json:"name"`
	Type         string                 `json:"type"`
	SubscriptionTier string             `json:"subscription_tier"`
	Status       string                 `json:"status"`
	Config       map[string]interface{} `json:"config,omitempty"`
	CreatedAt    time.Time              `json:"created_at"`
	UpdatedAt    time.Time              `json:"updated_at"`
	DeletedAt    *time.Time             `json:"deleted_at,omitempty"`
}

type TenantCreateRequest struct {
	Name             string                 `json:"name" binding:"required"`
	Type             string                 `json:"type" binding:"required,oneof=hospital hotel clinic"`
	SubscriptionTier string                 `json:"subscription_tier" binding:"required,oneof=free professional enterprise"`
	Config           map[string]interface{} `json:"config,omitempty"`
}

type TenantUpdateRequest struct {
	Name             *string                `json:"name,omitempty"`
	SubscriptionTier *string                `json:"subscription_tier,omitempty"`
	Status           *string                `json:"status,omitempty"`
	Config           map[string]interface{} `json:"config,omitempty"`
}

type TenantListResponse struct {
	Tenants    []Tenant `json:"tenants"`
	Total      int64    `json:"total"`
	Limit      int      `json:"limit"`
	Offset     int      `json:"offset"`
}
