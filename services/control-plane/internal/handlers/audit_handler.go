package handlers

import (
	"net/http"
	"strconv"

	"github.com/gin-gonic/gin"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/auth"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
	"github.com/vaya-voice/vaya/control-plane/internal/models"
)

type AuditHandler struct {
	pool *pgxpool.Pool
}

func NewAuditHandler(pool *pgxpool.Pool) *AuditHandler {
	return &AuditHandler{pool: pool}
}

// GetAuditLog returns paginated audit log for tenant (admin only)
func (h *AuditHandler) GetAuditLog(c *gin.Context) {
	claims, err := auth.GetClaims(c)
	if err != nil || !claims.IsAdmin() {
		RespondForbidden(c, "audit log access denied")
		return
	}

	tenantID, _ := middleware.GetTenantID(c)
	limit := 50
	offset := 0

	if l := c.Query("limit"); l != "" {
		if parsed, err := strconv.Atoi(l); err == nil && parsed > 0 && parsed <= 500 {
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
		`SELECT id, tenant_id, user_id, action, resource_type, resource_id, correlation_id, created_at
		 FROM audit_log WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT $2 OFFSET $3`,
		tenantID, limit, offset,
	)
	if err != nil {
		RespondInternalError(c, "failed to query audit log")
		return
	}
	defer rows.Close()

	var entries []models.AuditEntry
	for rows.Next() {
		var e models.AuditEntry
		if err := rows.Scan(&e.ID, &e.TenantID, &e.UserID, &e.Action, &e.ResourceType, &e.ResourceID, &e.CorrelationID, &e.CreatedAt); err != nil {
			continue
		}
		entries = append(entries, e)
	}

	var total int64
	if err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT COUNT(*) FROM audit_log WHERE tenant_id = $1`,
		tenantID,
	).Scan(&total); err != nil {
		total = 0
	}

	c.JSON(http.StatusOK, models.AuditListResponse{
		Entries: entries,
		Total:   total,
		Limit:   limit,
		Offset:  offset,
	})
}

// GetPHIAccessLog returns PHI access audit log (HIPAA compliance)
func (h *AuditHandler) GetPHIAccessLog(c *gin.Context) {
	claims, err := auth.GetClaims(c)
	if err != nil || !claims.IsAdmin() {
		RespondForbidden(c, "phi access log denied")
		return
	}

	tenantID, _ := middleware.GetTenantID(c)
	limit := 50
	offset := 0

	if l := c.Query("limit"); l != "" {
		if parsed, err := strconv.Atoi(l); err == nil && parsed > 0 && parsed <= 500 {
			limit = parsed
		}
	}

	rows, err := db.Query(
		c.Request.Context(),
		h.pool,
		`SELECT id, tenant_id, user_id, session_id, phi_type, access_type, reason, correlation_id, created_at
		 FROM phi_access_log WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT $2 OFFSET $3`,
		tenantID, limit, offset,
	)
	if err != nil {
		RespondInternalError(c, "failed to query phi access log")
		return
	}
	defer rows.Close()

	var entries []models.PHIAccessEntry
	for rows.Next() {
		var e models.PHIAccessEntry
		if err := rows.Scan(&e.ID, &e.TenantID, &e.UserID, &e.SessionID, &e.PHIType, &e.AccessType, &e.Reason, &e.CorrelationID, &e.CreatedAt); err != nil {
			continue
		}
		entries = append(entries, e)
	}

	var total int64
	if err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT COUNT(*) FROM phi_access_log WHERE tenant_id = $1`,
		tenantID,
	).Scan(&total); err != nil {
		total = 0
	}

	c.JSON(http.StatusOK, models.PHIAccessListResponse{
		Entries: entries,
		Total:   total,
		Limit:   limit,
		Offset:  offset,
	})
}

// LogAuditEntry creates an audit entry
func (h *AuditHandler) LogAuditEntry(c *gin.Context) {
	tenantID, userID := middleware.GetTenantID(c)
	correlationID := middleware.GetCorrelationID(c)

	var req struct {
		Action       string                 `json:"action" binding:"required"`
		ResourceType string                 `json:"resource_type" binding:"required"`
		ResourceID   string                 `json:"resource_id" binding:"required"`
		Changes      map[string]interface{} `json:"changes,omitempty"`
	}

	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	_, err := h.pool.Exec(
		c.Request.Context(),
		`INSERT INTO audit_log (id, tenant_id, user_id, action, resource_type, resource_id, correlation_id, created_at)
		 VALUES (gen_random_uuid(), $1, $2, $3, $4, $5, $6, NOW())`,
		tenantID, userID, req.Action, req.ResourceType, req.ResourceID, correlationID,
	)

	if err != nil {
		RespondInternalError(c, "failed to log audit entry")
		return
	}

	c.JSON(http.StatusCreated, gin.H{
		"message": "audit entry logged",
	})
}

// LogPHIAccess logs PHI access for compliance
func (h *AuditHandler) LogPHIAccess(c *gin.Context) {
	tenantID, userID := middleware.GetTenantID(c)
	correlationID := middleware.GetCorrelationID(c)

	var req struct {
		SessionID  string `json:"session_id" binding:"required"`
		PHIType    string `json:"phi_type" binding:"required"`
		AccessType string `json:"access_type" binding:"required"`
		Reason     string `json:"reason" binding:"required"`
	}

	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	_, err := h.pool.Exec(
		c.Request.Context(),
		`INSERT INTO phi_access_log (id, tenant_id, user_id, session_id, phi_type, access_type, reason, correlation_id, created_at)
		 VALUES (gen_random_uuid(), $1, $2, $3, $4, $5, $6, $7, NOW())`,
		tenantID, userID, req.SessionID, req.PHIType, req.AccessType, req.Reason, correlationID,
	)

	if err != nil {
		RespondInternalError(c, "failed to log phi access")
		return
	}

	c.JSON(http.StatusCreated, gin.H{
		"message": "phi access logged",
	})
}
