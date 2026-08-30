from app.services.auth_service import (
    verify_password,
    get_password_hash,
    create_access_token,
    get_user_by_email,
    authenticate_user,
    create_user,
    get_current_user,
    get_current_admin
)
from app.services.prospect_service import (
    get_prospects,
    get_prospect_by_id,
    create_prospect,
    update_prospect,
    delete_prospect,
    get_pipeline_metrics
)
from app.services.activity_service import (
    get_activities_for_prospect,
    get_activities,
    get_activity_by_id,
    create_activity,
    update_activity,
    delete_activity,
    get_reminders_for_user,
    create_reminder,
    update_reminder
)
from app.services.call_service import (
    get_calls_for_prospect,
    get_call_by_id,
    create_call,
    update_call,
    apply_ai_analysis_to_call
)
from app.services.calendar_service import (
    get_upcoming_meetings,
    schedule_meeting
)
from app.services.email_service import (
    send_email_to_prospect,
    get_email_templates
)

__all__ = [
    "verify_password",
    "get_password_hash",
    "create_access_token",
    "get_user_by_email",
    "authenticate_user",
    "create_user",
    "get_current_user",
    "get_current_admin",
    "get_prospects",
    "get_prospect_by_id",
    "create_prospect",
    "update_prospect",
    "delete_prospect",
    "get_pipeline_metrics",
    "get_activities_for_prospect",
    "get_activities",
    "get_activity_by_id",
    "create_activity",
    "update_activity",
    "delete_activity",
    "get_reminders_for_user",
    "create_reminder",
    "update_reminder",
    "get_calls_for_prospect",
    "get_call_by_id",
    "create_call",
    "update_call",
    "apply_ai_analysis_to_call",
    "get_upcoming_meetings",
    "schedule_meeting",
    "send_email_to_prospect",
    "get_email_templates"
]
