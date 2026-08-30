from typing import Optional, List
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.notification import NotificationIntegration, DailyDigest, NotificationPlatform
from app.services.auth_service import get_current_user
from app.services.digest_service import dispatch_daily_digest

router = APIRouter(prefix="/digest", tags=["Daily Digest & Notifications"])


class ConfigureDigestRequest(BaseModel):
    platform: str  # "slack" or "teams"
    webhook_url: str
    channel_name: Optional[str] = "#sales-leads"
    is_enabled: bool = True
    digest_time: str = "08:30"
    top_n_prospects: int = 5


@router.get("/settings")
def get_digest_settings(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieves Slack and Microsoft Teams digest settings for the user's team.
    """
    integrations = db.query(NotificationIntegration).filter(
        NotificationIntegration.organization_id == current_user.organization_id
    ).all()

    return [
        {
            "id": i.id,
            "platform": i.platform.value,
            "webhook_url": i.webhook_url[:30] + "..." if len(i.webhook_url) > 30 else i.webhook_url,
            "full_webhook_url": i.webhook_url,
            "channel_name": i.channel_name,
            "is_enabled": i.is_enabled,
            "digest_time": i.digest_time,
            "top_n_prospects": i.top_n_prospects,
            "created_at": i.created_at.isoformat()
        }
        for i in integrations
    ]


@router.post("/configure")
def configure_digest(
    payload: ConfigureDigestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Saves or updates Slack/Teams webhook configuration.
    """
    try:
        platform_enum = NotificationPlatform(payload.platform.lower())
    except (ValueError, AttributeError):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported notification platform '{payload.platform}'. Supported platforms: slack, teams"
        )
    integration = db.query(NotificationIntegration).filter(
        NotificationIntegration.organization_id == current_user.organization_id,
        NotificationIntegration.platform == platform_enum
    ).first()

    if not integration:
        integration = NotificationIntegration(
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            platform=platform_enum,
            webhook_url=payload.webhook_url,
            channel_name=payload.channel_name,
            is_enabled=payload.is_enabled,
            digest_time=payload.digest_time,
            top_n_prospects=payload.top_n_prospects
        )
        db.add(integration)
    else:
        integration.webhook_url = payload.webhook_url
        integration.channel_name = payload.channel_name
        integration.is_enabled = payload.is_enabled
        integration.digest_time = payload.digest_time
        integration.top_n_prospects = payload.top_n_prospects

    db.commit()
    db.refresh(integration)

    return {
        "status": "success",
        "id": integration.id,
        "platform": integration.platform.value,
        "message": f"{integration.platform.value.title()} daily digest configuration saved."
    }


@router.post("/trigger-test/{integration_id}")
async def trigger_test_digest(
    integration_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Dispatches a test daily digest to the configured Slack/Teams channel immediately.
    """
    result = await dispatch_daily_digest(db, integration_id, current_user.organization_id)
    return result


@router.get("/history")
def get_digest_history(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns recent digest delivery records.
    """
    digests = db.query(DailyDigest).filter(
        DailyDigest.organization_id == current_user.organization_id
    ).order_by(DailyDigest.sent_at.desc()).limit(15).all()

    return [
        {
            "id": d.id,
            "platform": d.platform.value,
            "digest_date": d.digest_date,
            "prospects_count": d.prospects_count,
            "delivery_status": d.delivery_status,
            "error_message": d.error_message,
            "sent_at": d.sent_at.isoformat()
        }
        for d in digests
    ]
