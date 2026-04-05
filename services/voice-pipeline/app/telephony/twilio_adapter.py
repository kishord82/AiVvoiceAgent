"""Twilio SIP trunk adapter for US calls."""

import uuid
from typing import Optional

import httpx
import structlog
from prometheus_client import Counter, Histogram

logger = structlog.get_logger()

# Metrics
twilio_calls_initiated = Counter(
    "twilio_calls_initiated_total",
    "Total Twilio calls initiated",
    ["direction"],
)
twilio_api_latency_ms = Histogram(
    "twilio_api_latency_ms",
    "Twilio API latency",
)


class TwilioAdapter:
    """Twilio SIP trunk adapter for US calls.

    Handles:
    - Incoming call webhooks
    - Outbound call initiation
    - AMD (Answering Machine Detection)
    - Status callbacks
    - Media stream handling (WebSocket)
    """

    def __init__(
        self,
        account_sid: str,
        auth_token: str,
        base_url: str = "https://api.twilio.com",
    ):
        """Initialize Twilio adapter.

        Parameters
        ----------
        account_sid : str
            Twilio Account SID
        auth_token : str
            Twilio Auth Token
        base_url : str
            Twilio API base URL
        """
        self.account_sid = account_sid
        self.auth_token = auth_token
        self.base_url = base_url
        self.client = httpx.AsyncClient(
            auth=(account_sid, auth_token),
            timeout=10.0,
        )

    async def handle_incoming_call(
        self,
        request_data: dict,
    ) -> str:
        """Handle incoming call webhook from Twilio.

        Parameters
        ----------
        request_data : dict
            Twilio webhook payload with keys:
            - CallSid: Unique call ID
            - From: Caller phone number
            - To: Called number
            - CallStatus: in-progress, ringing, etc

        Returns
        -------
        str
            TwiML response (should be returned as HTTP response)
        """
        call_sid = request_data.get("CallSid")
        from_number = request_data.get("From")
        to_number = request_data.get("To")
        call_status = request_data.get("CallStatus")

        logger.info(
            "twilio_inbound_call",
            call_sid=call_sid,
            from_number=from_number,
            to_number=to_number,
            call_status=call_status,
        )

        # Build TwiML response
        # In production, this would connect to WebSocket for streaming audio
        twiml = f"""<?xml version="1.0" encoding="UTF-8"?>
<Response>
    <Connect>
        <Stream url="wss://{self._get_stream_host()}/stream" />
    </Connect>
</Response>"""

        return twiml

    async def initiate_outbound_call(
        self,
        to_number: str,
        from_number: str,
        callback_url: str,
        amd_enabled: bool = True,
        machine_detection: str = "DetectMessageEnd",
    ) -> str:
        """Initiate outbound call.

        Parameters
        ----------
        to_number : str
            Destination phone number
        from_number : str
            Caller ID (must be Twilio number)
        callback_url : str
            Status callback webhook URL
        amd_enabled : bool
            Enable Answering Machine Detection
        machine_detection : str
            AMD mode: Enable, DetectMessageEnd, DetectSpeech

        Returns
        -------
        str
            Call SID

        Raises
        ------
        ValueError
            If call initiation fails
        """
        import time

        start_time = time.time()

        url = f"{self.base_url}/2010-04-01/Accounts/{self.account_sid}/Calls.json"

        data = {
            "To": to_number,
            "From": from_number,
            "Url": callback_url,
            "StatusCallback": callback_url,
            "StatusCallbackEvent": "initiated ringing answered completed",
        }

        if amd_enabled:
            data["MachineDetection"] = machine_detection

        try:
            response = await self.client.post(url, data=data)
            response.raise_for_status()

            result = response.json()
            call_sid = result.get("sid")

            latency_ms = (time.time() - start_time) * 1000
            twilio_api_latency_ms.observe(latency_ms)
            twilio_calls_initiated.labels(direction="outbound").inc()

            logger.info(
                "twilio_outbound_initiated",
                call_sid=call_sid,
                to_number=to_number,
                latency_ms=latency_ms,
            )

            return call_sid

        except httpx.HTTPError as e:
            logger.error(
                "twilio_call_failed",
                error=str(e),
                to_number=to_number,
            )
            raise ValueError(f"Twilio call failed: {e}") from e

    async def handle_status_callback(
        self,
        request_data: dict,
    ) -> None:
        """Handle call status callback from Twilio.

        Parameters
        ----------
        request_data : dict
            Twilio status callback payload
        """
        call_sid = request_data.get("CallSid")
        call_status = request_data.get("CallStatus")
        call_duration = request_data.get("CallDuration", 0)

        logger.debug(
            "twilio_status_update",
            call_sid=call_sid,
            call_status=call_status,
            duration=call_duration,
        )

    async def handle_media_stream(
        self,
        message_data: dict,
    ) -> None:
        """Handle incoming media stream from WebSocket.

        Parameters
        ----------
        message_data : dict
            Media stream payload from Twilio WebSocket
        """
        event_type = message_data.get("event")

        if event_type == "connected":
            logger.info("media_stream_connected")

        elif event_type == "start":
            # Stream has started
            stream_id = message_data.get("streamSid")
            logger.info("media_stream_started", stream_id=stream_id)

        elif event_type == "media":
            # Audio chunk received
            payload = message_data.get("media", {})
            audio_data = payload.get("payload")  # Base64 encoded
            # Process audio_data

        elif event_type == "stop":
            # Stream ended
            logger.info("media_stream_stopped")

    def _get_stream_host(self) -> str:
        """Get WebSocket stream host for media.

        Returns
        -------
        str
            Hostname for stream endpoint
        """
        # In production, return actual hostname where WebSocket server runs
        return "api.vaya.local"

    async def close(self) -> None:
        """Close HTTP client."""
        await self.client.aclose()
