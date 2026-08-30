from typing import Optional
from datetime import datetime
from pydantic import BaseModel, ConfigDict


class ReminderBase(BaseModel):
    title: str
    description: Optional[str] = None
    remind_at: datetime
    is_completed: Optional[bool] = False
    status: Optional[str] = "active"  # "active", "snoozed", "completed"
    prospect_id: Optional[int] = None


class ReminderCreate(ReminderBase):
    pass


class ReminderUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    remind_at: Optional[datetime] = None
    is_completed: Optional[bool] = None
    status: Optional[str] = None
    prospect_id: Optional[int] = None


class ReminderResponse(ReminderBase):
    id: int
    user_id: int
    organization_id: int = 1
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
