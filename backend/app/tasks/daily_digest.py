import logging
from datetime import datetime
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.notification import NotificationIntegration
from app.services.digest_service import dispatch_daily_digest

logger = logging.getLogger("nexus.tasks.daily_digest")


async def run_daily_digest_dispatch():
    """
    Scheduled background task to send morning Slack/Teams digests to enabled integrations.
    """
    logger.info("[Background Task] Running daily digest dispatch worker...")
    db: Session = SessionLocal()
    dispatched_count = 0

    try:
        active_integrations = db.query(NotificationIntegration).filter(
            NotificationIntegration.is_enabled == True
        ).all()

        for integ in active_integrations:
            try:
                res = await dispatch_daily_digest(db, integ.id, integ.organization_id)
                if res.get("status") in ["delivered", "success"]:
                    dispatched_count += 1
            except Exception as e:
                logger.error(f"Failed to dispatch digest for integration {integ.id}: {e}")

        logger.info(f"[Background Task] Daily digest job completed: {dispatched_count} channels notified.")
        return {"status": "ok", "dispatched_count": dispatched_count}
    finally:
        db.close()
