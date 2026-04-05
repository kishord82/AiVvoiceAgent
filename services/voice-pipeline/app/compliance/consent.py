"""Consent management for DPDP Act 2023 and HIPAA compliance."""

import uuid
from datetime import datetime, timezone
from typing import Optional

import asyncpg
import structlog
from prometheus_client import Counter

logger = structlog.get_logger()

# Metrics
consent_recorded = Counter(
    "consent_recorded_total",
    "Total consent records",
    ["consent_type", "is_granted"],
)
consent_revoked = Counter(
    "consent_revoked_total",
    "Total consent revocations",
    ["consent_type"],
)


class ConsentManager:
    """Consent manager for DPDP Act 2023 and HIPAA compliance.

    Consent types:
    - recording: Audio recording consent
    - data_processing: Personal data processing
    - ai_interaction: AI interaction consent
    - marketing: Marketing communications

    Methods:
    - voice: IVR prompt at call start
    - sms: SMS prompt
    - web: Web form
    - api: API-based (e.g., from CRM)

    Default: Recording consent prompted at call start via IVR.
    """

    CONSENT_TYPES = {
        "recording",
        "data_processing",
        "ai_interaction",
        "marketing",
    }

    CONSENT_METHODS = {
        "voice",
        "sms",
        "web",
        "api",
    }

    def __init__(self, db_pool: asyncpg.Pool):
        """Initialize consent manager.

        Parameters
        ----------
        db_pool : asyncpg.Pool
            Async PostgreSQL connection pool
        """
        self.db_pool = db_pool

    async def record_consent(
        self,
        tenant_id: uuid.UUID,
        caller_phone: str,
        consent_type: str,
        is_granted: bool,
        method: str,
        ip_address: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> uuid.UUID:
        """Record consent decision for caller.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        caller_phone : str
            Caller phone number
        consent_type : str
            Type of consent
        is_granted : bool
            Whether consent was granted
        method : str
            Method: voice, sms, web, api
        ip_address : Optional[str]
            IP address of consent action
        metadata : Optional[dict]
            Additional metadata

        Returns
        -------
        uuid.UUID
            Consent record ID
        """
        if consent_type not in self.CONSENT_TYPES:
            raise ValueError(f"Invalid consent type: {consent_type}")
        if method not in self.CONSENT_METHODS:
            raise ValueError(f"Invalid consent method: {method}")

        consent_id = uuid.uuid4()

        async with self.db_pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO vaya.consent_records (
                    id, tenant_id, caller_phone, consent_type,
                    is_granted, granted_at, ip_address, consent_method, metadata
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9)
                """,
                consent_id,
                tenant_id,
                caller_phone,
                consent_type,
                is_granted,
                datetime.now(timezone.utc) if is_granted else None,
                ip_address,
                method,
                metadata or {},
            )

        consent_recorded.labels(
            consent_type=consent_type,
            is_granted=is_granted,
        ).inc()

        logger.info(
            "consent_recorded",
            consent_id=str(consent_id),
            consent_type=consent_type,
            is_granted=is_granted,
            method=method,
            tenant_id=str(tenant_id),
        )

        return consent_id

    async def check_consent(
        self,
        tenant_id: uuid.UUID,
        caller_phone: str,
        consent_type: str,
    ) -> bool:
        """Check if caller has granted consent for action.

        Checks most recent consent record. Returns False if no record found.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        caller_phone : str
            Caller phone number
        consent_type : str
            Type of consent

        Returns
        -------
        bool
            True if consent granted
        """
        if consent_type not in self.CONSENT_TYPES:
            raise ValueError(f"Invalid consent type: {consent_type}")

        async with self.db_pool.acquire() as conn:
            row = await conn.fetchrow(
                """
                SELECT is_granted FROM vaya.consent_records
                WHERE tenant_id = $1 AND caller_phone = $2 AND consent_type = $3
                ORDER BY created_at DESC LIMIT 1
                """,
                tenant_id,
                caller_phone,
                consent_type,
            )

        has_consent = row["is_granted"] if row else False

        logger.debug(
            "consent_checked",
            consent_type=consent_type,
            has_consent=has_consent,
            tenant_id=str(tenant_id),
        )

        return has_consent

    async def revoke_consent(
        self,
        tenant_id: uuid.UUID,
        caller_phone: str,
        consent_type: str,
        ip_address: Optional[str] = None,
        reason: Optional[str] = None,
    ) -> bool:
        """Revoke consent for caller.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        caller_phone : str
            Caller phone number
        consent_type : str
            Type of consent to revoke
        ip_address : Optional[str]
            IP address of revocation
        reason : Optional[str]
            Reason for revocation

        Returns
        -------
        bool
            True if revocation successful
        """
        if consent_type not in self.CONSENT_TYPES:
            raise ValueError(f"Invalid consent type: {consent_type}")

        async with self.db_pool.acquire() as conn:
            result = await conn.execute(
                """
                UPDATE vaya.consent_records
                SET is_granted = false, revoked_at = NOW()
                WHERE tenant_id = $1 AND caller_phone = $2 AND consent_type = $3
                AND is_granted = true
                """,
                tenant_id,
                caller_phone,
                consent_type,
            )

        revoked = result != "UPDATE 0"

        if revoked:
            consent_revoked.labels(consent_type=consent_type).inc()

            logger.info(
                "consent_revoked",
                consent_type=consent_type,
                tenant_id=str(tenant_id),
                reason=reason,
            )

        return revoked

    async def get_consent_history(
        self,
        tenant_id: uuid.UUID,
        caller_phone: str,
        consent_type: Optional[str] = None,
        limit: int = 10,
    ) -> list[dict]:
        """Get consent history for caller.

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        caller_phone : str
            Caller phone number
        consent_type : Optional[str]
            Filter by consent type
        limit : int
            Maximum records to return

        Returns
        -------
        list[dict]
            Consent records
        """
        async with self.db_pool.acquire() as conn:
            if consent_type:
                rows = await conn.fetch(
                    """
                    SELECT
                        id, consent_type, is_granted, granted_at, revoked_at,
                        consent_method, created_at
                    FROM vaya.consent_records
                    WHERE tenant_id = $1 AND caller_phone = $2 AND consent_type = $3
                    ORDER BY created_at DESC LIMIT $4
                    """,
                    tenant_id,
                    caller_phone,
                    consent_type,
                    limit,
                )
            else:
                rows = await conn.fetch(
                    """
                    SELECT
                        id, consent_type, is_granted, granted_at, revoked_at,
                        consent_method, created_at
                    FROM vaya.consent_records
                    WHERE tenant_id = $1 AND caller_phone = $2
                    ORDER BY created_at DESC LIMIT $3
                    """,
                    tenant_id,
                    caller_phone,
                    limit,
                )

        return [dict(row) for row in rows]

    async def get_caller_consent_status(
        self,
        tenant_id: uuid.UUID,
        caller_phone: str,
    ) -> dict[str, bool]:
        """Get all consent statuses for caller.

        Returns
        -------
        dict[str, bool]
            Consent type → granted (True/False)
        """
        async with self.db_pool.acquire() as conn:
            rows = await conn.fetch(
                """
                WITH latest_consents AS (
                    SELECT
                        consent_type, is_granted,
                        ROW_NUMBER() OVER (PARTITION BY consent_type ORDER BY created_at DESC) as rn
                    FROM vaya.consent_records
                    WHERE tenant_id = $1 AND caller_phone = $2
                )
                SELECT consent_type, is_granted FROM latest_consents WHERE rn = 1
                """,
                tenant_id,
                caller_phone,
            )

        # Initialize all consent types as False (default: no consent)
        status = {ct: False for ct in self.CONSENT_TYPES}

        # Update with actual values
        for row in rows:
            status[row["consent_type"]] = row["is_granted"]

        logger.debug(
            "caller_consent_status",
            consent_status=status,
            tenant_id=str(tenant_id),
        )

        return status

    async def record_72h_breach_notification(
        self,
        tenant_id: uuid.UUID,
        caller_phone: str,
        breach_reason: str,
        affected_data_types: list[str],
        ip_address: Optional[str] = None,
    ) -> uuid.UUID:
        """Record breach notification (72-hour notification requirement).

        Parameters
        ----------
        tenant_id : uuid.UUID
            Tenant ID
        caller_phone : str
            Caller phone number
        breach_reason : str
            Reason for breach
        affected_data_types : list[str]
            Types of data affected
        ip_address : Optional[str]
            IP address

        Returns
        -------
        uuid.UUID
            Breach notification ID
        """
        notification_id = uuid.uuid4()

        async with self.db_pool.acquire() as conn:
            await conn.execute(
                """
                INSERT INTO vaya.consent_records (
                    id, tenant_id, caller_phone, consent_type, is_granted,
                    ip_address, consent_method, metadata
                ) VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
                """,
                notification_id,
                tenant_id,
                caller_phone,
                "breach_notification",
                False,
                ip_address,
                "api",
                {
                    "breach_reason": breach_reason,
                    "affected_data_types": affected_data_types,
                    "notification_deadline": datetime.now(timezone.utc)
                    .isoformat(),
                },
            )

        logger.critical(
            "breach_notification_recorded",
            notification_id=str(notification_id),
            tenant_id=str(tenant_id),
            breach_reason=breach_reason,
            affected_data_types=affected_data_types,
        )

        return notification_id
