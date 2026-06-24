from datetime import datetime, timedelta
from typing import Optional, Any
import enum

from sqlalchemy import (
    Column,
    Integer,
    String,
    DateTime,
    ForeignKey,
    Boolean,
    Float,
    Enum,
    UniqueConstraint,
    Index,
    Text,
    JSON,
)
from sqlalchemy.orm import (
    declarative_base,
    relationship,
)
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker

from src.config import get_settings

Base = declarative_base()

# Database engine and session factory
settings = get_settings()
DATABASE_URL = settings.DATABASE_URL

async_engine = create_async_engine(DATABASE_URL, echo=False, future=True)
async_session_factory = async_sessionmaker(
    bind=async_engine, expire_on_commit=False, class_=AsyncSession
)

async def get_async_session() -> AsyncSession:
    async with async_session_factory() as session:
        yield session

# --- Enums ---

class UserRole(str, enum.Enum):
    support_lead = "support_lead"
    support_agent = "support_agent"
    viewer = "viewer"

class AlertSeverity(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"

# --- Models ---

class Account(Base):
    __tablename__ = "accounts"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(128), unique=True, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    users = relationship("User", back_populates="account", cascade="all, delete")
    reviews = relationship("Review", back_populates="account", cascade="all, delete")
    alerts = relationship("Alert", back_populates="account", cascade="all, delete")
    alert_config = relationship("AlertConfig", uselist=False, back_populates="account", cascade="all, delete")

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(256), unique=True, nullable=False, index=True)
    hashed_password = Column(String(256), nullable=False)
    full_name = Column(String(128), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    role = Column(Enum(UserRole), default=UserRole.viewer, nullable=False)
    account_id = Column(Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    account = relationship("Account", back_populates="users")

class Review(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        Index("ix_reviews_account_created", "account_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    content = Column(Text, nullable=False)
    sentiment_score = Column(Float, nullable=True)  # -1.0 (very negative) to 1.0 (very positive)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    account = relationship("Account", back_populates="reviews")
    user = relationship("User")

class Alert(Base):
    __tablename__ = "alerts"
    __table_args__ = (
        Index("ix_alerts_account_created", "account_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    triggered_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    review_count = Column(Integer, nullable=False)
    severity = Column(Enum(AlertSeverity), nullable=False)
    criteria = Column(String(256), nullable=False)  # e.g., "Negative sentiment spike > threshold"
    metadata = Column(JSON, nullable=True)  # Additional info (window, threshold, etc.)
    created_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    acknowledged = Column(Boolean, default=False, nullable=False)
    acknowledged_by = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    acknowledged_at = Column(DateTime, nullable=True)

    account = relationship("Account", back_populates="alerts")
    creator = relationship("User", foreign_keys=[created_by])
    acknowledger = relationship("User", foreign_keys=[acknowledged_by])

class AlertConfig(Base):
    __tablename__ = "alert_configs"
    __table_args__ = (
        UniqueConstraint("account_id", name="uq_alert_config_account"),
    )

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    threshold = Column(Integer, default=5, nullable=False)  # Number of negative reviews to trigger
    time_window_minutes = Column(Integer, default=60, nullable=False)  # Time window for spike detection
    min_severity = Column(Enum(AlertSeverity), default=AlertSeverity.low, nullable=False)
    guidance = Column(String(512), nullable=True)  # Guidance for misconfiguration
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    account = relationship("Account", back_populates="alert_config")

class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_account_created", "account_id", "created_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    account_id = Column(Integer, ForeignKey("accounts.id", ondelete="CASCADE"), nullable=False)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    action = Column(String(128), nullable=False)  # e.g., "alert_generated", "config_updated"
    details = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    account = relationship("Account")
    user = relationship("User")

# --- Exports ---
__all__ = [
    "Base",
    "async_engine",
    "async_session_factory",
    "get_async_session",
    "UserRole",
    "AlertSeverity",
    "Account",
    "User",
    "Review",
    "Alert",
    "AlertConfig",
    "AuditLog",
]