import logging
import time
from datetime import datetime
from typing import Dict, Any, List
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.activity import Activity
from app.models.call import Call
from app.models.reminder import Reminder
from app.models.email_sync import EmailThread
from app.models.organization import Organization
from app.ai.priority import calculate_lead_score_heuristics
from app.ai.next_action import suggest_next_action_heuristics
from app.ai.stale_engine import evaluate_stale_triggers

logger = logging.getLogger("nexus.daily_automation")

MAINTENANCE_RUN_HISTORY: List[Dict[str, Any]] = []


def run_daily_crm_maintenance() -> Dict[str, Any]:
    """
    Daily maintenance job executed by APScheduler:
    - Recalculates lead scores & priorities
    - Identifies stale prospects via deterministic event triggers (proposal, email, meeting, overdue)
    - Flags overdue follow-up milestones & reminders
    - Updates proactive next-action recommendations
    - Records structured maintenance run log
    """
    start_time = time.time()
    run_timestamp = datetime.utcnow().isoformat()
    logger.info(f"[APScheduler] Starting daily CRM maintenance job at {run_timestamp}")

    db: Session = SessionLocal()
    updated_prospects = 0
    stale_prospects = 0
    overdue_actions = 0
    overdue_reminders = 0

    try:
        now = datetime.utcnow()
        prospects = db.query(Prospect).all()

        for p in prospects:
            call_count = db.query(Call).filter(Call.prospect_id == p.id).count()
            act_count = db.query(Activity).filter(Activity.prospect_id == p.id).count()
            activities = db.query(Activity).filter(Activity.prospect_id == p.id).all()
            threads = db.query(EmailThread).filter(EmailThread.prospect_id == p.id).all()

            # 1. Recalculate lead score and priority
            prio_res = calculate_lead_score_heuristics(p, call_count, act_count)
            p.score = prio_res.score
            p.priority = prio_res.priority

            # 2. Check for stale accounts via deterministic event engine
            is_stale, code, reason, severity, evidence, action = evaluate_stale_triggers(p, activities, threads)
            p.is_stale = is_stale
            if is_stale:
                stale_prospects += 1
                p.stale_reason_code = code
                p.stale_reason = reason
                p.stale_severity = severity

            # 3. Check for overdue next actions
            if p.next_action_due and not p.next_action_completed:
                if p.next_action_due < now:
                    overdue_actions += 1

            # 4. Refresh next action recommendation if missing
            if not p.next_action:
                next_act = suggest_next_action_heuristics(p)
                p.next_action_recommendation = next_act.action_title
                p.next_action = next_act.action_title
                p.next_action_source = "ai"
                p.next_action_priority = next_act.urgency

            updated_prospects += 1

        # 5. Check overdue pending reminders
        reminders = db.query(Reminder).filter(Reminder.is_completed == False).all()
        for r in reminders:
            if r.remind_at < now:
                overdue_reminders += 1

        db.commit()
        duration_ms = round((time.time() - start_time) * 1000, 2)
        
        result = {
            "status": "success",
            "executed_at": run_timestamp,
            "duration_ms": duration_ms,
            "total_prospects_updated": updated_prospects,
            "stale_prospects_detected": stale_prospects,
            "overdue_actions_detected": overdue_actions,
            "overdue_reminders_detected": overdue_reminders,
            "error": None
        }
        logger.info(f"[APScheduler SUCCESS] Daily CRM maintenance finished in {duration_ms}ms: {result}")
        MAINTENANCE_RUN_HISTORY.insert(0, result)
        if len(MAINTENANCE_RUN_HISTORY) > 20:
            MAINTENANCE_RUN_HISTORY.pop()
        return result

    except Exception as e:
        logger.error(f"[APScheduler ERROR] Daily CRM maintenance failed: {e}", exc_info=True)
        duration_ms = round((time.time() - start_time) * 1000, 2)
        err_result = {
            "status": "failed",
            "executed_at": run_timestamp,
            "duration_ms": duration_ms,
            "total_prospects_updated": updated_prospects,
            "stale_prospects_detected": stale_prospects,
            "overdue_actions_detected": overdue_actions,
            "overdue_reminders_detected": overdue_reminders,
            "error": str(e)
        }
        MAINTENANCE_RUN_HISTORY.insert(0, err_result)
        return err_result
    finally:
        db.close()
