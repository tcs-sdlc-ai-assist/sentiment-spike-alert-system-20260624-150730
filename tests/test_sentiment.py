import asyncio
from datetime import datetime, timedelta

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.models import (
    Base,
    Account,
    User,
    Review,
    AlertConfig,
    AlertSeverity,
    async_engine,
    async_session_factory,
    UserRole,
)
from src.services.sentiment import detect_negative_sentiment_spike, NEGATIVE_SENTIMENT_THRESHOLD

@pytest.fixture(scope="module")
def event_loop():
    loop = asyncio.get_event_loop()
    yield loop

@pytest.fixture(scope="module", autouse=True)
async def setup_database():
    # Create tables
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    # Drop tables after tests
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

@pytest.fixture
async def session():
    async with async_session_factory() as session:
        yield session
        await session.rollback()

@pytest.fixture
async def test_account(session: AsyncSession):
    account = Account(name="Test Account")
    session.add(account)
    await session.flush()
    return account

@pytest.fixture
async def test_user(session: AsyncSession, test_account: Account):
    user = User(
        email="lead@test.com",
        hashed_password="not_a_real_hash",
        full_name="Support Lead",
        is_active=True,
        role=UserRole.support_lead,
        account_id=test_account.id,
    )
    session.add(user)
    await session.flush()
    return user

@pytest.fixture
async def alert_config(session: AsyncSession, test_account: Account):
    config = AlertConfig(
        account_id=test_account.id,
        threshold=3,
        time_window_minutes=60,
        min_severity=AlertSeverity.low,
    )
    session.add(config)
    await session.commit()
    return config

async def add_review(session, account_id, sentiment_score, created_at=None):
    review = Review(
        account_id=account_id,
        user_id=None,
        content="Test review",
        sentiment_score=sentiment_score,
        created_at=created_at or datetime.utcnow(),
    )
    session.add(review)
    await session.flush()
    return review

@pytest.mark.asyncio
async def test_no_spike_detected(session, test_account, alert_config):
    # No reviews
    result = await detect_negative_sentiment_spike(session, test_account.id)
    assert result is None

@pytest.mark.asyncio
async def test_spike_detected(session, test_account, alert_config):
    now = datetime.utcnow()
    # Add 3 negative reviews within the window
    for _ in range(3):
        await add_review(session, test_account.id, sentiment_score=-0.8, created_at=now - timedelta(minutes=10))
    await session.commit()
    result = await detect_negative_sentiment_spike(session, test_account.id)
    assert result is not None
    negative_count, severity, metadata = result
    assert negative_count == 3
    assert severity == AlertSeverity.low
    assert metadata["threshold"] == 3

@pytest.mark.asyncio
async def test_spike_severity_levels(session, test_account, alert_config):
    now = datetime.utcnow()
    # Add 6 negative reviews (threshold=3, so 2x threshold)
    for _ in range(6):
        await add_review(session, test_account.id, sentiment_score=-0.7, created_at=now - timedelta(minutes=5))
    await session.commit()
    result = await detect_negative_sentiment_spike(session, test_account.id)
    assert result is not None
    negative_count, severity, metadata = result
    assert negative_count == 6
    assert severity == AlertSeverity.high

@pytest.mark.asyncio
async def test_spike_below_min_severity(session, test_account, alert_config):
    # Set min_severity to high
    alert_config.min_severity = AlertSeverity.high
    await session.commit()
    now = datetime.utcnow()
    # Add 3 negative reviews (threshold=3, severity=low)
    for _ in range(3):
        await add_review(session, test_account.id, sentiment_score=-0.9, created_at=now - timedelta(minutes=2))
    await session.commit()
    result = await detect_negative_sentiment_spike(session, test_account.id)
    # Should be None because severity is below min_severity
    assert result is None

@pytest.mark.asyncio
async def test_spike_outside_time_window(session, test_account, alert_config):
    now = datetime.utcnow()
    # Add 3 negative reviews outside the window
    for _ in range(3):
        await add_review(session, test_account.id, sentiment_score=-0.8, created_at=now - timedelta(minutes=120))
    await session.commit()
    result = await detect_negative_sentiment_spike(session, test_account.id)
    assert result is None

@pytest.mark.asyncio
async def test_spike_with_mixed_sentiment(session, test_account, alert_config):
    now = datetime.utcnow()
    # Add 2 negative, 2 positive reviews
    for _ in range(2):
        await add_review(session, test_account.id, sentiment_score=-0.8, created_at=now - timedelta(minutes=5))
    for _ in range(2):
        await add_review(session, test_account.id, sentiment_score=0.7, created_at=now - timedelta(minutes=5))
    await session.commit()
    result = await detect_negative_sentiment_spike(session, test_account.id)
    # Not enough negative reviews for spike (threshold=3)
    assert result is None