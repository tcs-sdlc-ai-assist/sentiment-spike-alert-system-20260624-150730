import logging
from datetime import datetime
from typing import Optional, List

from sqlalchemy import select, desc, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import (
    Alert,
    AuditLog,
    AlertConfig,
    Account,
    User,
    AlertSeverity,
)
from src.schemas import AlertConfigUpdate
from src.services.sentiment import detect_negative_sentiment_spike

logger = logging.getLogger("sentiment_spike_alert.alerts")

async def generate_alert_if_spike(
    session: AsyncSession, account_id: int, user_id: Optional[int] = None
) -> Optional[Alert]:
    """
    Detects a negative sentiment spike and generates an alert if needed.
    Also records an audit log for alert generation.
    Returns the Alert if generated, else None.
    """
    spike = await detect_negative_sentiment_spike(session, account_id)
    if not spike:
        return None

    negative_count, severity, metadata = spike

    # Prevent duplicate alerts for the same window (idempotency)
    existing_alert = await session.execute(
        select(Alert)
        .where(
            Alert.account_id == account_id,
            Alert.triggered_at >= datetime.fromisoformat(metadata["window_start"]),
            Alert.triggered_at <= datetime.fromisoformat(metadata["window_end"]),
            Alert.severity == severity,
        )
    )
    if existing_alert.scalar_one_or_none():
        logger.info(f"Duplicate alert prevented for account {account_id} in window.")
        return None

    alert = Alert(
        account_id=account_id,
        triggered_at=datetime.utcnow(),
        review_count=negative_count,
        severity=severity,
        criteria="Negative sentiment spike > threshold",
        metadata=metadata,
        created_by=user_id,
        created_at=datetime.utcnow(),
        acknowledged=False,
    )
    session.add(alert)
    await session.flush()  # Get alert.id

    # Audit log
    audit = AuditLog(
        account_id=account_id,
        user_id=user_id,
        action="alert_generated",
        details={
            "alert_id": alert.id,
            "severity": severity,
            "review_count": negative_count,
            "metadata": metadata,
        },
        created_at=datetime.utcnow(),
    )
    session.add(audit)
    await session.commit()
    await session.refresh(alert)
    logger.info(f"Alert generated and audit logged for account {account_id}: {alert.id}")
    return alert

async def get_alerts_for_account(
    session: AsyncSession, account_id: int, limit: int = 50
) -> List[Alert]:
    """
    Fetch recent alerts for a given account, ordered by triggered_at descending.
    """
    result = await session.execute(
        select(Alert)
        .where(Alert.account_id == account_id)
        .order_by(desc(Alert.triggered_at))
        .limit(limit)
    )
    return result.scalars().all()

async def get_alert_config_for_account(
    session: AsyncSession, account_id: int
) -> Optional[AlertConfig]:
    """
    Fetch the alert configuration for a given account.
    """
    result = await session.execute(
        select(AlertConfig).where(AlertConfig.account_id == account_id)
    )
    return result.scalar_one_or_none()

async def update_alert_config_for_account(
    session: AsyncSession, account_id: int, config_update: AlertConfigUpdate
) -> AlertConfig:
    """
    Update the alert configuration for a given account.
    Validates input and provides guidance for misconfiguration.
    Records an audit log for config changes.
    """
    config = await get_alert_config_for_account(session, account_id)
    if not config:
        raise ValueError("Alert configuration not found for this account.")

    guidance = None
    # Validate and update fields
    if config_update.threshold is not None:
        if config_update.threshold < 1 or config_update.threshold > 1000:
            guidance = "Threshold must be between 1 and 1000."
            raise ValueError(guidance)
        config.threshold = config_update.threshold
    if config_update.time_window_minutes is not None:
        if config_update.time_window_minutes < 5 or config_update.time_window_minutes > 1440:
            guidance = "Time window must be between 5 and 1440 minutes."
            raise ValueError(guidance)
        config.time_window_minutes = config_update.time_window_minutes
    if config_update.min_severity is not None:
        config.min_severity = config_update.min_severity

    # Provide guidance for misconfiguration (e.g., too low/high threshold)
    if config.threshold < 2:
        guidance = "A threshold below 2 may cause excessive alerts. Consider increasing."
    elif config.threshold > 500:
        guidance = "A threshold above 500 may cause missed spikes. Consider decreasing."
    if config.time_window_minutes < 10:
        guidance = (guidance or "") + " Short time windows may cause false positives."
    elif config.time_window_minutes > 720:
        guidance = (guidance or "") + " Long time windows may delay alerting."
    config.guidance = guidance

    await session.flush()

    # Audit log
    audit = AuditLog(
        account_id=account_id,
        user_id=None,
        action="config_updated",
        details={
            "threshold": config.threshold,
            "time_window_minutes": config.time_window_minutes,
            "min_severity": config.min_severity,
            "guidance": guidance,
        },
        created_at=datetime.utcnow(),
    )
    session.add(audit)
    await session.commit()
    await session.refresh(config)
    logger.info(f"Alert config updated for account {account_id}")
    return config

# --- Exports ---
__all__ = [
    "generate_alert_if_spike",
    "get_alerts_for_account",
    "get_alert_config_for_account",
    "update_alert_config_for_account",
]