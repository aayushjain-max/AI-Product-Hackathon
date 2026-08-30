import os
import shutil
import uuid
import logging
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status
from app.models.user import User
from app.services.auth_service import get_current_user

logger = logging.getLogger("crm.uploads")

router = APIRouter(prefix="/uploads", tags=["Uploads"])

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "audio"), exist_ok=True)
os.makedirs(os.path.join(UPLOAD_DIR, "documents"), exist_ok=True)

MAX_UPLOAD_SIZE_BYTES = 25 * 1024 * 1024  # 25MB

ALLOWED_AUDIO_EXTS = {".mp3", ".wav", ".m4a", ".ogg", ".webm"}
ALLOWED_AUDIO_MIMES = {
    "audio/mpeg", "audio/mp3", "audio/wav", "audio/x-wav", "audio/wave",
    "audio/mp4", "audio/m4a", "audio/x-m4a", "audio/ogg", "audio/webm",
    "application/octet-stream", "video/webm", "video/ogg"
}

ALLOWED_DOC_EXTS = {
    ".pdf", ".docx", ".doc", ".txt", ".csv", ".xlsx", ".xls",
    ".png", ".jpg", ".jpeg", ".webp"
}
ALLOWED_DOC_MIMES = {
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "application/msword",
    "text/plain",
    "text/csv",
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "application/vnd.ms-excel",
    "image/png",
    "image/jpeg",
    "image/webp",
    "application/octet-stream"
}

DISALLOWED_DANGEROUS_MIMES = {
    "text/html", "application/javascript", "text/javascript", "image/svg+xml",
    "application/x-msdownload", "application/x-executable", "application/x-sh",
    "application/x-bat", "application/x-php", "text/x-python"
}


@router.post("/audio", status_code=status.HTTP_201_CREATED)
async def upload_audio_file(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    clean_filename = os.path.basename(file.filename or "audio_file")
    ext = os.path.splitext(clean_filename)[1].lower()
    
    if ext not in ALLOWED_AUDIO_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_AUDIO_EXTS))}"
        )

    content_type = (file.content_type or "").lower()
    if content_type in DISALLOWED_DANGEROUS_MIMES or (content_type and content_type not in ALLOWED_AUDIO_MIMES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type '{content_type}' is not an authorized audio MIME type."
        )

    unique_filename = f"call_{uuid.uuid4().hex[:12]}{ext}"
    destination_path = os.path.join(UPLOAD_DIR, "audio", unique_filename)

    written_bytes = 0
    with open(destination_path, "wb") as buffer:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            written_bytes += len(chunk)
            if written_bytes > MAX_UPLOAD_SIZE_BYTES:
                buffer.close()
                if os.path.exists(destination_path):
                    os.remove(destination_path)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Audio file size exceeds maximum limit of 25MB"
                )
            buffer.write(chunk)

    return {
        "file_name": clean_filename,
        "saved_as": unique_filename,
        "file_path": f"/uploads/audio/{unique_filename}",
        "size_bytes": written_bytes
    }


@router.post("/documents", status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user)
):
    clean_filename = os.path.basename(file.filename or "document_file")
    ext = os.path.splitext(clean_filename)[1].lower()
    
    if ext not in ALLOWED_DOC_EXTS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported document format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_DOC_EXTS))}"
        )

    content_type = (file.content_type or "").lower()
    if content_type in DISALLOWED_DANGEROUS_MIMES or (content_type and content_type not in ALLOWED_DOC_MIMES):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File type '{content_type}' is not an authorized document MIME type."
        )

    unique_filename = f"doc_{uuid.uuid4().hex[:12]}{ext}"
    destination_path = os.path.join(UPLOAD_DIR, "documents", unique_filename)

    written_bytes = 0
    with open(destination_path, "wb") as buffer:
        while True:
            chunk = await file.read(1024 * 1024)
            if not chunk:
                break
            written_bytes += len(chunk)
            if written_bytes > MAX_UPLOAD_SIZE_BYTES:
                buffer.close()
                if os.path.exists(destination_path):
                    os.remove(destination_path)
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Document file size exceeds maximum limit of 25MB"
                )
            buffer.write(chunk)

    return {
        "file_name": clean_filename,
        "saved_as": unique_filename,
        "file_path": f"/uploads/documents/{unique_filename}",
        "size_bytes": written_bytes
    }
