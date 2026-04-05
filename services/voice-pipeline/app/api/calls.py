"""Call handling endpoints — SIP webhook receivers."""

from fastapi import APIRouter

router = APIRouter()


@router.post("/calls/inbound")
async def handle_inbound_call():
    """Webhook receiver for inbound SIP calls."""
    return {"status": "accepted"}


@router.post("/calls/outbound")
async def initiate_outbound_call():
    """Initiate an outbound call."""
    return {"status": "queued"}


@router.post("/calls/{call_sid}/events")
async def handle_call_event(call_sid: str):
    """Handle call state change events."""
    return {"status": "processed"}
