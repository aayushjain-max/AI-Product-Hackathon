import json
import logging
from typing import Dict, Any, List, Optional
from datetime import datetime
from sqlalchemy.orm import Session

from app.models.notification import NotificationIntegration, DailyDigest, NotificationPlatform
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.user import User
from app.integrations.digest.slack import slack_digest_dispatcher
from app.integrations.digest.teams import teams_digest_dispatcher

logger = logging.getLogger("nexus.digest_service")


def get_top_follow_ups_for_user(
    db: Session,
    user_id: int,
    organization_id: int,
    top_n: int = 5
) -> List[Dict[str, Any]]:
    """
    Fetches the highest-priority follow-up accounts for a specific representative or team,
    prioritizing critical/high priority leads and stale accounts.
    """
    prospects = db.query(Prospect).filter(
        Prospect.organization_id == organization_id,
        Prospect.stage.notin_([PipelineStage.CLOSED_WON, PipelineStage.CLOSED_LOST])
    )
    
    # Filter by user if assigned, otherwise all in org
    user_prospects = prospects.filter(Prospect.owner_id == user_id).all()
    if not user_prospects:
        user_prospects = prospects.all()

    # Sort key: Stale first, then Priority (critical > high > medium > low), then Score desc
    prio_map = {PriorityLevel.CRITICAL: 4, PriorityLevel.HIGH: 3, PriorityLevel.MEDIUM: 2, PriorityLevel.LOW: 1}
    sorted_prospects = sorted(
        user_prospects,
        key=lambda p: (
            1 if p.is_stale else 0,
            prio_map.get(p.priority, 1),
            p.score
        ),
        reverse=True
    )

    results = []
    for p in sorted_prospects[:top_n]:
        results.append({
            "id": p.id,
            "company": p.company,
            "first_name": p.first_name,
            "last_name": p.last_name,
            "stage": p.stage.value,
            "deal_value": p.deal_value,
            "score": p.score,
            "priority": p.priority.value,
            "is_stale": p.is_stale,
            "stale_reason": p.stale_reason,
            "stale_severity": p.stale_severity,
            "next_action": p.next_action or p.next_action_recommendation
        })

    return results


async def dispatch_daily_digest(
    db: Session,
    integration_id: int,
    organization_id: int
) -> Dict[str, Any]:
    """
    Dispatches a daily digest for a configured integration.
    """
    integration = db.query(NotificationIntegration).filter(
        NotificationIntegration.id == integration_id,
        NotificationIntegration.organization_id == organization_id,
        NotificationIntegration.is_enabled == True
    ).first()

    if not integration:
        return {"status": "error", "message": "Notification integration not found or disabled."}

    user = db.query(User).filter(User.id == integration.user_id).first() if integration.user_id else None
    rep_name = user.full_name if user else "Sales Team"

    top_prospects = get_top_follow_ups_for_user(
        db,
        user_id=integration.user_id or 1,
        organization_id=organization_id,
        top_n=integration.top_n_prospects
    )

    if integration.platform == NotificationPlatform.SLACK:
        res = await slack_digest_dispatcher.send_digest(
            webhook_url=integration.webhook_url,
            rep_name=rep_name,
            prospects=top_prospects
        )
    elif integration.platform == NotificationPlatform.TEAMS:
        res = await teams_digest_dispatcher.send_digest(
            webhook_url=integration.webhook_url,
            rep_name=rep_name,
            prospects=top_prospects
        )
    else:
        res = {"status": "error", "message": "Unsupported notification platform."}

    # Record digest history
    digest_record = DailyDigest(
        organization_id=organization_id,
        integration_id=integration.id,
        platform=integration.platform,
        digest_date=datetime.utcnow().strftime("%Y-%m-%d"),
        prospects_count=len(top_prospects),
        content_payload=json.dumps(top_prospects),
        delivery_status=res.get("status", "delivered"),
        error_message=res.get("message") if res.get("status") == "error" else None,
        sent_at=datetime.utcnow()
    )
    db.add(digest_record)
    db.commit()

    return res
