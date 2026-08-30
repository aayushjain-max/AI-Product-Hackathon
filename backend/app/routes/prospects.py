from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form, Header, BackgroundTasks, status
from sqlalchemy.orm import Session
import os
import uuid

from app.database import get_db
from app.models.user import User, UserRole
from app.models.prospect import PipelineStage, PriorityLevel
from app.models.note import Note
from app.models.prospect_file import ProspectFile
from app.models.reminder import Reminder
from app.models.call import Call
from app.models.activity import Activity

from app.schemas.prospect import (
    ProspectCreate,
    ProspectUpdate,
    ProspectResponse,
    ProspectListResponse,
    PipelineMetrics,
    RelatedRecordsResponse
)
from app.schemas.activity import ActivityCreate, ActivityResponse
from app.schemas.note import NoteCreate, NoteUpdate, NoteResponse
from app.schemas.prospect_file import ProspectFileCreate, ProspectFileResponse
from app.schemas.reminder import ReminderCreate, ReminderUpdate, ReminderResponse
from app.services.auth_service import get_current_user
from app.services.prospect_service import (
    get_prospects,
    get_prospect_by_id,
    create_prospect,
    update_prospect,
    delete_prospect,
    get_pipeline_metrics,
    get_related_records_for_prospect
)
from app.services.activity_service import (
    get_activities_for_prospect,
    create_activity,
    get_notes_for_prospect,
    create_note,
    update_note,
    delete_note,
    get_files_for_prospect,
    create_prospect_file,
    create_reminder,
    update_reminder
)
from app.ai.priority import calculate_lead_priority
from app.tasks.process_call import process_prospect_file_pipeline

router = APIRouter(prefix="/prospects", tags=["Prospects"])

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
os.makedirs(os.path.join(UPLOAD_DIR, "documents"), exist_ok=True)


@router.get("", response_model=ProspectListResponse)
def list_prospects(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: Optional[str] = None,
    stage: Optional[PipelineStage] = None,
    priority: Optional[PriorityLevel] = None,
    owner_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    skip = (page - 1) * page_size
    items, total = get_prospects(
        db=db,
        skip=skip,
        limit=page_size,
        search=search,
        stage=stage,
        priority=priority,
        owner_id=owner_id,
        organization_id=current_user.organization_id
    )
    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "items": items
    }


@router.get("/metrics", response_model=PipelineMetrics)
def get_metrics(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_pipeline_metrics(db, organization_id=current_user.organization_id)


@router.post("", response_model=ProspectResponse, status_code=status.HTTP_201_CREATED)
def create_new_prospect(
    prospect_in: ProspectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return create_prospect(
        db=db,
        prospect_in=prospect_in,
        current_user_id=current_user.id,
        organization_id=current_user.organization_id,
        is_admin=(current_user.role == UserRole.ADMIN)
    )


@router.get("/{prospect_id}", response_model=ProspectResponse)
def get_single_prospect(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )
    return prospect


@router.put("/{prospect_id}", response_model=ProspectResponse)
@router.patch("/{prospect_id}", response_model=ProspectResponse)
def update_existing_prospect(
    prospect_id: int,
    prospect_in: ProspectUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )
    return update_prospect(db=db, prospect=prospect, prospect_in=prospect_in)


@router.delete("/{prospect_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_existing_prospect(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )
    if current_user.role not in (UserRole.ADMIN, UserRole.MANAGER) and prospect.owner_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Not authorized to delete this prospect"
        )
    delete_prospect(db=db, prospect=prospect)
    return None


@router.get("/{prospect_id}/related", response_model=RelatedRecordsResponse)
def get_prospect_related_records(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    related = get_related_records_for_prospect(db=db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not related:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )
    return related


@router.get("/{prospect_id}/activities", response_model=List[ActivityResponse])
def get_prospect_activities_alias(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect not found")
    return get_activities_for_prospect(db=db, prospect_id=prospect_id, organization_id=current_user.organization_id)


@router.post("/{prospect_id}/activities", response_model=ActivityResponse, status_code=status.HTTP_201_CREATED)
def create_prospect_activity_alias(
    prospect_id: int,
    activity_in: ActivityCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect not found")
    activity_in.prospect_id = prospect_id
    return create_activity(db=db, activity_in=activity_in, user_id=current_user.id, organization_id=current_user.organization_id)


# Notes endpoints for Prospect
@router.get("/{prospect_id}/notes", response_model=List[NoteResponse])
def list_prospect_notes(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect not found")
    return get_notes_for_prospect(db=db, prospect_id=prospect_id, organization_id=current_user.organization_id)


@router.post("/{prospect_id}/notes", response_model=NoteResponse, status_code=status.HTTP_201_CREATED)
def add_prospect_note(
    prospect_id: int,
    note_in: NoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect not found")
    note_in.prospect_id = prospect_id
    return create_note(db=db, note_in=note_in, user_id=current_user.id, organization_id=current_user.organization_id)


# Files endpoints for Prospect
@router.get("/{prospect_id}/files", response_model=List[ProspectFileResponse])
def list_prospect_files(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect not found")
    return get_files_for_prospect(db=db, prospect_id=prospect_id, organization_id=current_user.organization_id)


ALLOWED_PROSPECT_EXTENSIONS = {
    ".pdf", ".docx", ".doc", ".txt", ".csv", ".xlsx", ".xls",
    ".png", ".jpg", ".jpeg", ".webp",
    ".mp3", ".wav", ".m4a", ".ogg", ".webm"
}
MAX_FILE_SIZE_BYTES = 25 * 1024 * 1024  # 25 MB


@router.post("/{prospect_id}/files", response_model=ProspectFileResponse, status_code=status.HTTP_201_CREATED)
async def upload_prospect_file(
    prospect_id: int,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    file_type: Optional[str] = Form(None),
    model: Optional[str] = Form(None),
    allow_fallback: Optional[bool] = Form(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )

    clean_filename = os.path.basename(file.filename or "uploaded_file")
    ext = os.path.splitext(clean_filename)[1].lower()
    if ext not in ALLOWED_PROSPECT_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported or dangerous file extension '{ext}'. Allowed: {', '.join(sorted(ALLOWED_PROSPECT_EXTENSIONS))}"
        )

    unique_filename = f"prospect_{prospect_id}_{uuid.uuid4().hex[:8]}{ext}"
    dest_path = os.path.join(UPLOAD_DIR, "documents", unique_filename)

    written_bytes = 0
    with open(dest_path, "wb") as buffer:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            written_bytes += len(chunk)
            if written_bytes > MAX_FILE_SIZE_BYTES:
                buffer.close()
                if os.path.exists(dest_path):
                    os.remove(dest_path)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="File size exceeds maximum limit of 25MB"
                )
            buffer.write(chunk)

    is_audio = ext in [".mp3", ".wav", ".m4a", ".ogg", ".webm"]
    detected_type = file_type or ("audio/call_recording" if is_audio else "document")

    file_in = ProspectFileCreate(
        prospect_id=prospect_id,
        file_name=clean_filename,
        file_type=detected_type,
        file_path=f"/uploads/documents/{unique_filename}",
        size_bytes=written_bytes,
        processing_status="uploaded"
    )

    db_file = create_prospect_file(
        db=db,
        file_in=file_in,
        user_id=current_user.id,
        organization_id=current_user.organization_id
    )

    selected_model = model or x_ai_model
    # Queue background transcription & intelligence processing (fallback enabled for zero data-loss)
    effective_allow_fallback = True if allow_fallback is None or allow_fallback is True else bool(allow_fallback)
    background_tasks.add_task(
        process_prospect_file_pipeline,
        db_file.id,
        selected_model=selected_model,
        allow_fallback=effective_allow_fallback
    )

    return db_file


@router.get("/{prospect_id}/files/{file_id}", response_model=ProspectFileResponse)
def get_single_prospect_file(
    prospect_id: int,
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    from app.models.prospect_file import ProspectFile
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect not found")

    file_record = db.query(ProspectFile).filter(
        ProspectFile.id == file_id,
        ProspectFile.prospect_id == prospect_id,
        ProspectFile.organization_id == current_user.organization_id
    ).first()
    if not file_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect file not found")

    return file_record


@router.post("/{prospect_id}/files/{file_id}/retry", response_model=ProspectFileResponse)
async def retry_prospect_file(
    prospect_id: int,
    file_id: int,
    background_tasks: BackgroundTasks,
    model: Optional[str] = Form(None),
    allow_fallback: Optional[bool] = Form(True),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    from app.models.prospect_file import ProspectFile
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect not found")

    file_record = db.query(ProspectFile).filter(
        ProspectFile.id == file_id,
        ProspectFile.prospect_id == prospect_id,
        ProspectFile.organization_id == current_user.organization_id
    ).first()
    if not file_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect file not found")

    # Reset processing state and clear transient errors
    file_record.processing_status = "processing"
    file_record.error_message = None
    db.commit()
    db.refresh(file_record)

    selected_model = model or x_ai_model
    effective_allow_fallback = True if allow_fallback is None or allow_fallback is True else bool(allow_fallback)
    # Re-queue pipeline
    background_tasks.add_task(
        process_prospect_file_pipeline,
        file_record.id,
        selected_model=selected_model,
        allow_fallback=effective_allow_fallback
    )

    return file_record


@router.delete("/{prospect_id}/files/{file_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_single_prospect_file(
    prospect_id: int,
    file_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    from app.models.prospect_file import ProspectFile
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect not found")
    
    file_record = db.query(ProspectFile).filter(
        ProspectFile.id == file_id,
        ProspectFile.prospect_id == prospect_id,
        ProspectFile.organization_id == current_user.organization_id
    ).first()
    if not file_record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect file not found")
    
    # Attempt removing physical file from disk
    if file_record.file_path:
        local_rel = file_record.file_path.lstrip('/')
        disk_path = os.path.join(".", local_rel)
        if os.path.exists(disk_path):
            try:
                os.remove(disk_path)
            except Exception:
                pass

    db.delete(file_record)
    db.commit()
    return None


@router.post("/{prospect_id}/reminder", response_model=ReminderResponse, status_code=status.HTTP_201_CREATED)
def set_prospect_reminder(
    prospect_id: int,
    reminder_in: ReminderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Prospect not found")
    reminder_in.prospect_id = prospect_id
    return create_reminder(
        db=db,
        reminder_in=reminder_in,
        user_id=current_user.id,
        organization_id=current_user.organization_id
    )


@router.post("/{prospect_id}/recalculate-score", response_model=ProspectResponse)
async def recalculate_score(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    prospect = get_prospect_by_id(db, prospect_id=prospect_id, organization_id=current_user.organization_id)
    if not prospect:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Prospect not found"
        )
    call_count = db.query(Call).filter(Call.prospect_id == prospect.id).count()
    act_count = db.query(Activity).filter(Activity.prospect_id == prospect.id).count()

    prio_result = await calculate_lead_priority(
        prospect,
        call_count=call_count,
        activity_count=act_count,
        selected_model=x_ai_model
    )
    prospect.score = prio_result.score
    prospect.priority = prio_result.priority
    db.commit()
    db.refresh(prospect)
    return prospect
