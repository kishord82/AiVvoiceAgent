package auth

import "errors"

var (
	ErrNoClaims      = errors.New("no claims in context")
	ErrInvalidClaims = errors.New("invalid claims type")
	ErrInvalidToken  = errors.New("invalid token")
)
