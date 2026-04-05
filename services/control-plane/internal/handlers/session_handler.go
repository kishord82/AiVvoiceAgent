package handlers

import (
	"net/http"
	"strconv"

	"github.com/gin-gonic/gin"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
	"github.com/vaya-voice/vaya/control-plane/internal/models"
)

type SessionHandler struct {
	pool *pgxpool.Pool
}

func NewSessionHandler(pool *pgxpool.Pool) *SessionHandler {
	return &SessionHandler{pool: pool}
}

// ListSessions returns paginated list of call sessions for tenant
func (h *SessionHandler) ListSessions(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	limit := 20
	offset := 0
	status := c.Query("status")
	sentiment := c.Query("sentiment")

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

	query := `SELECT id, tenant_id, caller_id, provider_id, status, sentiment, duration, transcript_id, created_at, updated_at
	         FROM call_sessions WHERE tenant_id = $1`
	args := []interface{}{tenantID}
	argNum := 2

	if status != "" {
		query += " AND status = $" + strconv.Itoa(argNum)
		args = append(args, status)
		argNum++
	}
	if sentiment != "" {
		query += " AND sentiment = $" + strconv.Itoa(argNum)
		args = append(args, sentiment)
		argNum++
	}

	query += " ORDER BY created_at DESC LIMIT $" + strconv.Itoa(argNum) + " OFFSET $" + strconv.Itoa(argNum+1)
	args = append(args, limit, offset)

	rows, err := db.Query(c.Request.Context(), h.pool, query, args...)
	if err != nil {
		RespondInternalError(c, "failed to query sessions")
		return
	}
	defer rows.Close()

	var sessions []models.CallSession
	for rows.Next() {
		var s models.CallSession
		if err := rows.Scan(&s.ID, &s.TenantID, &s.CallerID, &s.ProviderID, &s.Status, &s.Sentiment, &s.Duration, &s.TranscriptID, &s.CreatedAt, &s.UpdatedAt); err != nil {
			continue
		}
		sessions = append(sessions, s)
	}

	var total int64
	countQuery := `SELECT COUNT(*) FROM call_sessions WHERE tenant_id = $1`
	countArgs := []interface{}{tenantID}
	if status != "" {
		countQuery += " AND status = $2"
		countArgs = append(countArgs, status)
	}
	if sentiment != "" {
		if status != "" {
			countQuery += " AND sentiment = $3"
		} else {
			countQuery += " AND sentiment = $2"
		}
		countArgs = append(countArgs, sentiment)
	}
	if err := db.QueryRow(c.Request.Context(), h.pool, countQuery, countArgs...).Scan(&total); err != nil {
		total = 0
	}

	c.JSON(http.StatusOK, models.CallSessionListResponse{
		Sessions: sessions,
		Total:    total,
		Limit:    limit,
		Offset:   offset,
	})
}

// GetSession returns a single call session
func (h *SessionHandler) GetSession(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	sessionID := c.Param("sid")

	var s models.CallSession
	err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT id, tenant_id, caller_id, provider_id, status, sentiment, duration, transcript_id, recording_url, supervisor_notes, created_at, updated_at, ended_at
		 FROM call_sessions WHERE id = $1 AND tenant_id = $2`,
		sessionID, tenantID,
	).Scan(&s.ID, &s.TenantID, &s.CallerID, &s.ProviderID, &s.Status, &s.Sentiment, &s.Duration, &s.TranscriptID, &s.RecordingURL, &s.SupervisorNotes, &s.CreatedAt, &s.UpdatedAt, &s.EndedAt)

	if err != nil {
		RespondNotFound(c, "session not found")
		return
	}

	c.JSON(http.StatusOK, s)
}

// GetTranscript returns transcript for a call session
func (h *SessionHandler) GetTranscript(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	sessionID := c.Param("sid")

	// Get session
	var s models.CallSession
	err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT id, tenant_id FROM call_sessions WHERE id = $1 AND tenant_id = $2`,
		sessionID, tenantID,
	).Scan(&s.ID, &s.TenantID)

	if err != nil {
		RespondNotFound(c, "session not found")
		return
	}

	// Get transcript turns
	rows, err := db.Query(
		c.Request.Context(),
		h.pool,
		`SELECT id, session_id, speaker, text, timestamp FROM conversation_turns WHERE session_id = $1 ORDER BY timestamp ASC`,
		sessionID,
	)
	if err != nil {
		RespondInternalError(c, "failed to query transcript")
		return
	}
	defer rows.Close()

	var turns []models.ConversationTurn
	for rows.Next() {
		var t models.ConversationTurn
		if err := rows.Scan(&t.ID, &t.SessionID, &t.Speaker, &t.Text, &t.Timestamp); err != nil {
			continue
		}
		turns = append(turns, t)
	}

	// Get supervisor actions
	actionRows, err := db.Query(
		c.Request.Context(),
		h.pool,
		`SELECT id, session_id, action, content, created_at FROM supervisor_actions WHERE session_id = $1 ORDER BY created_at ASC`,
		sessionID,
	)
	if err != nil {
		RespondInternalError(c, "failed to query supervisor actions")
		return
	}
	defer actionRows.Close()

	var actions []models.SupervisorAction
	for actionRows.Next() {
		var a models.SupervisorAction
		if err := actionRows.Scan(&a.ID, &a.SessionID, &a.Action, &a.Content, &a.CreatedAt); err != nil {
			continue
		}
		actions = append(actions, a)
	}

	c.JSON(http.StatusOK, models.TranscriptResponse{
		SessionID: sessionID,
		Turns:     turns,
		Actions:   actions,
	})
}

// AddSupervisorAction adds a supervisor action to a session
func (h *SessionHandler) AddSupervisorAction(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	sessionID := c.Param("sid")

	var req struct {
		Action  string `json:"action" binding:"required,oneof=whisper pause takeover"`
		Content string `json:"content" binding:"required"`
	}

	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	// Verify session exists and belongs to tenant
	var exists bool
	if err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT EXISTS(SELECT 1 FROM call_sessions WHERE id = $1 AND tenant_id = $2)`,
		sessionID, tenantID,
	).Scan(&exists); err != nil || !exists {
		RespondNotFound(c, "session not found")
		return
	}

	// Log supervisor action
	_, err := h.pool.Exec(
		c.Request.Context(),
		`INSERT INTO supervisor_actions (id, session_id, action, content, created_at)
		 VALUES (gen_random_uuid(), $1, $2, $3, NOW())`,
		sessionID, req.Action, req.Content,
	)

	if err != nil {
		RespondInternalError(c, "failed to add supervisor action")
		return
	}

	c.JSON(http.StatusCreated, gin.H{
		"message": "supervisor action recorded",
		"action":  req.Action,
	})
}
