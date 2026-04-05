"""Tests for telephony adapters and SIP manager."""

import pytest
import uuid
from unittest.mock import AsyncMock, patch

from app.telephony.twilio_adapter import TwilioAdapter
from app.telephony.exotel_adapter import ExotelAdapter
from app.telephony.sip_manager import SIPManager


@pytest.fixture
def twilio_adapter():
    """Provide Twilio adapter."""
    return TwilioAdapter(
        account_sid="test_sid",
        auth_token="test_token",
    )


@pytest.fixture
def exotel_adapter():
    """Provide Exotel adapter."""
    return ExotelAdapter(
        api_key="test_key",
        api_token="test_token",
        sid="test_sid",
    )


@pytest.fixture
def sip_manager(twilio_adapter, exotel_adapter):
    """Provide SIP manager."""
    return SIPManager(twilio_adapter, exotel_adapter)


# ===== Twilio Tests =====


@pytest.mark.asyncio
async def test_twilio_handle_incoming_call(twilio_adapter):
    """Test Twilio incoming call handling."""
    request_data = {
        "CallSid": "CA1234567890",
        "From": "+1234567890",
        "To": "+0987654321",
        "CallStatus": "ringing",
    }

    twiml = await twilio_adapter.handle_incoming_call(request_data)

    assert "<?xml" in twiml
    assert "Connect" in twiml
    assert "Stream" in twiml


@pytest.mark.asyncio
async def test_twilio_initiate_outbound_call(twilio_adapter):
    """Test Twilio outbound call initiation."""
    with patch.object(
        twilio_adapter.client,
        "post",
        new_callable=AsyncMock,
    ) as mock_post:
        mock_post.return_value.json.return_value = {"sid": "CA1234567890"}

        call_sid = await twilio_adapter.initiate_outbound_call(
            to_number="+1234567890",
            from_number="+0987654321",
            callback_url="https://api.vaya.local/callback",
        )

        assert call_sid == "CA1234567890"
        mock_post.assert_called_once()


@pytest.mark.asyncio
async def test_twilio_handle_status_callback(twilio_adapter):
    """Test Twilio status callback handling."""
    request_data = {
        "CallSid": "CA1234567890",
        "CallStatus": "completed",
        "CallDuration": "120",
    }

    # Should not raise
    await twilio_adapter.handle_status_callback(request_data)


@pytest.mark.asyncio
async def test_twilio_close(twilio_adapter):
    """Test closing Twilio adapter."""
    with patch.object(twilio_adapter.client, "aclose", new_callable=AsyncMock):
        await twilio_adapter.close()


# ===== Exotel Tests =====


@pytest.mark.asyncio
async def test_exotel_normalize_phone_10_digit(exotel_adapter):
    """Test phone normalization for 10-digit format."""
    normalized = ExotelAdapter._normalize_phone_number("9876543210")
    assert normalized == "+919876543210"


@pytest.mark.asyncio
async def test_exotel_normalize_phone_12_digit(exotel_adapter):
    """Test phone normalization for 12-digit format."""
    normalized = ExotelAdapter._normalize_phone_number("919876543210")
    assert normalized == "+919876543210"


@pytest.mark.asyncio
async def test_exotel_normalize_phone_13_digit(exotel_adapter):
    """Test phone normalization for 13-digit format."""
    normalized = ExotelAdapter._normalize_phone_number("00919876543210")
    assert normalized == "+919876543210"


@pytest.mark.asyncio
async def test_exotel_normalize_phone_with_plus(exotel_adapter):
    """Test phone normalization for +91 format."""
    normalized = ExotelAdapter._normalize_phone_number("+919876543210")
    assert normalized == "+919876543210"


def test_exotel_normalize_phone_invalid():
    """Test phone normalization rejects invalid format."""
    with pytest.raises(ValueError):
        ExotelAdapter._normalize_phone_number("12345")


@pytest.mark.asyncio
async def test_exotel_normalize_invalid_prefix():
    """Test phone normalization rejects invalid prefix."""
    with pytest.raises(ValueError):
        ExotelAdapter._normalize_phone_number("8123456789")  # Starts with 8


@pytest.mark.asyncio
async def test_exotel_handle_incoming_call(exotel_adapter):
    """Test Exotel incoming call handling."""
    request_data = {
        "CallSid": "xyz123",
        "From": "+919876543210",
        "To": "+911234567890",
    }

    with patch.object(
        ExotelAdapter,
        "_check_dnd_compliance",
        return_value=False,
    ):
        response = await exotel_adapter.handle_incoming_call(request_data)

        assert response["action"] == "forward"


@pytest.mark.asyncio
async def test_exotel_handle_dnd_call_blocked(exotel_adapter):
    """Test that DND calls are blocked."""
    request_data = {
        "CallSid": "xyz123",
        "From": "+919876543210",
        "To": "+911234567890",
    }

    with patch.object(
        ExotelAdapter,
        "_check_dnd_compliance",
        return_value=True,
    ):
        response = await exotel_adapter.handle_incoming_call(request_data)

        assert response["action"] == "hangup"
        assert response["reason"] == "DND_COMPLIANCE"


@pytest.mark.asyncio
async def test_exotel_initiate_outbound_call(exotel_adapter):
    """Test Exotel outbound call initiation."""
    with patch.object(
        ExotelAdapter,
        "_check_dnd_compliance",
        return_value=False,
    ):
        with patch.object(
            exotel_adapter.client,
            "post",
            new_callable=AsyncMock,
        ) as mock_post:
            mock_post.return_value.json.return_value = {
                "Call": {"Sid": "xyz123"}
            }

            call_sid = await exotel_adapter.initiate_outbound_call(
                to_number="+919876543210",
                from_number="+911234567890",
            )

            assert call_sid == "xyz123"


@pytest.mark.asyncio
async def test_exotel_outbound_call_blocked_dnd(exotel_adapter):
    """Test that DND blocks outbound calls."""
    with patch.object(
        ExotelAdapter,
        "_check_dnd_compliance",
        return_value=True,
    ):
        with pytest.raises(ValueError):
            await exotel_adapter.initiate_outbound_call(
                to_number="+919876543210",
                from_number="+911234567890",
            )


@pytest.mark.asyncio
async def test_exotel_handle_status_callback(exotel_adapter):
    """Test Exotel status callback."""
    request_data = {
        "CallSid": "xyz123",
        "CallStatus": "completed",
        "CallDuration": "60",
    }

    await exotel_adapter.handle_status_callback(request_data)


@pytest.mark.asyncio
async def test_exotel_get_exophone_numbers(exotel_adapter):
    """Test retrieving ExoPhone numbers."""
    with patch.object(
        exotel_adapter.client,
        "get",
        new_callable=AsyncMock,
    ) as mock_get:
        mock_get.return_value.json.return_value = {
            "Exophones": [
                {"PhoneNumber": "+911234567890"},
                {"PhoneNumber": "+919876543210"},
            ]
        }

        numbers = await exotel_adapter.get_exophone_numbers()

        assert len(numbers) == 2
        assert "+911234567890" in numbers


# ===== SIP Manager Tests =====


@pytest.mark.asyncio
async def test_sip_manager_route_call_us(sip_manager):
    """Test routing US calls to Twilio."""
    tenant_id = uuid.uuid4()

    provider = await sip_manager.route_call(
        tenant_id=tenant_id,
        direction="outbound",
        caller_phone="+11234567890",
        called_number="+19876543210",
        compliance_mode="us",
    )

    assert provider == "twilio"


@pytest.mark.asyncio
async def test_sip_manager_route_call_india(sip_manager):
    """Test routing India calls to Exotel."""
    tenant_id = uuid.uuid4()

    provider = await sip_manager.route_call(
        tenant_id=tenant_id,
        direction="outbound",
        caller_phone="+919876543210",
        called_number="+911234567890",
        compliance_mode="india",
    )

    assert provider == "exotel"


@pytest.mark.asyncio
async def test_sip_manager_route_call_global_to_india(sip_manager):
    """Test global routing to India numbers."""
    tenant_id = uuid.uuid4()

    provider = await sip_manager.route_call(
        tenant_id=tenant_id,
        direction="outbound",
        caller_phone="+11234567890",
        called_number="+911234567890",
        compliance_mode="global",
    )

    assert provider == "exotel"


@pytest.mark.asyncio
async def test_sip_manager_route_call_global_to_us(sip_manager):
    """Test global routing to US numbers."""
    tenant_id = uuid.uuid4()

    provider = await sip_manager.route_call(
        tenant_id=tenant_id,
        direction="outbound",
        caller_phone="+919876543210",
        called_number="+11234567890",
        compliance_mode="global",
    )

    assert provider == "twilio"


@pytest.mark.asyncio
async def test_sip_manager_initiate_call_success(sip_manager):
    """Test successful outbound call initiation."""
    tenant_id = uuid.uuid4()

    with patch.object(
        sip_manager.twilio,
        "initiate_outbound_call",
        new_callable=AsyncMock,
        return_value="CA1234567890",
    ):
        provider, call_sid = await sip_manager.initiate_outbound_call(
            tenant_id=tenant_id,
            to_number="+11234567890",
            from_number="+19876543210",
            callback_url="https://api.vaya.local/callback",
            compliance_mode="us",
        )

        assert provider == "twilio"
        assert call_sid == "CA1234567890"
        assert sip_manager.get_concurrent_lines(tenant_id) == 1


@pytest.mark.asyncio
async def test_sip_manager_initiate_call_failover(sip_manager):
    """Test failover when primary provider fails."""
    tenant_id = uuid.uuid4()

    with patch.object(
        sip_manager.twilio,
        "initiate_outbound_call",
        new_callable=AsyncMock,
        side_effect=Exception("Twilio failed"),
    ):
        with patch.object(
            sip_manager.exotel,
            "initiate_outbound_call",
            new_callable=AsyncMock,
            return_value="xyz123",
        ):
            provider, call_sid = await sip_manager.initiate_outbound_call(
                tenant_id=tenant_id,
                to_number="+11234567890",
                from_number="+19876543210",
                callback_url="https://api.vaya.local/callback",
                compliance_mode="us",
            )

            assert provider == "exotel"
            assert call_sid == "xyz123"


@pytest.mark.asyncio
async def test_sip_manager_end_call(sip_manager):
    """Test ending a call decrements line count."""
    tenant_id = uuid.uuid4()

    # Simulate started call
    sip_manager.concurrent_lines[tenant_id] = 1

    await sip_manager.end_call(tenant_id, "twilio")

    assert sip_manager.get_concurrent_lines(tenant_id) == 0
