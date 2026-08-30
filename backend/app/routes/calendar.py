import os
from typing import List, Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.services.auth_service import get_current_user
from app.services.calendar_service import (
    get_upcoming_meetings,
    schedule_meeting,
    update_calendar_event,
    delete_calendar_event,
    get_calendar_accounts,
    connect_demo_calendar_account,
    disconnect_calendar_account,
    sync_calendar_events
)
from app.integrations.calendar.google import google_calendar
from app.integrations.calendar.outlook import outlook_calendar

router = APIRouter(prefix="/calendar", tags=["Commercial Schedule & Calendar Integrations"])


class ScheduleMeetingRequest(BaseModel):
    prospect_id: Optional[int] = None
    title: str
    start_time: datetime
    duration_minutes: Optional[int] = 30
    description: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = "Google Meet"
    meeting_url: Optional[str] = None
    event_type: Optional[str] = None
    attendees: Optional[List[str]] = None
    status: Optional[str] = "pending"


class UpdateMeetingRequest(BaseModel):
    title: Optional[str] = None
    start_time: Optional[datetime] = None
    duration_minutes: Optional[int] = None
    description: Optional[str] = None
    company: Optional[str] = None
    location: Optional[str] = None
    meeting_url: Optional[str] = None
    event_type: Optional[str] = None
    attendees: Optional[List[str]] = None
    status: Optional[str] = None


class ConnectDemoCalendarRequest(BaseModel):
    provider: str  # "google" | "outlook"
    email_address: Optional[str] = None


@router.get("/accounts")
def list_calendar_accounts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lists connected Google / Outlook calendar accounts with synchronization status.
    """
    return get_calendar_accounts(db=db, user_id=current_user.id, organization_id=current_user.organization_id)


@router.post("/connect-demo")
def connect_demo_account(
    payload: ConnectDemoCalendarRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Instantly links a calendar account in sandbox/live mode and syncs initial calendar meetings.
    """
    target_email = payload.email_address or current_user.email
    account = connect_demo_calendar_account(
        db=db,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        provider=payload.provider,
        email_address=target_email
    )
    return {
        "status": "connected",
        "account_id": account.id,
        "provider": account.provider.value,
        "email_address": account.email_address,
        "message": f"Successfully connected {account.provider.value.title()} Calendar for {account.email_address} and synced events to your dashboard."
    }


@router.post("/disconnect/{account_id}")
def disconnect_account(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    success = disconnect_calendar_account(db=db, user_id=current_user.id, account_id=account_id)
    if not success:
        raise HTTPException(status_code=404, detail="Calendar account not found")
    return {"status": "disconnected", "account_id": account_id}


@router.get("/events")
def list_calendar_events(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Retrieves commercial schedule & meetings persisted in the database.
    """
    is_admin_or_mgr = current_user.role in [UserRole.ADMIN, UserRole.MANAGER]
    return get_upcoming_meetings(
        db=db,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        is_admin_or_manager=is_admin_or_mgr
    )


@router.post("/schedule", status_code=status.HTTP_201_CREATED)
def book_meeting(
    payload: ScheduleMeetingRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Creates and persists a new commercial calendar meeting into the CRM database.
    """
    activity = schedule_meeting(
        db=db,
        user_id=current_user.id,
        title=payload.title,
        start_time=payload.start_time,
        duration_minutes=payload.duration_minutes or 30,
        description=payload.description,
        prospect_id=payload.prospect_id,
        company=payload.company,
        location=payload.location,
        meeting_url=payload.meeting_url,
        event_type=payload.event_type,
        attendees=payload.attendees,
        status=payload.status,
        organization_id=current_user.organization_id
    )
    return {
        "message": "Meeting scheduled successfully",
        "activity_id": activity.id,
        "id": f"event-{activity.id}"
    }


@router.put("/events/{activity_id}")
@router.patch("/events/{activity_id}")
def update_event(
    activity_id: int,
    payload: UpdateMeetingRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Updates an existing calendar meeting in the database.
    """
    is_admin = (current_user.role == UserRole.ADMIN)
    updated = update_calendar_event(
        db=db,
        activity_id=activity_id,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        is_admin=is_admin,
        title=payload.title,
        start_time=payload.start_time,
        duration_minutes=payload.duration_minutes,
        description=payload.description,
        location=payload.location,
        meeting_url=payload.meeting_url,
        event_type=payload.event_type,
        company=payload.company,
        status=payload.status,
        attendees=payload.attendees
    )
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Calendar event not found or not authorized to update."
        )
    return {"message": "Meeting updated successfully", "activity_id": updated.id}


@router.delete("/events/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_event(
    activity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Deletes a calendar meeting from the database.
    """
    is_admin = (current_user.role == UserRole.ADMIN)
    deleted = delete_calendar_event(
        db=db,
        activity_id=activity_id,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        is_admin=is_admin
    )
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Calendar event not found or not authorized to delete."
        )
    return None


@router.post("/sync")
async def trigger_calendar_sync(
    provider: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Synchronizes meetings from connected Google Calendar / Outlook Calendar accounts.
    """
    res = sync_calendar_events(
        db=db,
        user_id=current_user.id,
        organization_id=current_user.organization_id,
        provider=provider
    )
    return res


@router.get("/oauth/{provider}/connect")
def connect_calendar_oauth(
    provider: str,
    current_user: User = Depends(get_current_user)
):
    state = f"{current_user.id}:{current_user.organization_id}"
    if provider.lower() == "google":
        return {
            "configured": google_calendar.is_configured,
            "provider": "google",
            "auth_url": google_calendar.get_auth_url()
        }
    elif provider.lower() == "outlook":
        return {
            "configured": outlook_calendar.is_configured,
            "provider": "outlook",
            "auth_url": outlook_calendar.get_auth_url()
        }
    raise HTTPException(status_code=400, detail="Unsupported calendar provider.")
