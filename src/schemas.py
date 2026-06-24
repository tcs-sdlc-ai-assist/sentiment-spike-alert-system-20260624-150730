from datetime import datetime
from typing import Optional, Any, Dict

from pydantic import BaseModel, EmailStr, Field, validator, root_validator

from src.models import UserRole, AlertSeverity

# --- User Schemas ---

class UserBase(BaseModel):
    email: EmailStr
    full_name: Optional[str] = None
    is_active: bool = True
    role: UserRole

class UserOut(UserBase):
    id: int
    account_id: int
    created_at: datetime

    class Config:
        orm_mode = True

# --- Account Schemas ---

class AccountOut(BaseModel):
    id: int
    name: str
    created_at: datetime

    class Config:
        orm_mode = True

# --- Review Schemas ---

class ReviewIn(BaseModel):
    account_id: int = Field(..., description="ID of the account this review belongs to")
    content: str = Field(..., min_length=1, max_length=5000)
    created_at: Optional[datetime] = Field(default_factory=datetime.utcnow)
    sentiment_score: Optional[float] = Field(
        None, ge=-1.0, le=1.0, description="Sentiment score (-1.0 to 1.0)"
    )

    @validator("content")
    def content_not_empty(cls, v):
        if not v.strip():
            raise ValueError("Review content must not be empty.")
        return v

class ReviewOut(BaseModel):
    id: int
    account_id: int
    user_id: Optional[int]
    content: str
    sentiment_score: Optional[float]
    created_at: datetime

    class Config:
        orm_mode = True

# --- Alert Schemas ---

class AlertOut(BaseModel):
    id: int
    account_id: int
    triggered_at: datetime
    review_count: int
    severity: AlertSeverity
    criteria: str
    metadata: Optional[Dict[str, Any]]
    created_by: Optional[int]
    created_at: datetime
    acknowledged: bool
    acknowledged_by: Optional[int]
    acknowledged_at: Optional[datetime]

    class Config:
        orm_mode = True

# --- Alert Config Schemas ---

class AlertConfigOut(BaseModel):
    id: int
    account_id: int
    threshold: int
    time_window_minutes: int
    min_severity: AlertSeverity
    guidance: Optional[str]
    updated_at: datetime

    class Config:
        orm_mode = True

class AlertConfigUpdate(BaseModel):
    threshold: Optional[int] = Field(
        None, ge=1, le=1000, description="Number of negative reviews to trigger an alert"
    )
    time_window_minutes: Optional[int] = Field(
        None, ge=5, le=1440, description="Time window in minutes for spike detection"
    )
    min_severity: Optional[AlertSeverity] = Field(
        None, description="Minimum severity level for alerts"
    )

    @root_validator
    def validate_config(cls, values):
        threshold = values.get("threshold")
        time_window = values.get("time_window_minutes")
        if threshold is not None and (threshold < 1 or threshold > 1000):
            raise ValueError("Threshold must be between 1 and 1000.")
        if time_window is not None and (time_window < 5 or time_window > 1440):
            raise ValueError("Time window must be between 5 and 1440 minutes.")
        return values

# --- Audit Log Schemas ---

class AuditLogOut(BaseModel):
    id: int
    account_id: int
    user_id: Optional[int]
    action: str
    details: Optional[dict]
    created_at: datetime

    class Config:
        orm_mode = True

# --- Exports ---
__all__ = [
    "UserBase",
    "UserOut",
    "AccountOut",
    "ReviewIn",
    "ReviewOut",
    "AlertOut",
    "AlertConfigOut",
    "AlertConfigUpdate",
    "AuditLogOut",
]