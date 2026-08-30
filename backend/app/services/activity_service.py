from typing import Optional, List
from datetime import datetime
import json
from sqlalchemy.orm import Session
from app.models.activity import Activity, ActivityType, ActivityStatus
from app.models.reminder import Reminder
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.note import Note
from app.models.prospect_file import ProspectFile
from app.schemas.activity import ActivityCreate, ActivityUpdate
from app.schemas.reminder import ReminderCreate, ReminderUpdate
from app.schemas.note import NoteCreate, NoteUpdate
from app.schemas.prospect_file import ProspectFileCreate
from app.ai.priority import recalculate_prospect_score


def get_activities_for_prospect(
    db: Session,
    prospect_id: int,
    organization_id: Optional[int] = None
) -> List[Activity]:
    query = db.query(Activity).filter(Activity.prospect_id == prospect_id)
    if organization_id is not None:
        query = query.filter(Activity.organization_id == organization_id)
    return query.order_by(Activity.created_at.desc()).all()


def get_activities(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    user_id: Optional[int] = None,
    prospect_id: Optional[int] = None,
    activity_type: Optional[ActivityType] = None,
    organization_id: Optional[int] = 1
) -> List[Activity]:
    query = db.query(Activity)
    if organization_id is not None:
        query = query.filter(Activity.organization_id == organization_id)
    if user_id:
        query = query.filter(Activity.user_id == user_id)
    if prospect_id:
        query = query.filter(Activity.prospect_id == prospect_id)
    if activity_type:
        query = query.filter(Activity.type == activity_type)
    return query.order_by(Activity.created_at.desc()).offset(skip).limit(limit).all()


def get_activity_by_id(
    db: Session,
    activity_id: int,
    organization_id: Optional[int] = None
) -> Optional[Activity]:
    query = db.query(Activity).filter(Activity.id == activity_id)
    if organization_id is not None:
        query = query.filter(Activity.organization_id == organization_id)
    return query.first()


def create_activity(
    db: Session,
    activity_in: ActivityCreate,
    user_id: int,
    organization_id: int = 1
) -> Activity:
    activity_data = activity_in.model_dump()
    activity_data["user_id"] = user_id
    activity_data["organization_id"] = organization_id

    db_activity = Activity(**activity_data)
    db.add(db_activity)
    db.flush()

    # Update last_contacted_at on prospect when relevant & recalculate score
    if activity_in.prospect_id:
        prospect = db.query(Prospect).filter(Prospect.id == activity_in.prospect_id).first()
        if prospect:
            if activity_in.type in [ActivityType.CALL, ActivityType.EMAIL, ActivityType.MEETING, ActivityType.NOTE]:
                prospect.last_contacted_at = datetime.utcnow()

            # Semantic signal detection from activity text
            act_text = f"{activity_in.title or ''} {activity_in.description or ''}".lower()
            rejection_patterns = [
                "decided not to move forward", "not move forward", "not moving forward",
                "decided not to proceed", "not to proceed", "not proceed", "rejected",
                "reject the proposal", "reject your proposal", "rejected our proposal",
                "went with another vendor", "chose another vendor", "selected another vendor",
                "went with a competitor", "not interested", "pass on this", "cancel contract",
                "remove us from your follow-up list", "unsubscribe"
            ]
            positive_purchase_patterns = [
                "ready to move forward", "send the contract", "send contract", "please send the contract",
                "budget approved", "ready to sign", "send the enterprise plan"
            ]

            if any(rp in act_text for rp in rejection_patterns):
                prospect.ai_sentiment = "negative"
                prospect.ai_buying_intent = "rejection"
                prospect.stage = PipelineStage.CLOSED_LOST
            elif any(pp in act_text for pp in positive_purchase_patterns):
                prospect.ai_sentiment = "positive"
                prospect.ai_buying_intent = "very_high"
                if prospect.stage in [PipelineStage.LEAD, PipelineStage.CONTACTED]:
                    prospect.stage = PipelineStage.PROPOSAL

            recalculate_prospect_score(db, prospect)

    db.commit()
    db.refresh(db_activity)
    return db_activity


def update_activity(db: Session, activity: Activity, activity_in: ActivityUpdate) -> Activity:
    update_data = activity_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(activity, field, value)
    db.flush()

    if activity.prospect_id:
        prospect = db.query(Prospect).filter(Prospect.id == activity.prospect_id).first()
        if prospect:
            recalculate_prospect_score(db, prospect)

    db.commit()
    db.refresh(activity)
    return activity


def delete_activity(db: Session, activity: Activity) -> None:
    prospect_id = activity.prospect_id
    db.delete(activity)
    db.flush()

    if prospect_id:
        prospect = db.query(Prospect).filter(Prospect.id == prospect_id).first()
        if prospect:
            recalculate_prospect_score(db, prospect)

    db.commit()


# Note methods
def get_notes_for_prospect(
    db: Session,
    prospect_id: int,
    organization_id: Optional[int] = None
) -> List[Note]:
    query = db.query(Note).filter(Note.prospect_id == prospect_id)
    if organization_id is not None:
        query = query.filter(Note.organization_id == organization_id)
    return query.order_by(Note.created_at.desc()).all()


def create_note(
    db: Session,
    note_in: NoteCreate,
    user_id: int,
    organization_id: int = 1
) -> Note:
    db_note = Note(
        organization_id=organization_id,
        prospect_id=note_in.prospect_id,
        user_id=user_id,
        title=note_in.title or "Note",
        content=note_in.content
    )
    db.add(db_note)

    # Also record an activity entry for this note
    db_activity = Activity(
        organization_id=organization_id,
        prospect_id=note_in.prospect_id,
        user_id=user_id,
        type=ActivityType.NOTE,
        title=f"Note: {note_in.title or 'Quick Note'}",
        description=note_in.content[:200],
        source="manual",
        status=ActivityStatus.COMPLETED
    )
    db.add(db_activity)
    db.flush()

    if note_in.prospect_id:
        prospect = db.query(Prospect).filter(Prospect.id == note_in.prospect_id).first()
        if prospect:
            prospect.last_contacted_at = datetime.utcnow()

            # Semantic signal detection from note content
            note_text = f"{note_in.title or ''} {note_in.content or ''}".lower()
            rejection_patterns = [
                "decided not to move forward", "not move forward", "not moving forward",
                "decided not to proceed", "not to proceed", "not proceed", "rejected",
                "reject the proposal", "reject your proposal", "rejected our proposal",
                "went with another vendor", "chose another vendor", "selected another vendor",
                "went with a competitor", "not interested", "pass on this", "cancel contract",
                "remove us from your follow-up list", "unsubscribe"
            ]
            positive_purchase_patterns = [
                "ready to move forward", "send the contract", "send contract", "please send the contract",
                "budget approved", "ready to sign", "send the enterprise plan"
            ]

            if any(rp in note_text for rp in rejection_patterns):
                prospect.ai_sentiment = "negative"
                prospect.ai_buying_intent = "rejection"
                prospect.stage = PipelineStage.CLOSED_LOST
            elif any(pp in note_text for pp in positive_purchase_patterns):
                prospect.ai_sentiment = "positive"
                prospect.ai_buying_intent = "very_high"
                if prospect.stage in [PipelineStage.LEAD, PipelineStage.CONTACTED]:
                    prospect.stage = PipelineStage.PROPOSAL

            recalculate_prospect_score(db, prospect)

    db.commit()
    db.refresh(db_note)
    return db_note


def update_note(db: Session, note: Note, note_in: NoteUpdate) -> Note:
    update_data = note_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(note, field, value)
    note.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(note)
    return note


def delete_note(db: Session, note: Note) -> None:
    prospect_id = note.prospect_id
    db.delete(note)
    db.flush()

    if prospect_id:
        prospect = db.query(Prospect).filter(Prospect.id == prospect_id).first()
        if prospect:
            recalculate_prospect_score(db, prospect)

    db.commit()


# Prospect File methods
def get_files_for_prospect(
    db: Session,
    prospect_id: int,
    organization_id: Optional[int] = None
) -> List[ProspectFile]:
    query = db.query(ProspectFile).filter(ProspectFile.prospect_id == prospect_id)
    if organization_id is not None:
        query = query.filter(ProspectFile.organization_id == organization_id)
    return query.order_by(ProspectFile.created_at.desc()).all()


def create_prospect_file(
    db: Session,
    file_in: ProspectFileCreate,
    user_id: int,
    organization_id: int = 1
) -> ProspectFile:
    db_file = ProspectFile(
        organization_id=organization_id,
        prospect_id=file_in.prospect_id,
        user_id=user_id,
        file_name=file_in.file_name,
        file_type=file_in.file_type,
        file_path=file_in.file_path,
        size_bytes=file_in.size_bytes,
        processing_status=file_in.processing_status or "uploaded"
    )
    db.add(db_file)

    # Also log activity
    db_activity = Activity(
        organization_id=organization_id,
        prospect_id=file_in.prospect_id,
        user_id=user_id,
        type=ActivityType.NOTE,
        title=f"Attached File: {file_in.file_name}",
        description=f"Uploaded {file_in.file_type} ({(file_in.size_bytes / 1024):.1f} KB)",
        source="manual",
        status=ActivityStatus.COMPLETED
    )
    db.add(db_activity)
    db.flush()

    if file_in.prospect_id:
        prospect = db.query(Prospect).filter(Prospect.id == file_in.prospect_id).first()
        if prospect:
            recalculate_prospect_score(db, prospect)

    db.commit()
    db.refresh(db_file)
    return db_file


# Reminder methods
def get_reminders_for_user(
    db: Session,
    user_id: Optional[int] = None,
    pending_only: bool = False,
    organization_id: Optional[int] = 1
) -> List[Reminder]:
    query = db.query(Reminder)
    if organization_id is not None:
        query = query.filter(Reminder.organization_id == organization_id)
    if user_id:
        query = query.filter(Reminder.user_id == user_id)
    if pending_only:
        query = query.filter(Reminder.is_completed == False)
    return query.order_by(Reminder.remind_at.asc()).all()


def create_reminder(
    db: Session,
    reminder_in: ReminderCreate,
    user_id: int,
    organization_id: int = 1
) -> Reminder:
    db_reminder = Reminder(
        organization_id=organization_id,
        user_id=user_id,
        prospect_id=reminder_in.prospect_id,
        title=reminder_in.title,
        description=reminder_in.description,
        remind_at=reminder_in.remind_at,
        is_completed=reminder_in.is_completed or False,
        status=reminder_in.status or "active"
    )
    db.add(db_reminder)
    db.commit()
    db.refresh(db_reminder)
    return db_reminder


def update_reminder(db: Session, reminder: Reminder, reminder_in: ReminderUpdate) -> Reminder:
    update_data = reminder_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(reminder, field, value)
    db.commit()
    db.refresh(reminder)
    return reminder
