package handlers

import (
	"database/sql/driver"
	"encoding/json"
	"net/http"
	"strconv"

	"github.com/gin-gonic/gin"
	"github.com/google/uuid"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/db"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
	"github.com/vaya-voice/vaya/control-plane/internal/models"
)

type PersonaHandler struct {
	pool *pgxpool.Pool
}

func NewPersonaHandler(pool *pgxpool.Pool) *PersonaHandler {
	return &PersonaHandler{pool: pool}
}

// ListPersonas returns paginated list of voice personas for tenant
func (h *PersonaHandler) ListPersonas(c *gin.Context) {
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
		`SELECT id, tenant_id, name, voice_id, personality, language, status, created_at, updated_at
		 FROM voice_personas WHERE tenant_id = $1 ORDER BY name ASC LIMIT $2 OFFSET $3`,
		tenantID, limit, offset,
	)
	if err != nil {
		RespondInternalError(c, "failed to query personas")
		return
	}
	defer rows.Close()

	var personas []models.VoicePersona
	for rows.Next() {
		var p models.VoicePersona
		var personalityJSON []byte

		if err := rows.Scan(&p.ID, &p.TenantID, &p.Name, &p.VoiceID, &personalityJSON, &p.Language, &p.Status, &p.CreatedAt, &p.UpdatedAt); err != nil {
			RespondInternalError(c, "failed to scan persona")
			return
		}

		if personalityJSON != nil {
			_ = json.Unmarshal(personalityJSON, &p.Personality)
		}

		personas = append(personas, p)
	}

	var total int64
	if err := db.QueryRow(c.Request.Context(), h.pool, `SELECT COUNT(*) FROM voice_personas WHERE tenant_id = $1`, tenantID).Scan(&total); err != nil {
		total = 0
	}

	c.JSON(http.StatusOK, models.VoicePersonaListResponse{
		Personas: personas,
		Total:    total,
		Limit:    limit,
		Offset:   offset,
	})
}

// GetPersona returns a single voice persona
func (h *PersonaHandler) GetPersona(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	personaID := c.Param("id")

	var p models.VoicePersona
	var personalityJSON []byte

	err := db.QueryRow(
		c.Request.Context(),
		h.pool,
		`SELECT id, tenant_id, name, voice_id, personality, language, status, created_at, updated_at
		 FROM voice_personas WHERE id = $1 AND tenant_id = $2`,
		personaID, tenantID,
	).Scan(&p.ID, &p.TenantID, &p.Name, &p.VoiceID, &personalityJSON, &p.Language, &p.Status, &p.CreatedAt, &p.UpdatedAt)

	if err != nil {
		RespondNotFound(c, "persona not found")
		return
	}

	if personalityJSON != nil {
		_ = json.Unmarshal(personalityJSON, &p.Personality)
	}

	c.JSON(http.StatusOK, p)
}

// CreatePersona creates a new voice persona
func (h *PersonaHandler) CreatePersona(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	var req models.VoicePersonaCreateRequest

	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	id := uuid.New().String()
	status := "active"
	language := req.Language
	if language == "" {
		language = "en-US"
	}

	personalityJSON, _ := json.Marshal(req.Personality)

	err := db.WithTransaction(c.Request.Context(), h.pool, func(tx pgx.Tx) error {
		_, err := h.pool.Exec(
			c.Request.Context(),
			`INSERT INTO voice_personas (id, tenant_id, name, voice_id, personality, language, status, created_at, updated_at)
			 VALUES ($1, $2, $3, $4, $5, $6, $7, NOW(), NOW())`,
			id, tenantID, req.Name, req.VoiceID, personalityJSON, language, status,
		)
		return err
	})

	if err != nil {
		RespondInternalError(c, "failed to create persona")
		return
	}

	c.JSON(http.StatusCreated, gin.H{
		"id":       id,
		"name":     req.Name,
		"voice_id": req.VoiceID,
		"language": language,
		"status":   status,
	})
}

// UpdatePersona updates a voice persona
func (h *PersonaHandler) UpdatePersona(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	personaID := c.Param("id")

	var req models.VoicePersonaUpdateRequest
	if err := c.ShouldBindJSON(&req); err != nil {
		RespondBadRequest(c, "invalid request: "+err.Error())
		return
	}

	query := `UPDATE voice_personas SET updated_at = NOW()`
	args := []interface{}{tenantID, personaID}
	argNum := 3

	if req.Name != nil {
		query += ", name = $" + strconv.Itoa(argNum)
		args = append(args, *req.Name)
		argNum++
	}
	if req.VoiceID != nil {
		query += ", voice_id = $" + strconv.Itoa(argNum)
		args = append(args, *req.VoiceID)
		argNum++
	}
	if req.Personality != nil {
		personalityJSON, _ := json.Marshal(req.Personality)
		query += ", personality = $" + strconv.Itoa(argNum)
		args = append(args, personalityJSON)
		argNum++
	}
	if req.Language != nil {
		query += ", language = $" + strconv.Itoa(argNum)
		args = append(args, *req.Language)
		argNum++
	}
	if req.Status != nil {
		query += ", status = $" + strconv.Itoa(argNum)
		args = append(args, *req.Status)
		argNum++
	}

	query += " WHERE id = $2 AND tenant_id = $1"

	_, err := h.pool.Exec(c.Request.Context(), query, args...)
	if err != nil {
		RespondInternalError(c, "failed to update persona")
		return
	}

	c.JSON(http.StatusOK, gin.H{"message": "persona updated"})
}

// PersonalityMap is a type alias for implementing sql.Valuer for JSONB
type PersonalityMap map[string]interface{}

// Value implements sql.Valuer for PersonalityMap
func (m PersonalityMap) Value() (driver.Value, error) {
	return json.Marshal(m)
}
