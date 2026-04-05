package models

import (
	"time"
)

type Provider struct {
	ID           string    `json:"id"`
	TenantID     string    `json:"tenant_id"`
	Name         string    `json:"name"`
	Title        string    `json:"title"`
	Department   string    `json:"department"`
	Phone        string    `json:"phone"`
	Email        string    `json:"email"`
	PhoneticAlias string   `json:"phonetic_alias,omitempty"`
	Status       string    `json:"status"`
	CreatedAt    time.Time `json:"created_at"`
	UpdatedAt    time.Time `json:"updated_at"`
}

type ProviderCreateRequest struct {
	Name          string `json:"name" binding:"required"`
	Title         string `json:"title" binding:"required"`
	Department    string `json:"department" binding:"required"`
	Phone         string `json:"phone" binding:"required"`
	Email         string `json:"email" binding:"required,email"`
	PhoneticAlias string `json:"phonetic_alias,omitempty"`
}

type ProviderUpdateRequest struct {
	Name          *string `json:"name,omitempty"`
	Title         *string `json:"title,omitempty"`
	Department    *string `json:"department,omitempty"`
	Phone         *string `json:"phone,omitempty"`
	Email         *string `json:"email,omitempty"`
	PhoneticAlias *string `json:"phonetic_alias,omitempty"`
	Status        *string `json:"status,omitempty"`
}

type ProviderListResponse struct {
	Providers []Provider `json:"providers"`
	Total     int64      `json:"total"`
	Limit     int        `json:"limit"`
	Offset    int        `json:"offset"`
}

type ProviderSearchRequest struct {
	Query  string `json:"query" binding:"required"`
	Limit  int    `json:"limit"`
	Offset int    `json:"offset"`
}
