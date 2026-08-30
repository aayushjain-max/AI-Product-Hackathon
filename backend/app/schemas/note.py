from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class NoteBase(BaseModel):
    prospect_id: Optional[int] = None
    title: Optional[str] = "Note"
    content: str


class NoteCreate(NoteBase):
    pass


class NoteUpdate(BaseModel):
    title: Optional[str] = None
    content: Optional[str] = None


class NoteResponse(NoteBase):
    id: int
    user_id: int
    organization_id: int = 1
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
