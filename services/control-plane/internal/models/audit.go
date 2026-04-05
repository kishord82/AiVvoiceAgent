package models

import (
	"time"
)

type AuditEntry struct {
	ID            string                 `json:"id"`
	TenantID      string                 `json:"tenant_id"`
	UserID        string                 `json:"user_id"`
	Action        string                 `json:"action"`
	ResourceType  string                 `json:"resource_type"`
	ResourceID    string                 `json:"resource_id"`
	Changes       map[string]interface{} `json:"changes,omitempty"`
	CorrelationID string                 `json:"correlation_id"`
	PreviousHash  string                 `json:"previous_hash,omitempty"`
	CurrentHash   string                 `json:"current_hash,omitempty"`
	CreatedAt     time.Time              `json:"created_at"`
}

type PHIAccessEntry struct {
	ID            string    `json:"id"`
	TenantID      string    `json:"tenant_id"`
	UserID        string    `json:"user_id"`
	SessionID     string    `json:"session_id"`
	PHIType       string    `json:"phi_type"` // "patient_name", "ssn", "medical_record", etc.
	AccessType    string    `json:"access_type"` // "read", "write", "delete"
	Reason        string    `json:"reason"`
	CorrelationID string    `json:"correlation_id"`
	CreatedAt     time.Time `json:"created_at"`
}

type AuditListResponse struct {
	Entries []AuditEntry `json:"entries"`
	Total   int64        `json:"total"`
	Limit   int          `json:"limit"`
	Offset  int          `json:"offset"`
}

type PHIAccessListResponse struct {
	Entries []PHIAccessEntry `json:"entries"`
	Total   int64            `json:"total"`
	Limit   int              `json:"limit"`
	Offset  int              `json:"offset"`
}

type AuditFilterRequest struct {
	Action       string `form:"action,omitempty"`
	ResourceType string `form:"resource_type,omitempty"`
	UserID       string `form:"user_id,omitempty"`
	StartDate    string `form:"start_date,omitempty"`
	EndDate      string `form:"end_date,omitempty"`
	Limit        int    `form:"limit"`
	Offset       int    `form:"offset"`
}
