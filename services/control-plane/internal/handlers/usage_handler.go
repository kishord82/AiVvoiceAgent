package handlers

import (
	"net/http"
	"strconv"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
	"github.com/vaya-voice/vaya/control-plane/internal/models"
)

type UsageHandler struct {
	pool *pgxpool.Pool
}

func NewUsageHandler(pool *pgxpool.Pool) *UsageHandler {
	return &UsageHandler{pool: pool}
}

// GetUsage returns current period usage for tenant
func (h *UsageHandler) GetUsage(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	now := time.Now()
	monthStart := time.Date(now.Year(), now.Month(), 1, 0, 0, 0, 0, time.UTC)

	var calls, minutes, tokens, requests int64
	var totalCost float64

	// Get calls count
	if err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT COUNT(*) FROM call_sessions WHERE tenant_id = $1 AND created_at >= $2`,
		tenantID, monthStart,
	).Scan(&calls); err != nil {
		calls = 0
	}

	// Get total minutes
	if err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT COALESCE(SUM(duration), 0) FROM call_sessions WHERE tenant_id = $1 AND created_at >= $2`,
		tenantID, monthStart,
	).Scan(&minutes); err != nil {
		minutes = 0
	}

	// Get total cost
	if err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT COALESCE(SUM(cost), 0) FROM usage_records WHERE tenant_id = $1 AND created_at >= $2`,
		tenantID, monthStart,
	).Scan(&totalCost); err != nil {
		totalCost = 0
	}

	c.JSON(http.StatusOK, models.UsageResponse{
		TenantID:         tenantID,
		Period:           "current",
		TotalCalls:       calls,
		TotalMinutes:     minutes,
		TotalTokens:      tokens,
		TotalAPIRequests: requests,
		TotalCost:        totalCost,
		CreatedAt:        now,
	})
}

// GetDailyUsage returns daily usage summaries for tenant
func (h *UsageHandler) GetDailyUsage(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	limit := 30
	offset := 0

	if l := c.Query("limit"); l != "" {
		if parsed, err := strconv.Atoi(l); err == nil && parsed > 0 && parsed <= 365 {
			limit = parsed
		}
	}
	if o := c.Query("offset"); o != "" {
		if parsed, err := strconv.Atoi(o); err == nil && parsed >= 0 {
			offset = parsed
		}
	}

	rows, err := db.Query(
		c.Request.Context(),
		h.pool,
		`SELECT id, tenant_id, date, total_cost, created_at FROM usage_daily_summaries
		 WHERE tenant_id = $1 ORDER BY date DESC LIMIT $2 OFFSET $3`,
		tenantID, limit, offset,
	)
	if err != nil {
		RespondInternalError(c, "failed to query daily usage")
		return
	}
	defer rows.Close()

	var summaries []models.UsageDailySummary
	for rows.Next() {
		var s models.UsageDailySummary
		if err := rows.Scan(&s.ID, &s.TenantID, &s.Date, &s.TotalCost, &s.CreatedAt); err != nil {
			continue
		}
		s.Metrics = make(map[string]interface{})
		summaries = append(summaries, s)
	}

	var total int64
	if err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT COUNT(*) FROM usage_daily_summaries WHERE tenant_id = $1`,
		tenantID,
	).Scan(&total); err != nil {
		total = 0
	}

	c.JSON(http.StatusOK, models.UsageDailySummaryListResponse{
		Summaries: summaries,
		Total:     total,
		Limit:     limit,
		Offset:    offset,
	})
}

// RecordUsage records a usage event
func (h *UsageHandler) RecordUsage(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)

	var req struct {
		MetricType string  `json:"metric_type" binding:"required"`
		Amount     int64   `json:"amount" binding:"required"`
		LLMTier    string  `json:"llm_tier,omitempty"`
		Cost       float64 `json:"cost" binding:"required"`
	}

	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	_, err := h.pool.Exec(
		c.Request.Context(),
		`INSERT INTO usage_records (id, tenant_id, metric_type, amount, llm_tier, cost, created_at)
		 VALUES (gen_random_uuid(), $1, $2, $3, $4, $5, NOW())`,
		tenantID, req.MetricType, req.Amount, req.LLMTier, req.Cost,
	)

	if err != nil {
		RespondInternalError(c, "failed to record usage")
		return
	}

	c.JSON(http.StatusCreated, gin.H{
		"message": "usage recorded",
	})
}
