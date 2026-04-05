"""Unified SIP manager — routes to Twilio (US) or Exotel (India) based on tenant config."""

import uuid
from typing import Literal, Optional

import structlog
from prometheus_client import Counter

from app.telephony.twilio_adapter import TwilioAdapter
from app.telephony.exotel_adapter import ExotelAdapter

logger = structlog.get_logger()

# Metrics
calls_routed = Counter(
    "calls_routed_total",
    "Total calls routed",
    ["provider", "direction"],
)
provider_failover = Counter(
    "provider_failover_total",
    "Provider failover attempts",
    ["from_provider", "to_provider"],
)


class SIPManager:
    """Unified SIP manager routing to appropriate provider.

    Routes based on:
    - Tenant compliance_mode (us, india, global)
    - Caller/called phone number geography
    - Provider availability

    Supports:
    - Twilio for US calls
    - Exotel for India calls
    - Failover between providers
    """

    def __init__(
        self,
        twilio_adapter: TwilioAdapter,
        exotel_adapter: ExotelAdapter,
    ):
        """Initialize SIP manager.

        Parameters
        ----------
        twilio_adapter : TwilioAdapter
            Twilio adapter instance
        exotel_adapter : ExotelAdapter
            Exotel adapter instance
        """
        self.twilio = twilio_adapter
        self.exotel = exotel_adapter
        self.concurrent_lines: dict[uuid.UUID, int] = {}  # tenant_id -> count

    async def route_call(
        self,
        tenant_id: uuid.UUID,
        direction: Literal["inbound", "outbound"],
        caller_phone: str,
        called_number: str,
        compliance_mode: str = "global",
    ) -> str:
        """Route call to appropriate provider.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        direction : Literal["inbound", "outbound"]
            Call direction
        caller_phone : str
            Caller phone number
        called_number : str
            Called phone number
        compliance_mode : str
            Compliance mode: us, india, global

        Returns
        -------
        str
            Provider name: twilio or exotel
        """
        provider = self._select_provider(
            caller_phone,
            called_number,
            compliance_mode,
        )

        logger.info(
            "call_routed",
            tenant_id=str(tenant_id),
            direction=direction,
            provider=provider,
            compliance_mode=compliance_mode,
        )

        calls_routed.labels(provider=provider, direction=direction).inc()

        return provider

    async def initiate_outbound_call(
        self,
        tenant_id: uuid.UUID,
        to_number: str,
        from_number: str,
        callback_url: str,
        compliance_mode: str = "global",
    ) -> tuple[str, str]:
        """Initiate outbound call via selected provider.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        to_number : str
            Destination number
        from_number : str
            Caller ID
        callback_url : str
            Status callback URL
        compliance_mode : str
            Compliance mode

        Returns
        -------
        tuple[str, str]
            (provider_name, call_sid)

        Raises
        ------
        ValueError
            If all providers fail
        """
        provider = await self.route_call(
            tenant_id,
            "outbound",
            from_number,
            to_number,
            compliance_mode,
        )

        try:
            if provider == "twilio":
                call_sid = await self.twilio.initiate_outbound_call(
                    to_number,
                    from_number,
                    callback_url,
                )
            else:  # exotel
                call_sid = await self.exotel.initiate_outbound_call(
                    to_number,
                    from_number,
                    callback_url,
                )

            # Track concurrent lines
            current_lines = self.concurrent_lines.get(tenant_id, 0)
            self.concurrent_lines[tenant_id] = current_lines + 1

            logger.info(
                "outbound_call_initiated",
                tenant_id=str(tenant_id),
                provider=provider,
                call_sid=call_sid,
                concurrent_lines=self.concurrent_lines[tenant_id],
            )

            return (provider, call_sid)

        except Exception as e:
            logger.error(
                "primary_provider_failed",
                provider=provider,
                error=str(e),
            )

            # Try failover
            failover_provider = (
                "exotel" if provider == "twilio" else "twilio"
            )

            try:
                if failover_provider == "twilio":
                    call_sid = await self.twilio.initiate_outbound_call(
                        to_number,
                        from_number,
                        callback_url,
                    )
                else:
                    call_sid = await self.exotel.initiate_outbound_call(
                        to_number,
                        from_number,
                        callback_url,
                    )

                provider_failover.labels(
                    from_provider=provider,
                    to_provider=failover_provider,
                ).inc()

                logger.warning(
                    "failover_succeeded",
                    from_provider=provider,
                    to_provider=failover_provider,
                    call_sid=call_sid,
                )

                current_lines = self.concurrent_lines.get(tenant_id, 0)
                self.concurrent_lines[tenant_id] = current_lines + 1

                return (failover_provider, call_sid)

            except Exception as failover_error:
                logger.error(
                    "all_providers_failed",
                    primary=provider,
                    failover=failover_provider,
                    error=str(failover_error),
                )
                raise ValueError(
                    "All SIP providers failed",
                ) from failover_error

    async def end_call(
        self,
        tenant_id: uuid.UUID,
        provider: str,
    ) -> None:
        """Mark call as ended, update line count.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        provider : str
            Provider name
        """
        current_lines = self.concurrent_lines.get(tenant_id, 0)
        if current_lines > 0:
            self.concurrent_lines[tenant_id] = current_lines - 1

        logger.debug(
            "call_ended",
            tenant_id=str(tenant_id),
            provider=provider,
            concurrent_lines=self.concurrent_lines[tenant_id],
        )

    def get_concurrent_lines(self, tenant_id: uuid.UUID) -> int:
        """Get current concurrent line count for tenant.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID

        Returns
        -------
        int
            Number of active calls
        """
        return self.concurrent_lines.get(tenant_id, 0)

    def _select_provider(
        self,
        caller_phone: str,
        called_number: str,
        compliance_mode: str,
    ) -> str:
        """Select provider based on phone numbers and compliance mode.

        Parameters
        ----------
        caller_phone : str
            Caller phone number
        called_number : str
            Called phone number
        compliance_mode : str
            Compliance mode: us, india, global

        Returns
        -------
        str
            Provider: twilio or exotel
        """
        # Determine geography from phone numbers
        caller_country = self._detect_country_code(caller_phone)
        called_country = self._detect_country_code(called_number)

        # Route based on compliance mode
        if compliance_mode == "us":
            return "twilio"
        elif compliance_mode == "india":
            return "exotel"
        else:  # global
            # Route to called number's country provider
            if called_country == "IN":
                return "exotel"
            elif called_country == "US":
                return "twilio"
            else:
                # Default to caller's country
                if caller_country == "IN":
                    return "exotel"
                else:
                    return "twilio"

    @staticmethod
    def _detect_country_code(phone_number: str) -> str:
        """Detect country code from phone number.

        Parameters
        ----------
        phone_number : str
            Phone number (any format)

        Returns
        -------
        str
            Country code: US, IN, etc.
        """
        # Remove non-digits
        digits = "".join(c for c in phone_number if c.isdigit())

        # Check common prefixes
        if digits.startswith("91"):
            return "IN"  # India
        elif digits.startswith("1"):
            return "US"  # US/Canada
        elif digits.startswith("44"):
            return "GB"  # UK
        else:
            # Default to US
            return "US"
