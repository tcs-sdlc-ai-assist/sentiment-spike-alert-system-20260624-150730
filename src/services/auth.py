import logging
from typing import Optional, Callable, Awaitable

from fastapi import Depends, HTTPException, status, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from src.models import User, Account, UserRole, async_session_factory

logger = logging.getLogger("sentiment_spike_alert.auth")

# --- Dependency to get current user (stub for real authentication) ---

async def get_current_user(request: Request, session: AsyncSession = Depends(lambda: async_session_factory())) -> User:
    """
    Retrieve the current authenticated user from the session/cookie.
    Replace this stub with real authentication (e.g., OAuth2, JWT, etc.).
    """
    user_id = request.session.get("user_id")
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Not authenticated")
    result = await session.execute(select(User).where(User.id == user_id, User.is_active == True))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive")
    return user

# --- Per-account authorization helpers ---

async def get_user_account(user: User, session: AsyncSession) -> Optional[Account]:
    """
    Fetch the account for the given user.
    """
    result = await session.execute(select(Account).where(Account.id == user.account_id))
    return result.scalar_one_or_none()

async def is_authorized_for_account(user: User, account_id: int, session: AsyncSession) -> bool:
    """
    Check if the user is authorized for the given account.
    """
    if user.account_id != account_id:
        logger.warning(f"User {user.id} attempted access to account {account_id} (actual: {user.account_id})")
        return False
    return True

async def require_support_lead(user: User, session: AsyncSession):
    """
    Dependency to require support_lead role.
    """
    if user.role != UserRole.support_lead:
        logger.warning(f"User {user.id} lacks support_lead role (role={user.role})")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Support Lead privileges required.",
        )

# --- Exports ---
__all__ = [
    "get_current_user",
    "get_user_account",
    "is_authorized_for_account",
    "require_support_lead",
]