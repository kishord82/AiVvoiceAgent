package models

import (
	"time"
)

type CallSession struct {
	ID               string              `json:"id"`
	TenantID         string              `json:"tenant_id"`
	CallerID         string              `json:"caller_id"`
	ProviderID       string              `json:"provider_id,omitempty"`
	Status           string              `json:"status"`
	Sentiment        string              `json:"sentiment,omitempty"`
	Duration         int                 `json:"duration"`
	TranscriptID     string              `json:"transcript_id,omitempty"`
	RecordingURL     string              `json:"recording_url,omitempty"`
	SupervisorNotes  string              `json:"supervisor_notes,omitempty"`
	CreatedAt        time.Time           `json:"created_at"`
	UpdatedAt        time.Time           `json:"updated_at"`
	EndedAt          *time.Time          `json:"ended_at,omitempty"`
}

type ConversationTurn struct {
	ID        string    `json:"id"`
	SessionID string    `json:"session_id"`
	Speaker   string    `json:"speaker"` // "agent" or "user"
	Text      string    `json:"text"`
	Timestamp time.Time `json:"timestamp"`
}

type SupervisorAction struct {
	ID        string    `json:"id"`
	SessionID string    `json:"session_id"`
	Action    string    `json:"action"` // "whisper", "pause", "takeover"
	Content   string    `json:"content"`
	CreatedAt time.Time `json:"created_at"`
}

type CallSessionListResponse struct {
	Sessions []CallSession `json:"sessions"`
	Total    int64         `json:"total"`
	Limit    int           `json:"limit"`
	Offset   int           `json:"offset"`
}

type TranscriptResponse struct {
	SessionID string              `json:"session_id"`
	Turns     []ConversationTurn  `json:"turns"`
	Actions   []SupervisorAction  `json:"actions,omitempty"`
}

type CallSessionFilterRequest struct {
	Status     string `form:"status,omitempty"`
	Sentiment  string `form:"sentiment,omitempty"`
	StartDate  string `form:"start_date,omitempty"`
	EndDate    string `form:"end_date,omitempty"`
	Limit      int    `form:"limit"`
	Offset     int    `form:"offset"`
}
