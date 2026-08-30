import logging
import asyncio

logger = logging.getLogger("nexus.scheduler")

try:
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.interval import IntervalTrigger
    scheduler = BackgroundScheduler(daemon=True)
    HAS_APSCHEDULER = True
except ImportError:
    scheduler = None
    HAS_APSCHEDULER = False
    logger.warning("[APScheduler] apscheduler not installed; background cron jobs disabled.")


def _sync_email_wrapper():
    """Wrapper to run async email sync inside APScheduler thread."""
    try:
        from app.tasks.sync_email import sync_inbound_emails
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(sync_inbound_emails())
        loop.close()
    except Exception as e:
        logger.error(f"[Scheduler] Email sync job failed: {e}")


def _daily_digest_wrapper():
    """Wrapper to run async daily digest dispatch inside APScheduler thread."""
    try:
        from app.tasks.daily_digest import run_daily_digest_dispatch
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(run_daily_digest_dispatch())
        loop.close()
    except Exception as e:
        logger.error(f"[Scheduler] Daily digest dispatch job failed: {e}")


def start_scheduler():
    """
    Initializes and starts background scheduled workers:
    - Daily Lead Scoring & Pipeline Maintenance (every 24h)
    - Periodic Email Ingestion & Correlation (every 15 mins)
    - Morning Slack / Teams Daily Digest (every 24h)
    """
    if not HAS_APSCHEDULER or not scheduler:
        logger.info("[APScheduler] Background scheduler bypassed (apscheduler library not present).")
        return

    if not scheduler.running:
        try:
            from app.tasks.daily_update import run_daily_crm_maintenance
            # 1. Daily Maintenance
            scheduler.add_job(
                run_daily_crm_maintenance,
                trigger=IntervalTrigger(hours=24),
                id="daily_crm_maintenance_job",
                name="Daily CRM Lead Scoring & Pipeline Maintenance",
                replace_existing=True
            )

            # 2. Periodic Email Synchronization (every 15 min)
            scheduler.add_job(
                _sync_email_wrapper,
                trigger=IntervalTrigger(minutes=15),
                id="periodic_email_sync_job",
                name="Periodic Email Ingestion & Thread Correlation",
                replace_existing=True
            )

            # 3. Daily Digest Dispatch
            scheduler.add_job(
                _daily_digest_wrapper,
                trigger=IntervalTrigger(hours=24),
                id="daily_digest_dispatch_job",
                name="Morning Slack & Teams Daily Digest Dispatch",
                replace_existing=True
            )

            scheduler.start()
            logger.info("[APScheduler] Background scheduler started with all automation jobs.")
        except Exception as e:
            logger.error(f"[APScheduler] Failed to start background scheduler: {e}", exc_info=True)


def shutdown_scheduler():
    """
    Gracefully shuts down the background scheduler when FastAPI stops.
    """
    if HAS_APSCHEDULER and scheduler and scheduler.running:
        try:
            scheduler.shutdown(wait=False)
            logger.info("[APScheduler] Background scheduler shutdown.")
        except Exception as e:
            logger.error(f"[APScheduler] Error shutting down scheduler: {e}")
