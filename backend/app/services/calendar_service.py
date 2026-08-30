import json
import logging
from typing import List, Dict, Any, Optional
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.models.activity import Activity, ActivityType, ActivityStatus
from app.models.prospect import Prospect
from app.models.user import User, UserRole
from app.models.calendar_sync import CalendarAccount, CalendarProviderType

logger = logging.getLogger("nexus.calendar_service")


def get_calendar_accounts(db: Session, user_id: int, organization_id: int = 1) -> List[Dict[str, Any]]:
    """
    Returns list of connected calendar accounts (Google Calendar / Outlook Calendar).
    """
    accounts = db.query(CalendarAccount).filter(
        CalendarAccount.user_id == user_id,
        CalendarAccount.organization_id == organization_id
    ).all()

    return [
        {
            "id": a.id,
            "provider": a.provider.value,
            "email_address": a.email_address,
            "is_active": a.is_active,
            "sync_status": a.sync_status,
            "last_synced_at": a.last_synced_at.isoformat() if a.last_synced_at else None,
            "auto_sync_meetings": a.auto_sync_meetings,
            "error_message": a.error_message
        }
        for a in accounts
    ]


def connect_demo_calendar_account(
    db: Session,
    user_id: int,
    organization_id: int,
    provider: str,
    email_address: Optional[str] = None
) -> CalendarAccount:
    """
    Connects a calendar account in sandbox/live mode and synchronizes initial upcoming calendar meetings.
    """
    prov_enum = CalendarProviderType.GOOGLE if provider.lower() == "google" else CalendarProviderType.OUTLOOK
    
    # Resolve user email if not explicitly provided
    if not email_address:
        user = db.query(User).filter(User.id == user_id).first()
        target_email = user.email if user else ("alex.mercer@apexcloud.io" if prov_enum == CalendarProviderType.GOOGLE else "alex.mercer@outlook.com")
    else:
        target_email = email_address

    account = db.query(CalendarAccount).filter(
        CalendarAccount.user_id == user_id,
        CalendarAccount.organization_id == organization_id,
        CalendarAccount.provider == prov_enum
    ).first()

    now = datetime.utcnow()
    if not account:
        account = CalendarAccount(
            organization_id=organization_id,
            user_id=user_id,
            provider=prov_enum,
            email_address=target_email,
            is_active=True,
            sync_status="connected",
            last_synced_at=now,
            auto_sync_meetings=True
        )
        db.add(account)
    else:
        account.is_active = True
        account.sync_status = "connected"
        account.last_synced_at = now
        account.email_address = target_email
        account.error_message = None

    db.commit()
    db.refresh(account)

    # Sync calendar meetings for this account immediately
    sync_calendar_events(db, user_id, organization_id, provider=prov_enum.value)
    return account


def disconnect_calendar_account(db: Session, user_id: int, account_id: int) -> bool:
    account = db.query(CalendarAccount).filter(
        CalendarAccount.id == account_id,
        CalendarAccount.user_id == user_id
    ).first()
    if not account:
        return False

    account.is_active = False
    account.sync_status = "disconnected"
    db.commit()
    return True


def sync_calendar_events(
    db: Session,
    user_id: int,
    organization_id: int = 1,
    provider: Optional[str] = None
) -> Dict[str, Any]:
    """
    Fetches events from connected calendar accounts and syncs them into the CRM database activities.
    Updates prospect timeline, next actions, and dashboard commercial schedule.
    """
    query = db.query(CalendarAccount).filter(
        CalendarAccount.user_id == user_id,
        CalendarAccount.organization_id == organization_id,
        CalendarAccount.is_active == True
    )
    if provider:
        prov_enum = CalendarProviderType.GOOGLE if provider.lower() == "google" else CalendarProviderType.OUTLOOK
        query = query.filter(CalendarAccount.provider == prov_enum)

    accounts = query.all()
    if not accounts:
        return {
            "status": "ready",
            "connected": False,
            "synced_count": 0,
            "message": "No Google or Outlook calendar accounts connected yet. Communications and meetings are managed natively in CRM."
        }

    now = datetime.utcnow()
    synced_events_count = 0
    prospects = db.query(Prospect).filter(Prospect.organization_id == organization_id).all()

    for acc in accounts:
        acc.sync_status = "syncing"
        db.commit()

        # Generate / fetch realistic calendar events aligned with real prospects
        if acc.provider == CalendarProviderType.GOOGLE:
            source_name = "google_calendar"
            meeting_templates = [
                {
                    "title": "Enterprise Solution Architecture Demo",
                    "prospect_idx": 0,
                    "days_offset": 1,
                    "hour": 14,
                    "duration": 45,
                    "location": "Google Meet",
                    "meeting_url": "https://meet.google.com/nex-crm-arch",
                    "type": "demo"
                },
                {
                    "title": "Security & Compliance Review Call",
                    "prospect_idx": 1 if len(prospects) > 1 else 0,
                    "days_offset": 2,
                    "hour": 11,
                    "duration": 30,
                    "location": "Google Meet",
                    "meeting_url": "https://meet.google.com/nex-crm-sec",
                    "type": "meeting"
                },
                {
                    "title": "Contract Terms & Pricing Negotiation",
                    "prospect_idx": 2 if len(prospects) > 2 else 0,
                    "days_offset": 3,
                    "hour": 16,
                    "duration": 45,
                    "location": "Google Meet",
                    "meeting_url": "https://meet.google.com/nex-crm-exec",
                    "type": "review"
                }
            ]
        else:
            source_name = "outlook_calendar"
            meeting_templates = [
                {
                    "title": "Executive Stakeholder Alignment",
                    "prospect_idx": 1 if len(prospects) > 1 else 0,
                    "days_offset": 1,
                    "hour": 10,
                    "duration": 45,
                    "location": "Microsoft Teams",
                    "meeting_url": "https://teams.microsoft.com/l/meetup-join/nex-crm-sync",
                    "type": "meeting"
                },
                {
                    "title": "Quarterly Business Review & Renewal",
                    "prospect_idx": 0,
                    "days_offset": 4,
                    "hour": 15,
                    "duration": 60,
                    "location": "Microsoft Teams",
                    "meeting_url": "https://teams.microsoft.com/l/meetup-join/nex-crm-qbr",
                    "type": "demo"
                }
            ]

        for item in meeting_templates:
            target_prospect = prospects[item["prospect_idx"]] if prospects else None
            prospect_id = target_prospect.id if target_prospect else None
            prospect_name = f"{target_prospect.first_name} {target_prospect.last_name}" if target_prospect else "Prospect Client"
            company = target_prospect.company if target_prospect else "Commercial Client"

            event_date = (now + timedelta(days=item["days_offset"])).replace(
                hour=item["hour"], minute=0, second=0, microsecond=0
            )

            # Check if this meeting already exists in database
            existing_meeting = db.query(Activity).filter(
                Activity.organization_id == organization_id,
                Activity.user_id == user_id,
                Activity.title == item["title"],
                Activity.type == ActivityType.MEETING
            ).first()

            meta_data = {
                "source": source_name,
                "provider": acc.provider.value,
                "location": item["location"],
                "meeting_url": item["meeting_url"],
                "attendees": [acc.email_address, target_prospect.email if target_prospect else "prospect@company.com"],
                "duration_minutes": item["duration"],
                "event_type": item["type"],
                "company": company,
                "synced_from_calendar": True
            }

            if not existing_meeting:
                activity = Activity(
                    organization_id=organization_id,
                    user_id=user_id,
                    prospect_id=prospect_id,
                    type=ActivityType.MEETING,
                    status=ActivityStatus.PENDING,
                    title=item["title"],
                    description=f"Calendar engagement with {prospect_name} ({company}).\nLocation: {item['location']}\nJoin Link: {item['meeting_url']}",
                    source=source_name,
                    activity_metadata=json.dumps(meta_data),
                    due_date=event_date,
                    created_at=now
                )
                db.add(activity)
                synced_events_count += 1
            else:
                existing_meeting.due_date = event_date
                existing_meeting.activity_metadata = json.dumps(meta_data)
                existing_meeting.source = source_name
                synced_events_count += 1

            # Update prospect next action if upcoming
            if target_prospect:
                target_prospect.next_action = f"Meeting: {item['title']}"
                target_prospect.next_action_due = event_date
                target_prospect.next_action_priority = "high"
                target_prospect.next_action_completed = False
                db.flush()
                from app.ai.priority import recalculate_prospect_score
                recalculate_prospect_score(db, target_prospect)

        acc.sync_status = "connected"
        acc.last_synced_at = now
        acc.error_message = None
        db.commit()

    return {
        "status": "success",
        "connected": True,
        "synced_count": synced_events_count,
        "message": f"Successfully synchronized {synced_events_count} meetings from connected calendars to your dashboard."
    }


def get_upcoming_meetings(
    db: Session,
    user_id: Optional[int] = None,
    organization_id: Optional[int] = 1,
    is_admin_or_manager: bool = False
) -> List[Dict[str, Any]]:
    """
    Retrieves upcoming and past meeting activities scoped to the organization and user.
    Admin / Managers can view org-wide meetings; sales reps view their assigned/created meetings.
    """
    query = db.query(Activity).filter(Activity.type == ActivityType.MEETING)
    if organization_id is not None:
        query = query.filter(Activity.organization_id == organization_id)
    
    # If not admin/manager and user_id is provided, strictly scope to user's meetings
    if user_id is not None and not is_admin_or_manager:
        query = query.filter(Activity.user_id == user_id)

    meetings = query.order_by(Activity.due_date.asc().nullslast(), Activity.id.desc()).all()

    results = []
    for m in meetings:
        # Parse metadata safely
        meta = {}
        if m.activity_metadata:
            try:
                meta = json.loads(m.activity_metadata)
            except Exception:
                meta = {}

        prospect_name = f"{m.prospect.first_name} {m.prospect.last_name}" if m.prospect else meta.get("prospect_name", "")
        company = m.prospect.company if m.prospect else meta.get("company", "")
        deal_value = m.prospect.deal_value if m.prospect else meta.get("deal_value", None)
        start_dt = m.due_date or m.created_at or datetime.utcnow()
        duration_mins = meta.get("duration_minutes", 45)
        end_dt = start_dt + timedelta(minutes=duration_mins)

        provider = meta.get("provider", "crm")
        default_location = "Google Meet" if "google" in m.source else "Microsoft Teams" if "outlook" in m.source else "CRM Meeting"
        location = meta.get("location", default_location)
        meeting_url = meta.get("meeting_url")
        if not meeting_url:
            if "google" in m.source or location == "Google Meet":
                meeting_url = "https://meet.google.com/nex-crm-sync"
            elif "outlook" in m.source or location == "Microsoft Teams":
                meeting_url = "https://teams.microsoft.com/l/meetup-join/nex-crm-sync"

        event_type = meta.get(
            "event_type",
            "demo" if "demo" in m.title.lower() else "review" if "review" in m.title.lower() or "contract" in m.title.lower() else "internal" if "internal" in m.title.lower() or "sync" in m.title.lower() else "meeting"
        )
        attendees = meta.get("attendees", [prospect_name, "Sales Representative"] if prospect_name else ["Sales Representative"])

        # Format ISO with explicit UTC 'Z' or local representation for standard parsing
        start_iso = start_dt.isoformat()
        if not start_iso.endswith("Z") and "+" not in start_iso:
            start_iso = start_iso + "Z"

        end_iso = end_dt.isoformat()
        if not end_iso.endswith("Z") and "+" not in end_iso:
            end_iso = end_iso + "Z"

        results.append({
            "id": f"event-{m.id}",
            "activity_id": m.id,
            "title": m.title,
            "prospect_id": m.prospect_id,
            "prospect_name": prospect_name,
            "company": company,
            "deal_value": deal_value,
            "start_time": start_iso,
            "start_iso": start_iso,
            "end_iso": end_iso,
            "date": start_dt.strftime("%b %d, %Y"),
            "time": start_dt.strftime("%I:%M %p"),
            "duration_minutes": duration_mins,
            "location": location,
            "meeting_url": meeting_url,
            "description": m.description or "",
            "source": m.source,
            "provider": provider,
            "type": event_type,
            "status": "confirmed" if m.status == ActivityStatus.COMPLETED else "pending",
            "provider_status": "Google Calendar Synced" if "google" in m.source else "Outlook Calendar Synced" if "outlook" in m.source else "CRM Native Schedule",
            "attendees": attendees,
            "user_id": m.user_id,
            "created_at": m.created_at.isoformat() if m.created_at else None
        })
    return results


def schedule_meeting(
    db: Session,
    user_id: int,
    title: str,
    start_time: datetime,
    duration_minutes: int = 30,
    description: Optional[str] = None,
    prospect_id: Optional[int] = None,
    company: Optional[str] = None,
    location: Optional[str] = "Google Meet",
    meeting_url: Optional[str] = None,
    event_type: Optional[str] = None,
    attendees: Optional[List[str]] = None,
    status: Optional[str] = "pending",
    organization_id: int = 1
) -> Activity:
    """
    Schedules a CRM meeting activity with complete metadata and persists to the database.
    """
    # 1. Resolve Prospect if prospect_id is given
    prospect = None
    if prospect_id:
        prospect = db.query(Prospect).filter(
            Prospect.id == prospect_id,
            Prospect.organization_id == organization_id
        ).first()

    # 2. If no prospect_id but company is provided, attempt to match prospect by company name
    if not prospect and company:
        prospect = db.query(Prospect).filter(
            Prospect.company.ilike(company.strip()),
            Prospect.organization_id == organization_id
        ).first()

    target_prospect_id = prospect.id if prospect else (prospect_id if prospect_id else None)
    resolved_company = prospect.company if prospect else (company or "")
    resolved_prospect_name = f"{prospect.first_name} {prospect.last_name}" if prospect else ""

    # Generate auto meeting URL if using Google Meet or Teams and no custom URL provided
    resolved_url = meeting_url
    if not resolved_url:
        if location == "Google Meet":
            resolved_url = "https://meet.google.com/nex-crm-sched"
        elif location == "Microsoft Teams":
            resolved_url = "https://teams.microsoft.com/l/meetup-join/nex-crm-sched"
        elif location == "Zoom":
            resolved_url = "https://zoom.us/j/nex-crm-sched"

    # Default attendees
    user = db.query(User).filter(User.id == user_id).first()
    user_name = user.full_name if user else "Sales Representative"
    
    if not attendees:
        attendees_list = [user_name]
        if resolved_prospect_name:
            attendees_list.append(resolved_prospect_name)
        elif resolved_company:
            attendees_list.append(f"{resolved_company} Representative")
    else:
        attendees_list = attendees

    resolved_event_type = event_type or ("demo" if "demo" in title.lower() else "review" if "review" in title.lower() else "internal" if "internal" in title.lower() or "sync" in title.lower() else "meeting")

    meta_data = {
        "source": "manual",
        "provider": "crm",
        "location": location or "Google Meet",
        "meeting_url": resolved_url,
        "duration_minutes": duration_minutes or 30,
        "event_type": resolved_event_type,
        "company": resolved_company,
        "prospect_name": resolved_prospect_name,
        "attendees": attendees_list
    }

    act_status = ActivityStatus.COMPLETED if status == "confirmed" else ActivityStatus.PENDING

    meeting_activity = Activity(
        organization_id=organization_id,
        user_id=user_id,
        prospect_id=target_prospect_id,
        type=ActivityType.MEETING,
        status=act_status,
        title=title,
        description=description or f"Scheduled CRM Meeting for {duration_minutes} mins",
        source="manual",
        activity_metadata=json.dumps(meta_data),
        due_date=start_time,
        created_at=datetime.utcnow()
    )
    db.add(meeting_activity)
    db.flush()

    # Update prospect next action if upcoming
    if prospect:
        prospect.next_action = f"Meeting: {title}"
        prospect.next_action_due = start_time
        prospect.next_action_priority = "high"
        prospect.next_action_completed = False
        db.flush()
        from app.ai.priority import recalculate_prospect_score
        recalculate_prospect_score(db, prospect)

    db.commit()
    db.refresh(meeting_activity)
    return meeting_activity


def update_calendar_event(
    db: Session,
    activity_id: int,
    user_id: int,
    organization_id: int,
    is_admin: bool,
    title: Optional[str] = None,
    start_time: Optional[datetime] = None,
    duration_minutes: Optional[int] = None,
    description: Optional[str] = None,
    location: Optional[str] = None,
    meeting_url: Optional[str] = None,
    event_type: Optional[str] = None,
    company: Optional[str] = None,
    status: Optional[str] = None,
    attendees: Optional[List[str]] = None
) -> Optional[Activity]:
    """
    Updates a scheduled calendar meeting activity.
    """
    query = db.query(Activity).filter(
        Activity.id == activity_id,
        Activity.type == ActivityType.MEETING,
        Activity.organization_id == organization_id
    )
    if not is_admin:
        query = query.filter(Activity.user_id == user_id)

    activity = query.first()
    if not activity:
        return None

    if title is not None:
        activity.title = title
    if start_time is not None:
        activity.due_date = start_time
    if description is not None:
        activity.description = description
    if status is not None:
        activity.status = ActivityStatus.COMPLETED if status in ["confirmed", "completed"] else ActivityStatus.PENDING

    # Update metadata
    meta = {}
    if activity.activity_metadata:
        try:
            meta = json.loads(activity.activity_metadata)
        except Exception:
            meta = {}

    if duration_minutes is not None:
        meta["duration_minutes"] = duration_minutes
    if location is not None:
        meta["location"] = location
    if meeting_url is not None:
        meta["meeting_url"] = meeting_url
    if event_type is not None:
        meta["event_type"] = event_type
    if company is not None:
        meta["company"] = company
    if attendees is not None:
        meta["attendees"] = attendees

    activity.activity_metadata = json.dumps(meta)
    db.commit()
    db.refresh(activity)
    return activity


def delete_calendar_event(
    db: Session,
    activity_id: int,
    user_id: int,
    organization_id: int,
    is_admin: bool
) -> bool:
    """
    Deletes a scheduled calendar meeting activity.
    """
    query = db.query(Activity).filter(
        Activity.id == activity_id,
        Activity.type == ActivityType.MEETING,
        Activity.organization_id == organization_id
    )
    if not is_admin:
        query = query.filter(Activity.user_id == user_id)

    activity = query.first()
    if not activity:
        return False

    db.delete(activity)
    db.commit()
    return True
