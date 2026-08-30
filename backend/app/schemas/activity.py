from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict
from app.models.activity import ActivityType, ActivityStatus


class ActivityBase(BaseModel):
    prospect_id: Optional[int] = None
    type: Optional[ActivityType] = ActivityType.NOTE
    status: Optional[ActivityStatus] = ActivityStatus.COMPLETED
    title: str
    description: Optional[str] = None
    source: Optional[str] = "manual"
    activity_metadata: Optional[str] = None
    due_date: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class ActivityCreate(ActivityBase):
    pass


class ActivityUpdate(BaseModel):
    type: Optional[ActivityType] = None
    status: Optional[ActivityStatus] = None
    title: Optional[str] = None
    description: Optional[str] = None
    source: Optional[str] = None
    activity_metadata: Optional[str] = None
    due_date: Optional[datetime] = None
    completed_at: Optional[datetime] = None


class ActivityResponse(ActivityBase):
    id: int
    user_id: int
    organization_id: int = 1
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
