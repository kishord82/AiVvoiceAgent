"""Telephony Integration — SIP trunks for Twilio (US) and Exotel (India)."""

from app.telephony.twilio_adapter import TwilioAdapter
from app.telephony.exotel_adapter import ExotelAdapter
from app.telephony.sip_manager import SIPManager

__all__ = [
    "TwilioAdapter",
    "ExotelAdapter",
    "SIPManager",
]
