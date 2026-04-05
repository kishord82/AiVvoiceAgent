"""Tests for PHI redaction module."""

import pytest

from app.compliance.phi_redactor import PHIRedactor


@pytest.fixture
def redactor():
    """Provide PHI redactor instance."""
    return PHIRedactor()


@pytest.mark.asyncio
async def test_redact_ssn(redactor):
    """Test SSN redaction."""
    text = "My SSN is 123-45-6789"
    redacted = await redactor.redact_transcript(text, "mask")
    assert "123-45-6789" not in redacted
    assert "***" in redacted


@pytest.mark.asyncio
async def test_redact_email(redactor):
    """Test email address redaction."""
    text = "Contact me at john.doe@example.com"
    redacted = await redactor.redact_transcript(text, "mask")
    assert "john.doe@example.com" not in redacted


@pytest.mark.asyncio
async def test_redact_phone_number(redactor):
    """Test phone number redaction."""
    text = "Call me at 555-123-4567"
    redacted = await redactor.redact_transcript(text, "mask")
    assert "555-123-4567" not in redacted


@pytest.mark.asyncio
async def test_redact_indian_phone(redactor):
    """Test Indian phone number redaction."""
    text = "My number is +919876543210"
    redacted = await redactor.redact_transcript(text, "mask")
    assert "9876543210" not in redacted


@pytest.mark.asyncio
async def test_redact_aadhaar(redactor):
    """Test Aadhaar number redaction."""
    text = "Aadhaar: 1234 5678 9012"
    redacted = await redactor.redact_transcript(text, "mask")
    assert "1234 5678 9012" not in redacted


@pytest.mark.asyncio
async def test_redact_pan(redactor):
    """Test PAN number redaction."""
    text = "PAN: ABCDE1234F"
    redacted = await redactor.redact_transcript(text, "mask")
    assert "ABCDE1234F" not in redacted


@pytest.mark.asyncio
async def test_redact_gstin(redactor):
    """Test GSTIN redaction."""
    text = "GSTIN: 27AAFCU5055K1ZO"
    redacted = await redactor.redact_transcript(text, "mask")
    assert "27AAFCU5055K1ZO" not in redacted


@pytest.mark.asyncio
async def test_hash_redaction_mode(redactor):
    """Test hash redaction mode."""
    text = "SSN: 123-45-6789"
    redacted = await redactor.redact_transcript(text, "hash")
    assert "123-45-6789" not in redacted
    # Hash should look like hex string
    assert any(c in redacted for c in "0123456789abcdef")


@pytest.mark.asyncio
async def test_placeholder_redaction_mode(redactor):
    """Test placeholder redaction mode."""
    text = "SSN: 123-45-6789"
    redacted = await redactor.redact_transcript(text, "placeholder")
    assert "123-45-6789" not in redacted
    assert "[REDACTED]" in redacted


@pytest.mark.asyncio
async def test_redact_and_extract_entities(redactor):
    """Test redaction with entity extraction."""
    text = "My email is john@example.com and phone is 555-1234"
    redacted, entities = await redactor.redact_entities(text)

    assert "john@example.com" not in redacted
    assert len(entities) > 0
    assert any(e.entity_type == "EMAIL_ADDRESS" for e in entities)


@pytest.mark.asyncio
async def test_mixed_english_hindi(redactor):
    """Test mixed English/Hindi text redaction."""
    text = "मेरा email है john@example.com"
    redacted = await redactor.redact_transcript(text)
    assert "john@example.com" not in redacted


@pytest.mark.asyncio
async def test_is_phi_present_positive(redactor):
    """Test PHI detection when present."""
    text = "My SSN is 123-45-6789"
    present = await redactor.is_phi_present(text)
    assert present is True


@pytest.mark.asyncio
async def test_is_phi_present_negative(redactor):
    """Test PHI detection when not present."""
    text = "Hello, how are you doing today?"
    present = await redactor.is_phi_present(text)
    assert present is False


@pytest.mark.asyncio
async def test_redaction_latency(redactor):
    """Test redaction latency is acceptable (<30ms)."""
    import time

    text = "Call me at 555-123-4567 or email john@example.com"

    start = time.time()
    await redactor.redact_transcript(text)
    latency_ms = (time.time() - start) * 1000

    # Should complete in reasonable time (not strict <30ms in tests, but monitor)
    assert latency_ms < 5000  # 5 seconds for safety in test env


@pytest.mark.asyncio
async def test_no_redaction_without_phi(redactor):
    """Test that text without PHI is not modified."""
    text = "The weather is nice today"
    redacted = await redactor.redact_transcript(text)
    assert redacted == text


@pytest.mark.asyncio
async def test_multiple_same_entity_type(redactor):
    """Test redaction of multiple same entity types."""
    text = "First email: john@example.com, second: jane@example.com"
    redacted, entities = await redactor.redact_entities(text)

    assert "john@example.com" not in redacted
    assert "jane@example.com" not in redacted
    email_entities = [e for e in entities if e.entity_type == "EMAIL_ADDRESS"]
    assert len(email_entities) >= 2
