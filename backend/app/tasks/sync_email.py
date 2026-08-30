import logging
from datetime import datetime
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.email_sync import EmailAccount
from app.services.email_service import sync_account_emails

logger = logging.getLogger("nexus.tasks.email_sync")


async def sync_inbound_emails():
    """
    Background worker to poll and correlate inbound email replies and threads with CRM prospects.
    """
    logger.info("[Background Task] Starting email synchronization worker...")
    db: Session = SessionLocal()
    synced_accounts = 0
    total_threads = 0

    try:
        active_accounts = db.query(EmailAccount).filter(EmailAccount.is_active == True).all()
        for account in active_accounts:
            try:
                res = await sync_account_emails(db, account)
                if res.get("status") == "success":
                    synced_accounts += 1
                    total_threads += res.get("synced_threads", 0)
            except Exception as e:
                logger.error(f"Error syncing account {account.id}: {e}")

        logger.info(f"[Background Task] Email sync completed: {synced_accounts} accounts, {total_threads} new threads.")
        return {"status": "ok", "synced_accounts": synced_accounts, "total_threads": total_threads}
    finally:
        db.close()
