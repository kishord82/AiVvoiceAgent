package models

import (
	"time"
)

type KnowledgeEntry struct {
	ID           string    `json:"id"`
	TenantID     string    `json:"tenant_id"`
	Category     string    `json:"category"`
	Intent       string    `json:"intent"`
	Question     string    `json:"question"`
	Answer       string    `json:"answer"`
	Tags         []string  `json:"tags,omitempty"`
	Confidence   float32   `json:"confidence"`
	CreatedAt    time.Time `json:"created_at"`
	UpdatedAt    time.Time `json:"updated_at"`
}

type KnowledgeCreateRequest struct {
	Category   string   `json:"category" binding:"required"`
	Intent     string   `json:"intent" binding:"required"`
	Question   string   `json:"question" binding:"required"`
	Answer     string   `json:"answer" binding:"required"`
	Tags       []string `json:"tags,omitempty"`
	Confidence float32  `json:"confidence"`
}

type KnowledgeUpdateRequest struct {
	Category   *string  `json:"category,omitempty"`
	Intent     *string  `json:"intent,omitempty"`
	Question   *string  `json:"question,omitempty"`
	Answer     *string  `json:"answer,omitempty"`
	Tags       []string `json:"tags,omitempty"`
	Confidence *float32 `json:"confidence,omitempty"`
}

type KnowledgeListResponse struct {
	Entries []KnowledgeEntry `json:"entries"`
	Total   int64            `json:"total"`
	Limit   int              `json:"limit"`
	Offset  int              `json:"offset"`
}

type KnowledgeSearchRequest struct {
	Query  string `json:"query" binding:"required"`
	Limit  int    `json:"limit"`
	Offset int    `json:"offset"`
}
