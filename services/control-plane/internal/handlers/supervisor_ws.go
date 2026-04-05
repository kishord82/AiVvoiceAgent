package handlers

import (
	"net/http"
	"sync"
	"time"

	"github.com/gin-gonic/gin"
	"github.com/gorilla/websocket"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/vaya-voice/vaya/control-plane/internal/middleware"
)

type SupervisorWSHandler struct {
	pool *pgxpool.Pool
	hub  *ConnectionHub
}

type ConnectionHub struct {
	rooms      map[string]*Room
	roomsMutex sync.RWMutex
}

type Room struct {
	connections map[*Connection]bool
	connMutex   sync.RWMutex
	broadcast   chan interface{}
}

type Connection struct {
	ws     *websocket.Conn
	room   *Room
	send   chan interface{}
	userID string
}

type SupervisorMessage struct {
	Type    string      `json:"type"` // "call_event", "sentiment", "whisper_request"
	Payload interface{} `json:"payload"`
}

type CallEvent struct {
	SessionID  string `json:"session_id"`
	CallerID   string `json:"caller_id"`
	Event      string `json:"event"` // "started", "ended", "transferred"
	Timestamp  int64  `json:"timestamp"`
}

type SentimentUpdate struct {
	SessionID  string  `json:"session_id"`
	Sentiment  string  `json:"sentiment"` // "positive", "negative", "neutral"
	Confidence float32 `json:"confidence"`
}

type WhisperRequest struct {
	SessionID string `json:"session_id"`
	Message   string `json:"message"`
}

var upgrader = websocket.Upgrader{
	ReadBufferSize:  1024,
	WriteBufferSize: 1024,
	CheckOrigin: func(r *http.Request) bool {
		return true // In production, validate origin properly
	},
}

func NewSupervisorWSHandler(pool *pgxpool.Pool) *SupervisorWSHandler {
	return &SupervisorWSHandler{
		pool: pool,
		hub: &ConnectionHub{
			rooms: make(map[string]*Room),
		},
	}
}

// HandleSupervisorWebSocket upgrades HTTP connection to WebSocket
func (h *SupervisorWSHandler) HandleSupervisorWebSocket(c *gin.Context) {
	tenantID, _ := middleware.GetTenantID(c)
	userID, _ := middleware.GetUserID(c)

	ws, err := upgrader.Upgrade(c.Writer, c.Request, nil)
	if err != nil {
		RespondInternalError(c, "failed to upgrade websocket: "+err.Error())
		return
	}

	// Get or create room for tenant
	room := h.hub.getOrCreateRoom(tenantID)

	conn := &Connection{
		ws:     ws,
		room:   room,
		send:   make(chan interface{}, 256),
		userID: userID,
	}

	room.addConnection(conn)

	// Broadcast supervisor joined
	room.broadcast <- gin.H{
		"type":    "supervisor_joined",
		"user_id": userID,
	}

	// Handle read and write in goroutines
	go conn.readPump()
	go conn.writePump()
}

// BroadcastCallEvent sends a call event to all supervisors in a tenant
func (h *SupervisorWSHandler) BroadcastCallEvent(tenantID string, event CallEvent) {
	if room, ok := h.hub.rooms[tenantID]; ok {
		room.broadcast <- SupervisorMessage{
			Type:    "call_event",
			Payload: event,
		}
	}
}

// BroadcastSentimentUpdate sends sentiment update to supervisors
func (h *SupervisorWSHandler) BroadcastSentimentUpdate(tenantID string, update SentimentUpdate) {
	if room, ok := h.hub.rooms[tenantID]; ok {
		room.broadcast <- SupervisorMessage{
			Type:    "sentiment_update",
			Payload: update,
		}
	}
}

// Connection methods

func (c *Connection) readPump() {
	defer func() {
		c.room.removeConnection(c)
		c.ws.Close()
	}()

	c.ws.SetReadDeadline(time.Now().Add(60 * time.Second))
	c.ws.SetPongHandler(func(string) error {
		c.ws.SetReadDeadline(time.Now().Add(60 * time.Second))
		return nil
	})

	for {
		var msg SupervisorMessage
		if err := c.ws.ReadJSON(&msg); err != nil {
			if websocket.IsUnexpectedCloseError(err, websocket.CloseGoingAway, websocket.CloseAbnormalClosure) {
				// Log error
			}
			break
		}

		// Handle supervisor commands
		switch msg.Type {
		case "whisper":
			c.room.broadcast <- msg
		case "pause":
			c.room.broadcast <- msg
		case "takeover":
			c.room.broadcast <- msg
		}
	}
}

func (c *Connection) writePump() {
	defer func() {
		c.ws.Close()
	}()

	for msg := range c.send {
		if err := c.ws.WriteJSON(msg); err != nil {
			return
		}
	}
}

// Hub methods

func (h *ConnectionHub) getOrCreateRoom(tenantID string) *Room {
	h.roomsMutex.Lock()
	defer h.roomsMutex.Unlock()

	if room, ok := h.rooms[tenantID]; ok {
		return room
	}

	room := &Room{
		connections: make(map[*Connection]bool),
		broadcast:   make(chan interface{}, 256),
	}

	h.rooms[tenantID] = room

	// Start broadcast listener
	go room.broadcaster()

	return room
}

// Room methods

func (r *Room) addConnection(conn *Connection) {
	r.connMutex.Lock()
	defer r.connMutex.Unlock()
	r.connections[conn] = true
}

func (r *Room) removeConnection(conn *Connection) {
	r.connMutex.Lock()
	defer r.connMutex.Unlock()
	delete(r.connections, conn)
	close(conn.send)
}

func (r *Room) broadcaster() {
	for msg := range r.broadcast {
		r.connMutex.RLock()
		for conn := range r.connections {
			select {
			case conn.send <- msg:
			default:
				// Send queue full, close connection
				go func(c *Connection) {
					r.removeConnection(c)
					c.ws.Close()
				}(conn)
			}
		}
		r.connMutex.RUnlock()
	}
}
