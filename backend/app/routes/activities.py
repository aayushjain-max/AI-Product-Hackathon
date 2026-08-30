from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.models.activity import ActivityType
from app.models.note import Note
from app.models.reminder import Reminder
from app.schemas.activity import ActivityCreate, ActivityUpdate, ActivityResponse
from app.schemas.reminder import ReminderCreate, ReminderUpdate, ReminderResponse
from app.schemas.note import NoteUpdate, NoteResponse
from app.services.auth_service import get_current_user
from app.services.activity_service import (
    get_activities,
    get_activities_for_prospect,
    get_activity_by_id,
    create_activity,
    update_activity,
    delete_activity,
    get_reminders_for_user,
    create_reminder,
    update_reminder,
    update_note,
    delete_note
)

router = APIRouter(prefix="/activities", tags=["Activities & Tasks"])


@router.get("", response_model=List[ActivityResponse])
def list_activities(
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    activity_type: Optional[ActivityType] = None,
    prospect_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user_filter = None if current_user.role in (UserRole.ADMIN, UserRole.MANAGER) else current_user.id
    return get_activities(
        db=db,
        skip=skip,
        limit=limit,
        user_id=user_filter,
        prospect_id=prospect_id,
        activity_type=activity_type,
        organization_id=current_user.organization_id
    )


@router.post("", response_model=ActivityResponse, status_code=status.HTTP_201_CREATED)
def create_new_activity(
    activity_in: ActivityCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return create_activity(
        db=db,
        activity_in=activity_in,
        user_id=current_user.id,
        organization_id=current_user.organization_id
    )


@router.get("/prospect/{prospect_id}", response_model=List[ActivityResponse])
def list_prospect_timeline(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_activities_for_prospect(db=db, prospect_id=prospect_id, organization_id=current_user.organization_id)


@router.put("/{activity_id}", response_model=ActivityResponse)
def update_existing_activity(
    activity_id: int,
    activity_in: ActivityUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    activity = get_activity_by_id(db, activity_id=activity_id, organization_id=current_user.organization_id)
    if not activity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Activity not found"
        )
    if activity.user_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.MANAGER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this activity"
        )
    return update_activity(db=db, activity=activity, activity_in=activity_in)


@router.delete("/{activity_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_existing_activity(
    activity_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    activity = get_activity_by_id(db, activity_id=activity_id, organization_id=current_user.organization_id)
    if not activity:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Activity not found"
        )
    if activity.user_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.MANAGER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this activity"
        )
    delete_activity(db=db, activity=activity)
    return None


@router.get("/reminders", response_model=List[ReminderResponse])
@router.get("/reminders/list", response_model=List[ReminderResponse])
def list_reminders(
    pending_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    user_filter = None if current_user.role in (UserRole.ADMIN, UserRole.MANAGER) else current_user.id
    return get_reminders_for_user(
        db=db,
        user_id=user_filter,
        pending_only=pending_only,
        organization_id=current_user.organization_id
    )


@router.post("/reminders/create", response_model=ReminderResponse, status_code=status.HTTP_201_CREATED)
def create_new_reminder(
    reminder_in: ReminderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return create_reminder(
        db=db,
        reminder_in=reminder_in,
        user_id=current_user.id,
        organization_id=current_user.organization_id
    )


@router.put("/reminders/{reminder_id}", response_model=ReminderResponse)
@router.patch("/reminders/{reminder_id}", response_model=ReminderResponse)
def update_existing_reminder(
    reminder_id: int,
    reminder_in: ReminderUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    reminder = db.query(Reminder).filter(
        Reminder.id == reminder_id,
        Reminder.organization_id == current_user.organization_id
    ).first()
    if not reminder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reminder not found"
        )
    if reminder.user_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.MANAGER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this reminder"
        )
    return update_reminder(db=db, reminder=reminder, reminder_in=reminder_in)


@router.delete("/reminders/{reminder_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_existing_reminder(
    reminder_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    reminder = db.query(Reminder).filter(
        Reminder.id == reminder_id,
        Reminder.organization_id == current_user.organization_id
    ).first()
    if not reminder:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Reminder not found"
        )
    if reminder.user_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.MANAGER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this reminder"
        )
    db.delete(reminder)
    db.commit()
    return None


# Standalone note routes
@router.put("/notes/{note_id}", response_model=NoteResponse)
@router.patch("/notes/{note_id}", response_model=NoteResponse)
def update_note_route(
    note_id: int,
    note_in: NoteUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    note = db.query(Note).filter(
        Note.id == note_id,
        Note.organization_id == current_user.organization_id
    ).first()
    if not note:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found"
        )
    if note.user_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.MANAGER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to modify this note"
        )
    return update_note(db=db, note=note, note_in=note_in)


@router.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note_route(
    note_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    note = db.query(Note).filter(
        Note.id == note_id,
        Note.organization_id == current_user.organization_id
    ).first()
    if not note:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Note not found"
        )
    if note.user_id != current_user.id and current_user.role not in (UserRole.ADMIN, UserRole.MANAGER):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this note"
        )
    delete_note(db=db, note=note)
    return None
