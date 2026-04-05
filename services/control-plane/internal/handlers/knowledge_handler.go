package handlers

import (
	"context"
	"net/http"
	"strconv"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/cache"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
	"github.com/vaya-voice/vaya/control-plane/internal/models"
)

type KnowledgeHandler struct {
	pool *pgxpool.Pool
}

func NewKnowledgeHandler(pool *pgxpool.Pool) *KnowledgeHandler {
	return &KnowledgeHandler{pool: pool}
}

// ListKnowledge returns paginated list of knowledge entries for tenant
func (h *KnowledgeHandler) ListKnowledge(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	limit := 20
	offset := 0

	if l := c.Query("limit"); l != "" {
		if parsed, err := strconv.Atoi(l); err == nil && parsed > 0 && parsed <= 100 {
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
		`SELECT id, tenant_id, category, intent, question, answer, confidence, created_at, updated_at
		 FROM knowledge_entries WHERE tenant_id = $1 ORDER BY created_at DESC LIMIT $2 OFFSET $3`,
		tenantID, limit, offset,
	)
	if err != nil {
		RespondInternalError(c, "failed to query knowledge entries")
		return
	}
	defer rows.Close()

	var entries []models.KnowledgeEntry
	for rows.Next() {
		var e models.KnowledgeEntry
		if err := rows.Scan(&e.ID, &e.TenantID, &e.Category, &e.Intent, &e.Question, &e.Answer, &e.Confidence, &e.CreatedAt, &e.UpdatedAt); err != nil {
			RespondInternalError(c, "failed to scan knowledge entry")
			return
		}
		entries = append(entries, e)
	}

	var total int64
	if err := db.QueryRow(c.Request.Context(), h.pool, `SELECT COUNT(*) FROM knowledge_entries WHERE tenant_id = $1`, tenantID).Scan(&total); err != nil {
		total = 0
	}

	c.JSON(http.StatusOK, models.KnowledgeListResponse{
		Entries: entries,
		Total:   total,
		Limit:   limit,
		Offset:  offset,
	})
}

// CreateKnowledge creates a knowledge entry
func (h *KnowledgeHandler) CreateKnowledge(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	var req models.KnowledgeCreateRequest

	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	id := uuid.New().String()
	confidence := req.Confidence
	if confidence == 0 {
		confidence = 0.8
	}

	err := db.WithTransaction(c.Request.Context(), h.pool, func(tx pgx.Tx) error {
		_, err := h.pool.Exec(
			c.Request.Context(),
			`INSERT INTO knowledge_entries (id, tenant_id, category, intent, question, answer, confidence, created_at, updated_at)
			 VALUES ($1, $2, $3, $4, $5, $6, $7, NOW(), NOW())`,
			id, tenantID, req.Category, req.Intent, req.Question, req.Answer, confidence,
		)
		return err
	})

	if err != nil {
		RespondInternalError(c, "failed to create knowledge entry")
		return
	}

	// Invalidate cache for tenant
	_ = cache.InvalidateTenant(context.Background(), tenantID)

	c.JSON(http.StatusCreated, gin.H{
		"id":         id,
		"category":   req.Category,
		"intent":     req.Intent,
		"confidence": confidence,
	})
}

// UpdateKnowledge updates a knowledge entry
func (h *KnowledgeHandler) UpdateKnowledge(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	entryID := c.Param("id")

	var req models.KnowledgeUpdateRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	query := `UPDATE knowledge_entries SET updated_at = NOW()`
	args := []interface{}{tenantID, entryID}
	argNum := 3

	if req.Category != nil {
		query += ", category = $" + strconv.Itoa(argNum)
		args = append(args, *req.Category)
		argNum++
	}
	if req.Intent != nil {
		query += ", intent = $" + strconv.Itoa(argNum)
		args = append(args, *req.Intent)
		argNum++
	}
	if req.Question != nil {
		query += ", question = $" + strconv.Itoa(argNum)
		args = append(args, *req.Question)
		argNum++
	}
	if req.Answer != nil {
		query += ", answer = $" + strconv.Itoa(argNum)
		args = append(args, *req.Answer)
		argNum++
	}
	if req.Confidence != nil {
		query += ", confidence = $" + strconv.Itoa(argNum)
		args = append(args, *req.Confidence)
		argNum++
	}

	query += " WHERE id = $2 AND tenant_id = $1"

	_, err := h.pool.Exec(c.Request.Context(), query, args...)
	if err != nil {
		RespondInternalError(c, "failed to update knowledge entry")
		return
	}

	_ = cache.InvalidateTenant(context.Background(), tenantID)

	c.JSON(http.StatusOK, gin.H{"message": "knowledge entry updated"})
}

// DeleteKnowledge deletes a knowledge entry
func (h *KnowledgeHandler) DeleteKnowledge(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	entryID := c.Param("id")

	_, err := h.pool.Exec(
		c.Request.Context(),
		`DELETE FROM knowledge_entries WHERE id = $1 AND tenant_id = $2`,
		entryID, tenantID,
	)

	if err != nil {
		RespondInternalError(c, "failed to delete knowledge entry")
		return
	}

	_ = cache.InvalidateTenant(context.Background(), tenantID)

	c.JSON(http.StatusOK, gin.H{"message": "knowledge entry deleted"})
}

// SearchKnowledge searches knowledge entries by intent/question
func (h *KnowledgeHandler) SearchKnowledge(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	query := c.Query("q")
	limit := 20
	offset := 0

	if query == "" {
		RespondBadRequest(c, "missing search query")
		return
	}

	if l := c.Query("limit"); l != "" {
		if parsed, err := strconv.Atoi(l); err == nil && parsed > 0 && parsed <= 100 {
			limit = parsed
		}
	}

	rows, err := db.Query(
		c.Request.Context(),
		h.pool,
		`SELECT id, tenant_id, category, intent, question, answer, confidence, created_at, updated_at
		 FROM knowledge_entries WHERE tenant_id = $1 AND (intent ILIKE $2 OR question ILIKE $2)
		 ORDER BY confidence DESC LIMIT $3 OFFSET $4`,
		tenantID, "%"+query+"%", limit, offset,
	)
	if err != nil {
		RespondInternalError(c, "failed to search knowledge entries")
		return
	}
	defer rows.Close()

	var entries []models.KnowledgeEntry
	for rows.Next() {
		var e models.KnowledgeEntry
		if err := rows.Scan(&e.ID, &e.TenantID, &e.Category, &e.Intent, &e.Question, &e.Answer, &e.Confidence, &e.CreatedAt, &e.UpdatedAt); err != nil {
			continue
		}
		entries = append(entries, e)
	}

	c.JSON(http.StatusOK, gin.H{
		"entries": entries,
		"query":   query,
		"count":   len(entries),
	})
}
