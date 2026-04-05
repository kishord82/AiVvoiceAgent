"""Session management endpoints."""

from fastapi import APIRouter

router = APIRouter()


@router.get("/sessions/active")
async def get_active_sessions():
    """Get all active voice sessions."""
    return {"sessions": []}


@router.get("/sessions/{session_id}")
async def get_session(session_id: str):
    """Get session details with transcript."""
    return {"session": None}


@router.post("/sessions/{session_id}/supervisor/whisper")
async def supervisor_whisper(session_id: str):
    """Send whisper message to AI agent."""
    return {"status": "sent"}


@router.post("/sessions/{session_id}/supervisor/takeover")
async def supervisor_takeover(session_id: str):
    """Supervisor takes over the call."""
    return {"status": "transferred"}


@router.post("/sessions/{session_id}/supervisor/pause")
async def supervisor_pause(session_id: str):
    """Pause AI agent on this call."""
    return {"status": "paused"}
