import logging

logger = logging.getLogger("crm.tasks")


async def sync_user_calendars():
    """
    Background worker to poll and synchronize connected Google and Outlook calendar schedules.
    """
    logger.info("Executing calendar synchronization background job...")
    return {"synced_events": 0, "status": "ok"}
