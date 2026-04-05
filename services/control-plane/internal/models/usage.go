package models

import (
	"time"
)

type UsageRecord struct {
	ID              string    `json:"id"`
	TenantID        string    `json:"tenant_id"`
	MetricType      string    `json:"metric_type"` // "calls", "minutes", "tokens", "api_requests"
	Amount          int64     `json:"amount"`
	LLMTier         string    `json:"llm_tier,omitempty"` // "gpt3.5", "gpt4", etc.
	Cost            float64   `json:"cost"`
	CorrelationID   string    `json:"correlation_id,omitempty"`
	CreatedAt       time.Time `json:"created_at"`
}

type UsageDailySummary struct {
	ID              string                 `json:"id"`
	TenantID        string                 `json:"tenant_id"`
	Date            string                 `json:"date"` // YYYY-MM-DD
	Metrics         map[string]interface{} `json:"metrics"`
	TotalCost       float64                `json:"total_cost"`
	CreatedAt       time.Time              `json:"created_at"`
}

type UsageResponse struct {
	TenantID        string          `json:"tenant_id"`
	Period          string          `json:"period"` // "current" or specific period
	TotalCalls      int64           `json:"total_calls"`
	TotalMinutes    int64           `json:"total_minutes"`
	TotalTokens     int64           `json:"total_tokens"`
	TotalAPIRequests int64          `json:"total_api_requests"`
	TotalCost       float64         `json:"total_cost"`
	BreakdownByTier map[string]interface{} `json:"breakdown_by_tier,omitempty"`
	CreatedAt       time.Time       `json:"created_at"`
}

type UsageDailySummaryListResponse struct {
	Summaries []UsageDailySummary `json:"summaries"`
	Total     int64               `json:"total"`
	Limit     int                 `json:"limit"`
	Offset    int                 `json:"offset"`
}

type UsageFilterRequest struct {
	StartDate string `form:"start_date,omitempty"`
	EndDate   string `form:"end_date,omitempty"`
	Limit     int    `form:"limit"`
	Offset    int    `form:"offset"`
}
