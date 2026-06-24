import logging
from datetime import datetime, timedelta
from typing import Optional, Tuple

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import Review, AlertConfig, AlertSeverity

logger = logging.getLogger("sentiment_spike_alert.sentiment")

NEGATIVE_SENTIMENT_THRESHOLD = -0.3  # Default threshold for negative sentiment score

async def get_alert_config(
    session: AsyncSession, account_id: int
) -> Optional[AlertConfig]:
    """
    Fetch the alert configuration for the given account.
    """
    result = await session.execute(
        select(AlertConfig).where(AlertConfig.account_id == account_id)
    )
    return result.scalar_one_or_none()

async def count_negative_reviews(
    session: AsyncSession, account_id: int, since: datetime
) -> int:
    """
    Count the number of negative reviews for an account since a given datetime.
    """
    result = await session.execute(
        select(func.count(Review.id)).where(
            Review.account_id == account_id,
            Review.created_at >= since,
            Review.sentiment_score <= NEGATIVE_SENTIMENT_THRESHOLD,
        )
    )
    return result.scalar_one()

def determine_severity(
    negative_count: int, threshold: int
) -> AlertSeverity:
    """
    Determine alert severity based on how much the count exceeds the threshold.
    """
    if negative_count >= threshold * 3:
        return AlertSeverity.critical
    elif negative_count >= threshold * 2:
        return AlertSeverity.high
    elif negative_count >= threshold * 1.5:
        return AlertSeverity.medium
    else:
        return AlertSeverity.low

async def detect_negative_sentiment_spike(
    session: AsyncSession, account_id: int
) -> Optional[Tuple[int, AlertSeverity, dict]]:
    """
    Detect if a negative sentiment spike has occurred for the given account.

    Returns:
        Tuple of (negative_review_count, severity, metadata) if a spike is detected,
        or None if no spike.
    """
    config = await get_alert_config(session, account_id)
    if not config:
        logger.warning(f"No alert config found for account {account_id}")
        return None

    now = datetime.utcnow()
    window_start = now - timedelta(minutes=config.time_window_minutes)
    negative_count = await count_negative_reviews(session, account_id, window_start)

    logger.info(
        f"Account {account_id}: {negative_count} negative reviews in last {config.time_window_minutes} minutes (threshold={config.threshold})"
    )

    if negative_count >= config.threshold:
        severity = determine_severity(negative_count, config.threshold)
        if severity < config.min_severity:
            logger.info(
                f"Spike detected but below min_severity ({severity} < {config.min_severity})"
            )
            return None
        metadata = {
            "window_start": window_start.isoformat(),
            "window_end": now.isoformat(),
            "threshold": config.threshold,
            "actual_count": negative_count,
            "time_window_minutes": config.time_window_minutes,
            "min_severity": config.min_severity,
        }
        return negative_count, severity, metadata

    return None

# --- Exports ---
__all__ = [
    "detect_negative_sentiment_spike",
    "NEGATIVE_SENTIMENT_THRESHOLD",
]