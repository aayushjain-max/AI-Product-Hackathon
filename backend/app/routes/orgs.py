from typing import List, Optional
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User, UserRole
from app.models.organization import Organization, Team
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/orgs", tags=["Organizations & Teams"])


class CreateTeamRequest(BaseModel):
    name: str
    description: Optional[str] = None
    manager_id: Optional[int] = None


@router.get("/teams")
def list_teams(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lists teams belonging to the current user's organization.
    """
    teams = db.query(Team).filter(Team.organization_id == current_user.organization_id).all()
    return [
        {
            "id": t.id,
            "name": t.name,
            "description": t.description,
            "manager_id": t.manager_id,
            "member_count": len(t.members),
            "created_at": t.created_at.isoformat()
        }
        for t in teams
    ]


@router.post("/teams")
def create_team(
    payload: CreateTeamRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Creates a new team in the organization.
    """
    team = Team(
        organization_id=current_user.organization_id,
        name=payload.name,
        description=payload.description,
        manager_id=payload.manager_id
    )
    db.add(team)
    db.commit()
    db.refresh(team)
    return {
        "id": team.id,
        "name": team.name,
        "organization_id": team.organization_id
    }


@router.get("/members")
def list_members(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lists members in the current organization with their team and role.
    """
    users = db.query(User).filter(User.organization_id == current_user.organization_id).all()
    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "role": u.role.value,
            "team_id": u.team_id,
            "is_active": u.is_active
        }
        for u in users
    ]
