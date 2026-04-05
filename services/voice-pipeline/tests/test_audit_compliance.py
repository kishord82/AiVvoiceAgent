"""Tests for audit and compliance modules."""

import pytest
import uuid
from unittest.mock import AsyncMock, MagicMock

from app.compliance.audit import AuditLogger
from app.compliance.consent import ConsentManager
from app.compliance.recording import RecordingManager


@pytest.fixture
def mock_db_pool():
    """Provide mock database pool."""
    pool = AsyncMock()
    return pool


@pytest.fixture
def audit_logger(mock_db_pool):
    """Provide audit logger instance."""
    return AuditLogger(mock_db_pool)


@pytest.fixture
def consent_manager(mock_db_pool):
    """Provide consent manager instance."""
    return ConsentManager(mock_db_pool)


@pytest.fixture
def recording_manager(mock_db_pool):
    """Provide recording manager instance."""
    s3_client = AsyncMock()
    return RecordingManager(mock_db_pool, s3_client, "vaya-recordings")


# ===== Audit Logger Tests =====


@pytest.mark.asyncio
async def test_log_event(audit_logger, mock_db_pool):
    """Test audit event logging."""
    tenant_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    # Mock connection and fetchrow
    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.fetchrow.return_value = None
    mock_conn.execute = AsyncMock()

    event_id = await audit_logger.log_event(
        tenant_id=tenant_id,
        actor_id=actor_id,
        actor_type="user",
        action="call_started",
        resource_type="call_session",
        resource_id="sess_123",
        reason="Inbound call",
    )

    assert event_id is not None
    assert isinstance(event_id, uuid.UUID)
    mock_conn.execute.assert_called_once()


@pytest.mark.asyncio
async def test_log_phi_access(audit_logger, mock_db_pool):
    """Test PHI access logging."""
    tenant_id = uuid.uuid4()
    actor_id = uuid.uuid4()

    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.fetchrow.return_value = None
    mock_conn.execute = AsyncMock()

    event_id = await audit_logger.log_phi_access(
        tenant_id=tenant_id,
        actor_id=actor_id,
        actor_type="supervisor",
        action="phi_accessed",
        resource_type="transcript",
        resource_id="call_123",
        reason="Supervisor review",
    )

    assert event_id is not None
    mock_conn.execute.assert_called_once()


@pytest.mark.asyncio
async def test_batch_log(audit_logger, mock_db_pool):
    """Test batch audit logging."""
    tenant_id = uuid.uuid4()

    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.transaction.return_value.__aenter__.return_value = None
    mock_conn.transaction.return_value.__aexit__.return_value = None
    mock_conn.fetchrow.return_value = None
    mock_conn.execute = AsyncMock()

    events = [
        {
            "actor_id": uuid.uuid4(),
            "actor_type": "ai",
            "action": "call_started",
            "resource_type": "call",
            "resource_id": "c1",
        },
        {
            "actor_id": uuid.uuid4(),
            "actor_type": "ai",
            "action": "call_ended",
            "resource_type": "call",
            "resource_id": "c1",
        },
    ]

    event_ids = await audit_logger.batch_log(tenant_id, events)

    assert len(event_ids) == 2


@pytest.mark.asyncio
async def test_verify_chain(audit_logger, mock_db_pool):
    """Test hash chain verification."""
    tenant_id = uuid.uuid4()

    # Mock valid chain
    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn

    mock_conn.fetch.return_value = [
        {
            "id": 1,
            "event_id": uuid.uuid4(),
            "tenant_id": tenant_id,
            "action": "call_started",
            "prev_hash": "0" * 64,
            "current_hash": AuditLogger._compute_hash(
                "0" * 64,
                str(uuid.uuid4()),
                str(tenant_id),
                "call_started",
                "2026-01-01T00:00:00",
            ),
            "created_at": "2026-01-01T00:00:00",
        }
    ]

    result = await audit_logger.verify_chain(tenant_id, 1, 1)

    assert result.is_valid is True
    assert result.verified_count == 1


# ===== Consent Manager Tests =====


@pytest.mark.asyncio
async def test_record_consent(consent_manager, mock_db_pool):
    """Test consent recording."""
    tenant_id = uuid.uuid4()

    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.execute = AsyncMock()

    consent_id = await consent_manager.record_consent(
        tenant_id=tenant_id,
        caller_phone="+919876543210",
        consent_type="recording",
        is_granted=True,
        method="voice",
    )

    assert consent_id is not None
    mock_conn.execute.assert_called_once()


@pytest.mark.asyncio
async def test_check_consent_granted(consent_manager, mock_db_pool):
    """Test checking granted consent."""
    tenant_id = uuid.uuid4()

    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.fetchrow.return_value = {"is_granted": True}

    has_consent = await consent_manager.check_consent(
        tenant_id=tenant_id,
        caller_phone="+919876543210",
        consent_type="recording",
    )

    assert has_consent is True


@pytest.mark.asyncio
async def test_check_consent_denied(consent_manager, mock_db_pool):
    """Test checking denied consent."""
    tenant_id = uuid.uuid4()

    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.fetchrow.return_value = None

    has_consent = await consent_manager.check_consent(
        tenant_id=tenant_id,
        caller_phone="+919876543210",
        consent_type="recording",
    )

    assert has_consent is False


@pytest.mark.asyncio
async def test_revoke_consent(consent_manager, mock_db_pool):
    """Test consent revocation."""
    tenant_id = uuid.uuid4()

    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.execute = AsyncMock(return_value="UPDATE 1")

    revoked = await consent_manager.revoke_consent(
        tenant_id=tenant_id,
        caller_phone="+919876543210",
        consent_type="recording",
    )

    assert revoked is True


@pytest.mark.asyncio
async def test_get_consent_history(consent_manager, mock_db_pool):
    """Test getting consent history."""
    tenant_id = uuid.uuid4()

    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.fetch.return_value = [
        {
            "id": uuid.uuid4(),
            "consent_type": "recording",
            "is_granted": True,
            "granted_at": "2026-01-01T00:00:00",
            "consent_method": "voice",
            "created_at": "2026-01-01T00:00:00",
        }
    ]

    history = await consent_manager.get_consent_history(
        tenant_id=tenant_id,
        caller_phone="+919876543210",
    )

    assert len(history) == 1
    assert history[0]["consent_type"] == "recording"


@pytest.mark.asyncio
async def test_get_caller_consent_status(consent_manager, mock_db_pool):
    """Test getting all consent statuses for caller."""
    tenant_id = uuid.uuid4()

    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.fetch.return_value = [
        {"consent_type": "recording", "is_granted": True},
        {"consent_type": "data_processing", "is_granted": False},
    ]

    status = await consent_manager.get_caller_consent_status(
        tenant_id=tenant_id,
        caller_phone="+919876543210",
    )

    assert status["recording"] is True
    assert status["data_processing"] is False


# ===== Recording Manager Tests =====


@pytest.mark.asyncio
async def test_start_recording(recording_manager):
    """Test recording start."""
    session_id = uuid.uuid4()
    tenant_id = uuid.uuid4()

    recording_id = await recording_manager.start_recording(
        session_id=session_id,
        tenant_id=tenant_id,
    )

    assert recording_id is not None
    assert recording_id in recording_manager.active_recordings


@pytest.mark.asyncio
async def test_add_audio_frame(recording_manager):
    """Test adding audio frame to recording."""
    session_id = uuid.uuid4()
    tenant_id = uuid.uuid4()

    recording_id = await recording_manager.start_recording(
        session_id=session_id,
        tenant_id=tenant_id,
    )

    audio_frame = b"fake_audio_data"
    await recording_manager.add_audio_frame(recording_id, "caller", audio_frame)

    assert (
        len(
            recording_manager.active_recordings[recording_id]["channels"][
                "caller"
            ]
        )
        > 0
    )


@pytest.mark.asyncio
async def test_stop_recording(recording_manager, mock_db_pool):
    """Test recording stop and upload."""
    session_id = uuid.uuid4()
    tenant_id = uuid.uuid4()

    recording_id = await recording_manager.start_recording(
        session_id=session_id,
        tenant_id=tenant_id,
    )

    # Add some audio
    await recording_manager.add_audio_frame(recording_id, "caller", b"audio1")
    await recording_manager.add_audio_frame(recording_id, "agent", b"audio2")

    # Mock database connection
    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.execute = AsyncMock()

    metadata = await recording_manager.stop_recording(recording_id)

    assert metadata.recording_id is not None
    assert metadata.session_id == session_id
    assert metadata.tenant_id == tenant_id


@pytest.mark.asyncio
async def test_delete_recording(recording_manager, mock_db_pool):
    """Test recording deletion."""
    recording_id = uuid.uuid4()

    mock_conn = AsyncMock()
    mock_db_pool.acquire.return_value.__aenter__.return_value = mock_conn
    mock_conn.fetchrow.return_value = {
        "storage_path": "s3://bucket/recording.wav"
    }
    mock_conn.execute = AsyncMock()

    deleted = await recording_manager.delete_recording(
        recording_id,
        reason="user_requested",
    )

    assert deleted is True


@pytest.mark.asyncio
async def test_invalid_consent_type(consent_manager):
    """Test that invalid consent type raises error."""
    tenant_id = uuid.uuid4()

    with pytest.raises(ValueError):
        await consent_manager.record_consent(
            tenant_id=tenant_id,
            caller_phone="+919876543210",
            consent_type="invalid_type",
            is_granted=True,
            method="voice",
        )


@pytest.mark.asyncio
async def test_invalid_consent_method(consent_manager):
    """Test that invalid consent method raises error."""
    tenant_id = uuid.uuid4()

    with pytest.raises(ValueError):
        await consent_manager.record_consent(
            tenant_id=tenant_id,
            caller_phone="+919876543210",
            consent_type="recording",
            is_granted=True,
            method="invalid_method",
        )
