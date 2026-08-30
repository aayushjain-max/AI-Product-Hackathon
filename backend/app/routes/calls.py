import os
import uuid
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, UploadFile, File, Form, Header, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.models.call import Call
from app.models.prospect import Prospect
from app.schemas.call import CallCreate, CallUpdate, CallResponse, CallUploadResponse
from app.services.auth_service import get_current_user
from app.services.call_service import (
    get_all_calls,
    get_calls_for_prospect,
    get_call_by_id,
    create_call,
    update_call,
    apply_ai_analysis_to_call
)
from app.services.transcription_service import (
    transcription_service,
    TranscriptionError,
    TranscriptionUnavailableError,
    TranscriptionValidationError,
    ALLOWED_AUDIO_EXTENSIONS,
    MAX_AUDIO_SIZE_BYTES
)
from app.ai.call_analysis import analyze_call_transcript
from app.tasks.process_call import background_process_call

logger = logging.getLogger("nexus.routes.calls")
router = APIRouter(prefix="/calls", tags=["Calls & Intelligence"])

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
os.makedirs(os.path.join(UPLOAD_DIR, "audio"), exist_ok=True)


@router.get("", response_model=List[CallResponse])
def list_calls(
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_all_calls(db=db, limit=limit, organization_id=current_user.organization_id)


@router.get("/prospect/{prospect_id}", response_model=List[CallResponse])
def list_calls_for_prospect(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_calls_for_prospect(db=db, prospect_id=prospect_id, organization_id=current_user.organization_id)


@router.get("/{call_id}", response_model=CallResponse)
def get_call(
    call_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    call = get_call_by_id(db, call_id=call_id, organization_id=current_user.organization_id)
    if not call:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Call record not found"
        )
    return call


@router.post("/upload", response_model=CallUploadResponse, status_code=status.HTTP_201_CREATED)
async def upload_and_process_call_audio(
    file: UploadFile = File(...),
    prospect_id: Optional[int] = Form(None),
    title: Optional[str] = Form(None),
    model: Optional[str] = Form(None),
    allow_fallback: Optional[bool] = Form(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    """
    Accepts uploaded call audio, performs real speech-to-text transcription,
    analyzes the transcript with LLM-first intelligence, and saves structured insights into CRM.
    """
    clean_filename = os.path.basename(file.filename or "audio_recording")
    ext = os.path.splitext(clean_filename)[1].lower()

    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "status": "failed",
                "stage": "validation",
                "error": f"Unsupported audio format '{ext}'. Allowed formats: {', '.join(sorted(ALLOWED_AUDIO_EXTENSIONS))}"
            }
        )

    unique_filename = f"call_{uuid.uuid4().hex[:12]}{ext}"
    dest_path = os.path.join(UPLOAD_DIR, "audio", unique_filename)

    # Save audio file to disk safely
    written_bytes = 0
    with open(dest_path, "wb") as buffer:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            written_bytes += len(chunk)
            if written_bytes > MAX_AUDIO_SIZE_BYTES:
                buffer.close()
                if os.path.exists(dest_path):
                    os.remove(dest_path)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "status": "failed",
                        "stage": "validation",
                        "error": "Audio file size exceeds maximum allowable limit of 25MB"
                    }
                )
            buffer.write(chunk)

    logger.info("Audio uploaded successfully to %s (%d bytes)", dest_path, written_bytes)

    # Resolve prospect
    target_prospect_id = prospect_id
    if not target_prospect_id:
        first_p = db.query(Prospect).filter(Prospect.organization_id == current_user.organization_id).first()
        target_prospect_id = first_p.id if first_p else 1

    prospect = db.query(Prospect).filter(
        Prospect.id == target_prospect_id,
        Prospect.organization_id == current_user.organization_id
    ).first()

    call_title = title or (f"Call: {prospect.company}" if prospect else f"Call Recording ({clean_filename})")
    selected_model = model or x_ai_model
    effective_allow_fallback = True if allow_fallback is None or allow_fallback is True else bool(allow_fallback)

    # Unified Audio Processing Pipeline
    try:
        from app.services.audio_processing_service import audio_processing_service
        res = await audio_processing_service.process_audio(
            db=db,
            file_path=dest_path,
            prospect_id=target_prospect_id,
            user_id=current_user.id,
            organization_id=current_user.organization_id,
            title=call_title,
            file_name=clean_filename,
            selected_model=selected_model,
            allow_fallback=effective_allow_fallback
        )

        return CallUploadResponse(
            status="completed",
            transcript=res.transcript,
            analysis=res.analysis,
            call=CallResponse.model_validate(res.call)
        )

    except TranscriptionUnavailableError as err:
        logger.error("Transcription unavailable: %s", err)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "failed",
                "stage": "transcription",
                "error": str(err)
            }
        )
    except (TranscriptionError, TranscriptionValidationError, Exception) as err:
        logger.error("Transcription failed for uploaded audio: %s", err)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={
                "status": "failed",
                "stage": "transcription",
                "error": f"Unable to transcribe audio: {str(err)}"
            }
        )


@router.post("", response_model=CallResponse, status_code=status.HTTP_201_CREATED)
async def log_call(
    call_in: CallCreate,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    call = create_call(
        db=db,
        call_in=call_in,
        user_id=current_user.id,
        organization_id=current_user.organization_id
    )
    if call.transcript:
        ai_res = await analyze_call_transcript(call.transcript, selected_model=x_ai_model)
        call = apply_ai_analysis_to_call(db, call, ai_res)

    return call


@router.post("/{call_id}/analyze", response_model=CallResponse)
async def analyze_existing_call(
    call_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
    x_ai_model: Optional[str] = Header(None, alias="X-AI-Model")
):
    call = get_call_by_id(db, call_id=call_id, organization_id=current_user.organization_id)
    if not call:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Call record not found"
        )
    if not call.transcript:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Call transcript is required for AI analysis"
        )

    ai_result = await analyze_call_transcript(call.transcript, selected_model=x_ai_model)
    call = apply_ai_analysis_to_call(db, call, ai_result)
    return call
