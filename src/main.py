import logging
from typing import List, Optional

from fastapi import (
    FastAPI,
    Request,
    Depends,
    HTTPException,
    status,
    Form,
    Response,
)
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.middleware.sessions import SessionMiddleware

from src.config import get_settings, Settings
from src.models import (
    async_engine,
    get_async_session,
    User,
    Account,
    Review,
    Alert,
    AlertConfig,
    Base,
)
from src.schemas import (
    AlertOut,
    AlertConfigUpdate,
    AlertConfigOut,
    ReviewIn,
)
from src.services.auth import (
    get_current_user,
    require_support_lead,
    get_user_account,
    is_authorized_for_account,
)
from src.services.sentiment import detect_negative_sentiment_spike
from src.services.alerts import (
    generate_alert_if_spike,
    get_alerts_for_account,
    get_alert_config_for_account,
    update_alert_config_for_account,
)
import sentry_sdk

# Initialize logging
logger = logging.getLogger("sentiment_spike_alert")
logging.basicConfig(level=logging.INFO)

# Optionally initialize Sentry for error logging
settings = get_settings()
if settings.SENTRY_DSN:
    sentry_sdk.init(dsn=settings.SENTRY_DSN, traces_sample_rate=1.0)

app = FastAPI(
    title="Sentiment Spike Alert System",
    description="Detects and alerts Support Leads when negative sentiment spikes are detected in customer reviews.",
    version="1.0.0",
)

# Session middleware for authentication (cookie-based)
app.add_middleware(SessionMiddleware, secret_key=settings.SESSION_SECRET)

# Mount static files if needed (e.g., CSS, JS)
app.mount("/static", StaticFiles(directory="src/static"), name="static")

# Jinja2 templates
templates = Jinja2Templates(directory="src/templates")


@app.on_event("startup")
async def on_startup():
    # Create tables if they do not exist (for dev/demo purposes)
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables ensured.")


@app.get("/", response_class=HTMLResponse)
async def dashboard(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Render the main dashboard for the current user's account.
    """
    account = await get_user_account(user, session)
    if not account:
        raise HTTPException(status_code=403, detail="Account not found or unauthorized.")

    # Fetch recent alerts for the dashboard
    alerts = await get_alerts_for_account(session, account_id=account.id, limit=10)
    alert_config = await get_alert_config_for_account(session, account_id=account.id)

    return templates.TemplateResponse(
        "dashboard.html",
        {
            "request": request,
            "user": user,
            "account": account,
            "alerts": alerts,
            "alert_config": alert_config,
        },
    )


@app.get("/alerts/history", response_class=HTMLResponse)
async def alert_history_partial(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    HTMX partial for alert history section (accessible, per-account).
    """
    account = await get_user_account(user, session)
    if not account:
        raise HTTPException(status_code=403, detail="Account not found or unauthorized.")

    alerts = await get_alerts_for_account(session, account_id=account.id, limit=50)
    return templates.TemplateResponse(
        "alert_history.html",
        {
            "request": request,
            "alerts": alerts,
            "account": account,
        },
    )


@app.post("/reviews/", response_model=Optional[AlertOut])
async def submit_review(
    review: ReviewIn,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Endpoint for ingesting a new customer review.
    Triggers sentiment spike detection and alert generation if needed.
    """
    account_id = review.account_id
    if not await is_authorized_for_account(user, account_id, session):
        raise HTTPException(status_code=403, detail="Unauthorized for this account.")

    try:
        # Store the review
        new_review = Review(
            account_id=account_id,
            user_id=user.id,
            content=review.content,
            created_at=review.created_at,
            sentiment_score=review.sentiment_score,
        )
        session.add(new_review)
        await session.commit()
        await session.refresh(new_review)

        # Run spike detection and generate alert if needed
        alert = await generate_alert_if_spike(session, account_id)
        if alert:
            logger.info(
                f"Alert generated for account {account_id}: {alert.severity} at {alert.created_at}"
            )
            return AlertOut.from_orm(alert)
        return None
    except Exception as e:
        logger.error(f"Failed to process review or generate alert: {e}", exc_info=True)
        sentry_sdk.capture_exception(e)
        raise HTTPException(
            status_code=500,
            detail="Failed to process review or generate alert. Please try again later.",
        )


@app.get("/alerts/", response_model=List[AlertOut])
async def list_alerts(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
    limit: int = 50,
):
    """
    List recent alerts for the current user's account.
    """
    account = await get_user_account(user, session)
    if not account:
        raise HTTPException(status_code=403, detail="Account not found or unauthorized.")

    alerts = await get_alerts_for_account(session, account_id=account.id, limit=limit)
    return [AlertOut.from_orm(a) for a in alerts]


@app.get("/alerts/config", response_model=AlertConfigOut)
async def get_alert_config(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Get the alert configuration for the current user's account.
    """
    account = await get_user_account(user, session)
    if not account:
        raise HTTPException(status_code=403, detail="Account not found or unauthorized.")

    config = await get_alert_config_for_account(session, account_id=account.id)
    if not config:
        raise HTTPException(status_code=404, detail="Alert configuration not found.")
    return AlertConfigOut.from_orm(config)


@app.post("/alerts/config", response_model=AlertConfigOut)
async def update_alert_config(
    config_update: AlertConfigUpdate,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Update the alert configuration for the current user's account.
    Only Support Leads can update configuration.
    """
    await require_support_lead(user, session)
    account = await get_user_account(user, session)
    if not account:
        raise HTTPException(status_code=403, detail="Account not found or unauthorized.")

    try:
        config = await update_alert_config_for_account(
            session, account_id=account.id, config_update=config_update
        )
        logger.info(
            f"Alert config updated for account {account.id} by user {user.id}: {config_update}"
        )
        return AlertConfigOut.from_orm(config)
    except ValueError as ve:
        logger.warning(f"Misconfiguration attempt: {ve}")
        raise HTTPException(
            status_code=400,
            detail=f"Invalid configuration: {ve}. Please follow the guidance.",
        )
    except Exception as e:
        logger.error(f"Failed to update alert config: {e}", exc_info=True)
        sentry_sdk.capture_exception(e)
        raise HTTPException(
            status_code=500,
            detail="Failed to update alert configuration. Please try again later.",
        )


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    """
    Custom handler to log and surface actionable messages for HTTP errors.
    """
    logger.warning(f"HTTPException: {exc.detail} (status {exc.status_code})")
    if request.headers.get("hx-request"):
        # HTMX partial error response
        return HTMLResponse(
            f"<div role='alert' tabindex='-1' class='alert alert-danger'>{exc.detail}</div>",
            status_code=exc.status_code,
        )
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """
    Global error handler for unhandled exceptions.
    """
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    sentry_sdk.capture_exception(exc)
    if request.headers.get("hx-request"):
        return HTMLResponse(
            "<div role='alert' tabindex='-1' class='alert alert-danger'>"
            "An unexpected error occurred. Please try again or contact support."
            "</div>",
            status_code=500,
        )
    return JSONResponse(
        status_code=500,
        content={
            "detail": "An unexpected error occurred. Please try again or contact support."
        },
    )


# Export FastAPI app
__all__ = ["app"]