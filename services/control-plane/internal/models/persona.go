package models

import (
	"time"
)

type VoicePersona struct {
	ID          string                 `json:"id"`
	TenantID    string                 `json:"tenant_id"`
	Name        string                 `json:"name"`
	VoiceID     string                 `json:"voice_id,omitempty"`
	Personality map[string]interface{} `json:"personality,omitempty"`
	Language    string                 `json:"language"`
	Status      string                 `json:"status"`
	CreatedAt   time.Time              `json:"created_at"`
	UpdatedAt   time.Time              `json:"updated_at"`
}

type VoicePersonaCreateRequest struct {
	Name        string                 `json:"name" binding:"required"`
	VoiceID     string                 `json:"voice_id,omitempty"`
	Personality map[string]interface{} `json:"personality,omitempty"`
	Language    string                 `json:"language"`
}

type VoicePersonaUpdateRequest struct {
	Name        *string                `json:"name,omitempty"`
	VoiceID     *string                `json:"voice_id,omitempty"`
	Personality map[string]interface{} `json:"personality,omitempty"`
	Language    *string                `json:"language,omitempty"`
	Status      *string                `json:"status,omitempty"`
}

type VoicePersonaListResponse struct {
	Personas []VoicePersona `json:"personas"`
	Total    int64          `json:"total"`
	Limit    int            `json:"limit"`
	Offset   int            `json:"offset"`
}
