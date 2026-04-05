package models

import (
	"time"
)

type Department struct {
	ID              string    `json:"id"`
	TenantID        string    `json:"tenant_id"`
	Name            string    `json:"name"`
	HeadProviderID  *string   `json:"head_provider_id,omitempty"`
	Status          string    `json:"status"`
	CreatedAt       time.Time `json:"created_at"`
	UpdatedAt       time.Time `json:"updated_at"`
}

type DepartmentCreateRequest struct {
	Name           string  `json:"name" binding:"required"`
	HeadProviderID *string `json:"head_provider_id,omitempty"`
}

type DepartmentUpdateRequest struct {
	Name           *string `json:"name,omitempty"`
	HeadProviderID *string `json:"head_provider_id,omitempty"`
	Status         *string `json:"status,omitempty"`
}

type DepartmentListResponse struct {
	Departments []Department `json:"departments"`
	Total       int64        `json:"total"`
	Limit       int          `json:"limit"`
	Offset      int          `json:"offset"`
}
