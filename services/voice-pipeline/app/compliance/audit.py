"""Immutable hash-chain audit logger — tamper-evident, 6-year retention for PHI events."""

import hashlib
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

import asyncpg
import structlog
from prometheus_client import Counter, Histogram

logger = structlog.get_logger()

# Metrics
audit_events_logged = Counter(
    "audit_events_logged_total",
    "Total audit events logged",
    ["action"],
)
audit_batch_latency_ms = Histogram(
    "audit_batch_latency_ms",
    "Audit batch insert latency",
)


@dataclass
class ChainVerification:
    """Result of hash chain verification."""

    is_valid: bool
    verified_count: int
    first_tampered_id: Optional[int] = None
    error_message: Optional[str] = None


class AuditLogger:
    """Async hash-chain audit logger with 6-year retention.

    Actions tracked:
    - call_started, call_ended
    - phi_accessed, phi_redacted
    - recording_created, recording_accessed
    - supervisor_listened, supervisor_takeover
    - config_changed, consent_recorded
    """

    ALLOWED_ACTIONS = {
        "call_started",
        "call_ended",
        "phi_accessed",
        "phi_redacted",
        "recording_created",
        "recording_accessed",
        "supervisor_listened",
        "supervisor_takeover",
        "config_changed",
        "consent_recorded",
        "consent_revoked",
    }

    def __init__(self, db_pool: asyncpg.Pool):
        """Initialize audit logger with database pool.

        Parameters
        ----------
        db_pool : asyncpg.Pool
            Async PostgreSQL connection pool
        """
        self.db_pool = db_pool

    async def log_event(
        self,
        tenant_id: uuid.UUID,
        actor_id: Optional[uuid.UUID],
        actor_type: str,
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        reason: Optional[str] = None,
        details: Optional[dict[str, Any]] = None,
        session_id: Optional[uuid.UUID] = None,
        correlation_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
    ) -> uuid.UUID:
        """Log an audit event with hash-chain.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        actor_id : Optional[uuid.UUID]
            Actor user/system ID
        actor_type : str
            Actor type: user, system, ai, supervisor, admin
        action : str
            Action performed
        resource_type : str
            Type of resource acted upon
        resource_id : Optional[str]
            ID of resource
        reason : Optional[str]
            Reason for action (especially for PHI access)
        details : Optional[dict]
            Additional context
        session_id : Optional[uuid.UUID]
            Call session ID
        correlation_id : Optional[uuid.UUID]
            Correlation ID for request tracing
        ip_address : Optional[str]
            IP address of actor

        Returns
        -------
        uuid.UUID
            Event ID
        """
        if action not in self.ALLOWED_ACTIONS:
            raise ValueError(f"Invalid action: {action}")

        event_id = uuid.uuid4()

        async with self.db_pool.acquire() as conn:
            # Get previous hash
            prev_hash_row = await conn.fetchrow(
                """
                SELECT current_hash FROM audit.audit_log
                ORDER BY id DESC LIMIT 1
                """,
            )
            prev_hash = (
                prev_hash_row["current_hash"]
                if prev_hash_row
                else "0" * 64
            )

            # Compute current hash
            current_hash = self._compute_hash(
                prev_hash=prev_hash,
                event_id=str(event_id),
                tenant_id=str(tenant_id),
                action=action,
                timestamp=datetime.now(timezone.utc).isoformat(),
            )

            # Insert event
            await conn.execute(
                """
                INSERT INTO audit.audit_log (
                    event_id, tenant_id, actor_id, actor_type, action,
                    resource_type, resource_id, reason, details,
                    session_id, correlation_id, ip_address,
                    prev_hash, current_hash
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)
                """,
                event_id,
                tenant_id,
                actor_id,
                actor_type,
                action,
                resource_type,
                resource_id,
                reason,
                details or {},
                session_id,
                correlation_id,
                ip_address,
                prev_hash,
                current_hash,
            )

        audit_events_logged.labels(action=action).inc()

        logger.info(
            "audit_event_logged",
            event_id=str(event_id),
            action=action,
            tenant_id=str(tenant_id),
            actor_type=actor_type,
            resource_type=resource_type,
        )

        return event_id

    async def log_phi_access(
        self,
        tenant_id: uuid.UUID,
        actor_id: uuid.UUID,
        actor_type: str,
        action: str,
        resource_type: str,
        resource_id: str,
        reason: str,
        session_id: Optional[uuid.UUID] = None,
        ip_address: Optional[str] = None,
    ) -> uuid.UUID:
        """Log PHI access event (separate from general audit).

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        actor_id : uuid.UUID
            Actor ID (required for PHI)
        actor_type : str
            Actor type
        action : str
            Action: 'phi_accessed', 'phi_redacted', 'recording_accessed'
        resource_type : str
            Resource type: 'transcript', 'recording', 'consent_record'
        resource_id : str
            Resource ID
        reason : str
            Reason for access (required for PHI)
        session_id : Optional[uuid.UUID]
            Session ID
        ip_address : Optional[str]
            IP address

        Returns
        -------
        uuid.UUID
            Event ID
        """
        event_id = uuid.uuid4()

        async with self.db_pool.acquire() as conn:
            # Get previous hash
            prev_hash_row = await conn.fetchrow(
                """
                SELECT current_hash FROM audit.phi_access_log
                ORDER BY id DESC LIMIT 1
                """,
            )
            prev_hash = (
                prev_hash_row["current_hash"]
                if prev_hash_row
                else "0" * 64
            )

            # Compute current hash
            current_hash = self._compute_hash(
                prev_hash=prev_hash,
                event_id=str(event_id),
                tenant_id=str(tenant_id),
                action=action,
                timestamp=datetime.now(timezone.utc).isoformat(),
            )

            # Insert event
            await conn.execute(
                """
                INSERT INTO audit.phi_access_log (
                    event_id, tenant_id, actor_id, actor_type, action,
                    resource_type, resource_id, reason,
                    session_id, ip_address,
                    prev_hash, current_hash
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12)
                """,
                event_id,
                tenant_id,
                actor_id,
                actor_type,
                action,
                resource_type,
                resource_id,
                reason,
                session_id,
                ip_address,
                prev_hash,
                current_hash,
            )

        audit_events_logged.labels(action=action).inc()

        logger.warning(
            "phi_access_logged",
            event_id=str(event_id),
            action=action,
            tenant_id=str(tenant_id),
            actor_id=str(actor_id),
            resource_type=resource_type,
            reason=reason,
        )

        return event_id

    async def batch_log(
        self,
        tenant_id: uuid.UUID,
        events: list[dict[str, Any]],
    ) -> list[uuid.UUID]:
        """Batch log multiple events for high-throughput scenarios.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID (same for all events)
        events : list[dict]
            List of event dicts with keys: actor_id, actor_type, action,
            resource_type, resource_id, reason, details

        Returns
        -------
        list[uuid.UUID]
            List of event IDs
        """
        import time

        start_time = time.time()
        event_ids = []

        async with self.db_pool.acquire() as conn:
            async with conn.transaction():
                for event_data in events:
                    event_id = await self.log_event(
                        tenant_id=tenant_id,
                        **event_data,
                    )
                    event_ids.append(event_id)

        latency_ms = (time.time() - start_time) * 1000
        audit_batch_latency_ms.observe(latency_ms)

        logger.info(
            "batch_audit_logged",
            event_count=len(events),
            latency_ms=latency_ms,
        )

        return event_ids

    async def verify_chain(
        self,
        tenant_id: uuid.UUID,
        start_id: int,
        end_id: int,
    ) -> ChainVerification:
        """Verify hash chain integrity for tenant events.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        start_id : int
            Start row ID
        end_id : int
            End row ID

        Returns
        -------
        ChainVerification
            Verification result
        """
        async with self.db_pool.acquire() as conn:
            rows = await conn.fetch(
                """
                SELECT id, event_id, tenant_id, action, prev_hash, current_hash, created_at
                FROM audit.audit_log
                WHERE tenant_id = $1 AND id >= $2 AND id <= $3
                ORDER BY id ASC
                """,
                tenant_id,
                start_id,
                end_id,
            )

        if not rows:
            return ChainVerification(
                is_valid=True,
                verified_count=0,
                error_message="No rows to verify",
            )

        # Verify chain
        for i, row in enumerate(rows):
            expected_hash = self._compute_hash(
                prev_hash=row["prev_hash"],
                event_id=str(row["event_id"]),
                tenant_id=str(row["tenant_id"]),
                action=row["action"],
                timestamp=row["created_at"].isoformat(),
            )

            if expected_hash != row["current_hash"]:
                logger.error(
                    "hash_chain_tamper_detected",
                    row_id=row["id"],
                    tenant_id=str(tenant_id),
                )
                return ChainVerification(
                    is_valid=False,
                    verified_count=i,
                    first_tampered_id=row["id"],
                    error_message=f"Hash mismatch at row {row['id']}",
                )

        logger.info(
            "hash_chain_verified",
            tenant_id=str(tenant_id),
            verified_count=len(rows),
        )

        return ChainVerification(
            is_valid=True,
            verified_count=len(rows),
        )

    @staticmethod
    def _compute_hash(
        prev_hash: str,
        event_id: str,
        tenant_id: str,
        action: str,
        timestamp: str,
    ) -> str:
        """Compute SHA-256 hash for audit chain.

        Parameters
        ----------
        prev_hash : str
            Previous hash in chain
        event_id : str
            Event ID
        tenant_id : str
            Tenant ID
        action : str
            Action
        timestamp : str
            Timestamp

        Returns
        -------
        str
            Hex-encoded SHA-256 hash
        """
        data = f"{prev_hash}|{event_id}|{tenant_id}|{action}|{timestamp}"
        return hashlib.sha256(data.encode()).hexdigest()
