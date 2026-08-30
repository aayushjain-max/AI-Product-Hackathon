from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.services.auth_service import get_current_user
from app.services.manager_service import get_manager_team_dashboard

router = APIRouter(prefix="/manager", tags=["Manager & Team Intelligence"])


@router.get("/dashboard")
def get_team_dashboard_endpoint(
    team_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns team overview KPIs, rep follow-up compliance %, stale lead breakdown, and drilldown.
    Enforces server-side authorization and scoping for managers and admins.
    """
    data = get_manager_team_dashboard(
        db=db,
        current_user=current_user,
        team_id=team_id
    )
    return data
