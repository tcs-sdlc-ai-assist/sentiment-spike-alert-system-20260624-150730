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
    Alert,
    AuditLog,
    AlertSeverity,
    async_engine,
    async_session_factory,
    UserRole,
)
from src.services.alerts import (
    generate_alert_if_spike,
    get_alerts_for_account,
    get_alert_config_for_account,
    update_alert_config_for_account,
)
from src.schemas import AlertConfigUpdate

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
async def test_accounts(session: AsyncSession):
    acc1 = Account(name="Account One")
    acc2 = Account(name="Account Two")
    session.add_all([acc1, acc2])
    await session.flush()
    return acc1, acc2

@pytest.fixture
async def test_users(session: AsyncSession, test_accounts):
    acc1, acc2 = test_accounts
    user1 = User(
        email="lead1@test.com",
        hashed_password="hash1",
        full_name="Lead One",
        is_active=True,
        role=UserRole.support_lead,
        account_id=acc1.id,
    )
    user2 = User(
        email="lead2@test.com",
        hashed_password="hash2",
        full_name="Lead Two",
        is_active=True,
        role=UserRole.support_lead,
        account_id=acc2.id,
    )
    session.add_all([user1, user2])
    await session.flush()
    return user1, user2

@pytest.fixture
async def alert_configs(session: AsyncSession, test_accounts):
    acc1, acc2 = test_accounts
    config1 = AlertConfig(
        account_id=acc1.id,
        threshold=2,
        time_window_minutes=60,
        min_severity=AlertSeverity.low,
    )
    config2 = AlertConfig(
        account_id=acc2.id,
        threshold=3,
        time_window_minutes=60,
        min_severity=AlertSeverity.low,
    )
    session.add_all([config1, config2])
    await session.commit()
    return config1, config2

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
async def test_alert_generation_and_audit_log(session, test_accounts, alert_configs, test_users):
    acc1, _ = test_accounts
    user1, _ = test_users
    # Add 2 negative reviews to trigger alert (threshold=2)
    for _ in range(2):
        await add_review(session, acc1.id, sentiment_score=-0.8)
    await session.commit()
    alert = await generate_alert_if_spike(session, acc1.id, user_id=user1.id)
    assert alert is not None
    assert alert.review_count == 2
    # Check audit log
    result = await session.execute(
        AuditLog.__table__.select().where(AuditLog.account_id == acc1.id, AuditLog.action == "alert_generated")
    )
    logs = result.fetchall()
    assert len(logs) == 1

@pytest.mark.asyncio
async def test_no_duplicate_alerts_in_same_window(session, test_accounts, alert_configs, test_users):
    acc1, _ = test_accounts
    user1, _ = test_users
    now = datetime.utcnow()
    # Add 2 negative reviews
    for _ in range(2):
        await add_review(session, acc1.id, sentiment_score=-0.8, created_at=now)
    await session.commit()
    alert1 = await generate_alert_if_spike(session, acc1.id, user_id=user1.id)
    alert2 = await generate_alert_if_spike(session, acc1.id, user_id=user1.id)
    # Only one alert should be generated in the same window
    assert alert1 is not None
    assert alert2 is None

@pytest.mark.asyncio
async def test_per_account_isolation(session, test_accounts, alert_configs, test_users):
    acc1, acc2 = test_accounts
    user1, user2 = test_users
    # Add reviews to acc1 only
    for _ in range(2):
        await add_review(session, acc1.id, sentiment_score=-0.8)
    await session.commit()
    alert1 = await generate_alert_if_spike(session, acc1.id, user_id=user1.id)
    alert2 = await generate_alert_if_spike(session, acc2.id, user_id=user2.id)
    # Only acc1 should get an alert
    assert alert1 is not None
    assert alert2 is None

@pytest.mark.asyncio
async def test_alert_config_update_and_guidance(session, test_accounts, alert_configs, session):
    acc1, _ = test_accounts
    # Update config to a low threshold (should get guidance)
    config_update = AlertConfigUpdate(threshold=1, time_window_minutes=5)
    config = await update_alert_config_for_account(session, acc1.id, config_update)
    assert config.threshold == 1
    assert config.time_window_minutes == 5
    assert config.guidance is not None
    # Update config to a high threshold (should get guidance)
    config_update = AlertConfigUpdate(threshold=600)
    config = await update_alert_config_for_account(session, acc1.id, config_update)
    assert config.threshold == 600
    assert "missed spikes" in (config.guidance or "")

@pytest.mark.asyncio
async def test_get_alerts_for_account(session, test_accounts, alert_configs):
    acc1, _ = test_accounts
    now = datetime.utcnow()
    # Add 2 negative reviews to trigger alert
    for _ in range(2):
        await add_review(session, acc1.id, sentiment_score=-0.8, created_at=now)
    await session.commit()
    alert = await generate_alert_if_spike(session, acc1.id)
    alerts = await get_alerts_for_account(session, acc1.id)
    assert len(alerts) >= 1
    assert alerts[0].account_id == acc1.id