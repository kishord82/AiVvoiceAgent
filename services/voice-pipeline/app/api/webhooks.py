"""Telephony provider webhooks."""

from fastapi import APIRouter, Request

router = APIRouter()


@router.post("/webhooks/twilio/voice")
async def twilio_voice_webhook(request: Request):
    """Twilio voice webhook — incoming call."""
    return {"status": "ok"}


@router.post("/webhooks/twilio/status")
async def twilio_status_webhook(request: Request):
    """Twilio call status callback."""
    return {"status": "ok"}


@router.post("/webhooks/exotel/voice")
async def exotel_voice_webhook(request: Request):
    """Exotel voice webhook — incoming call (India)."""
    return {"status": "ok"}


@router.post("/webhooks/exotel/status")
async def exotel_status_webhook(request: Request):
    """Exotel call status callback (India)."""
    return {"status": "ok"}
