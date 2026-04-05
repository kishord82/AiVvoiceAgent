package handlers

import (
	"net/http"

	"github.com/gin-gonic/gin"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
)

type ErrorResponse struct {
	Error         string `json:"error"`
	Code          string `json:"code,omitempty"`
	CorrelationID string `json:"correlation_id"`
}

func RespondError(c *gin.Context, statusCode int, errorCode, errorMsg string) {
	c.JSON(statusCode, ErrorResponse{
		Error:         errorMsg,
		Code:          errorCode,
		CorrelationID: middleware.GetCorrelationID(c),
	})
}

func RespondBadRequest(c *gin.Context, msg string) {
	RespondError(c, http.StatusBadRequest, "BAD_REQUEST", msg)
}

func RespondUnauthorized(c *gin.Context, msg string) {
	RespondError(c, http.StatusUnauthorized, "UNAUTHORIZED", msg)
}

func RespondForbidden(c *gin.Context, msg string) {
	RespondError(c, http.StatusForbidden, "FORBIDDEN", msg)
}

func RespondNotFound(c *gin.Context, msg string) {
	RespondError(c, http.StatusNotFound, "NOT_FOUND", msg)
}

func RespondConflict(c *gin.Context, msg string) {
	RespondError(c, http.StatusConflict, "CONFLICT", msg)
}

func RespondInternalError(c *gin.Context, msg string) {
	RespondError(c, http.StatusInternalServerError, "INTERNAL_ERROR", msg)
}
