import logging
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.organization import Organization
from app.services.stale_service import evaluate_all_stale_leads_for_org

logger = logging.getLogger("nexus.tasks.stale_leads")


async def run_stale_leads_check():
    """
    Background worker to evaluate deterministic stale triggers and update lead health across all orgs.
    """
    logger.info("[Background Task] Running stale lead trigger evaluations...")
    db: Session = SessionLocal()
    total_stale = 0

    try:
        orgs = db.query(Organization).all()
        for org in orgs:
            try:
                res = await evaluate_all_stale_leads_for_org(db, org.id)
                total_stale += res.get("stale_leads_count", 0)
            except Exception as e:
                logger.error(f"Error evaluating stale leads for org {org.id}: {e}")

        logger.info(f"[Background Task] Stale lead check finished: {total_stale} stale accounts detected.")
        return {"status": "ok", "total_stale_detected": total_stale}
    finally:
        db.close()
