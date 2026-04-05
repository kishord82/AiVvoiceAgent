"""Exotel SIP trunk adapter for India calls.

Handles India-specific requirements:
- DND/NCPR compliance
- Indian number formatting (+91)
- ExoPhone number management
"""

import re
from typing import Optional

import httpx
import structlog
from prometheus_client import Counter, Histogram

logger = structlog.get_logger()

# Metrics
exotel_calls_initiated = Counter(
    "exotel_calls_initiated_total",
    "Total Exotel calls initiated",
    ["direction"],
)
exotel_api_latency_ms = Histogram(
    "exotel_api_latency_ms",
    "Exotel API latency",
)


class ExotelAdapter:
    """Exotel SIP trunk adapter for India calls.

    Handles:
    - Outbound call initiation via HTTP API
    - Inbound webhook handling
    - India-specific DND/NCPR compliance
    - ExoPhone number management
    - Status callbacks
    """

    # Exotel SID (account ID)
    # API endpoint
    EXOTEL_API_BASE = "https://api.exotel.in/v1"

    def __init__(
        self,
        api_key: str,
        api_token: str,
        sid: str,
    ):
        """Initialize Exotel adapter.

        Parameters
        ----------
        api_key : str
            Exotel API Key
        api_token : str
            Exotel API Token
        sid : str
            Exotel SID (account ID)
        """
        self.api_key = api_key
        self.api_token = api_token
        self.sid = sid
        self.client = httpx.AsyncClient(
            auth=(api_key, api_token),
            timeout=10.0,
        )

    async def handle_incoming_call(
        self,
        request_data: dict,
    ) -> dict:
        """Handle incoming call webhook from Exotel.

        Parameters
        ----------
        request_data : dict
            Exotel webhook payload with keys:
            - CallSid: Unique call ID
            - From: Caller phone number
            - To: Called number

        Returns
        -------
        dict
            Response with action (e.g., forward, hangup)
        """
        call_sid = request_data.get("CallSid")
        from_number = request_data.get("From")
        to_number = request_data.get("To")

        # Validate DND/NCPR compliance
        is_dnd_number = await self._check_dnd_compliance(from_number)
        if is_dnd_number:
            logger.warning(
                "dnd_number_called",
                from_number=from_number,
                call_sid=call_sid,
            )
            return {
                "action": "hangup",
                "reason": "DND_COMPLIANCE",
            }

        logger.info(
            "exotel_inbound_call",
            call_sid=call_sid,
            from_number=from_number,
            to_number=to_number,
        )

        # Return action to forward to media stream
        return {
            "action": "forward",
            "forward_url": f"https://api.vaya.local/calls/exotel-stream",
        }

    async def initiate_outbound_call(
        self,
        to_number: str,
        from_number: str,
        callback_url: Optional[str] = None,
        custom_data: Optional[dict] = None,
    ) -> str:
        """Initiate outbound call via Exotel.

        Parameters
        ----------
        to_number : str
            Destination (Indian) phone number
        from_number : str
            Caller ID (ExoPhone number)
        callback_url : Optional[str]
            Status callback URL
        custom_data : Optional[dict]
            Custom data to pass through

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

        # Normalize phone numbers
        to_number = self._normalize_phone_number(to_number)
        from_number = self._normalize_phone_number(from_number)

        # Check DND compliance on destination
        is_dnd = await self._check_dnd_compliance(to_number)
        if is_dnd:
            logger.warning(
                "outbound_call_dnd_blocked",
                to_number=to_number,
            )
            raise ValueError(
                f"Number {to_number} is on DND list. Call blocked.",
            )

        url = f"{self.EXOTEL_API_BASE}/accounts/{self.sid}/calls/connect.json"

        data = {
            "from": from_number,
            "to": to_number,
            "caller_id": from_number,
            "callback_url": callback_url,
            "custom_data": custom_data or {},
        }

        try:
            response = await self.client.post(url, json=data)
            response.raise_for_status()

            result = response.json()
            call_sid = result.get("Call", {}).get("Sid")

            latency_ms = (time.time() - start_time) * 1000
            exotel_api_latency_ms.observe(latency_ms)
            exotel_calls_initiated.labels(direction="outbound").inc()

            logger.info(
                "exotel_outbound_initiated",
                call_sid=call_sid,
                to_number=to_number,
                latency_ms=latency_ms,
            )

            return call_sid

        except httpx.HTTPError as e:
            logger.error(
                "exotel_call_failed",
                error=str(e),
                to_number=to_number,
            )
            raise ValueError(f"Exotel call failed: {e}") from e

    async def handle_status_callback(
        self,
        request_data: dict,
    ) -> None:
        """Handle call status callback from Exotel.

        Parameters
        ----------
        request_data : dict
            Exotel status callback payload
        """
        call_sid = request_data.get("CallSid")
        call_status = request_data.get("CallStatus")
        call_duration = request_data.get("CallDuration", 0)

        logger.debug(
            "exotel_status_update",
            call_sid=call_sid,
            call_status=call_status,
            duration=call_duration,
        )

    async def get_exophone_numbers(self) -> list[str]:
        """Get list of ExoPhone numbers for this account.

        Returns
        -------
        list[str]
            List of ExoPhone numbers
        """
        url = f"{self.EXOTEL_API_BASE}/accounts/{self.sid}/exophones.json"

        try:
            response = await self.client.get(url)
            response.raise_for_status()

            result = response.json()
            exophones = result.get("Exophones", [])
            return [ep.get("PhoneNumber") for ep in exophones]

        except httpx.HTTPError as e:
            logger.error("exophone_fetch_failed", error=str(e))
            return []

    @staticmethod
    def _normalize_phone_number(phone: str) -> str:
        """Normalize Indian phone number to standard format.

        Supports formats:
        - +919123456789
        - 00919123456789
        - 919123456789
        - 09123456789

        Returns
        -------
        str
            Normalized number with +91 prefix

        Raises
        ------
        ValueError
            If number is invalid
        """
        # Remove all non-digits
        digits = re.sub(r"\D", "", phone)

        # Handle different formats
        if len(digits) == 10:
            # 9123456789 format
            if digits[0] != "9":
                raise ValueError(f"Invalid Indian number: {phone}")
            return f"+91{digits}"

        elif len(digits) == 12:
            # 919123456789 format
            if not digits.startswith("91"):
                raise ValueError(f"Invalid Indian number: {phone}")
            return f"+{digits}"

        elif len(digits) == 13:
            # 00919123456789 format
            if not digits.startswith("0091"):
                raise ValueError(f"Invalid Indian number: {phone}")
            return f"+{digits[2:]}"

        else:
            raise ValueError(f"Invalid Indian number format: {phone}")

    @staticmethod
    async def _check_dnd_compliance(phone_number: str) -> bool:
        """Check if number is on DND (Do Not Call) list.

        In production, this would check against TRAI DND registry.

        Parameters
        ----------
        phone_number : str
            Phone number to check

        Returns
        -------
        bool
            True if number is on DND list
        """
        # Placeholder implementation
        # In production, integrate with TRAI's DND API or local cache
        dnd_list = set()  # Load from database or cache

        # Normalize for comparison
        normalized = ExotelAdapter._normalize_phone_number(phone_number)
        return normalized in dnd_list

    async def close(self) -> None:
        """Close HTTP client."""
        await self.client.aclose()
