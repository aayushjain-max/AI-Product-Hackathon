from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.schemas.follow_up import (
    FollowUpQueueResponse,
    FollowUpRecommendationResponse,
    CommitmentResponse,
    CommitmentCreate,
    FollowUpFeedbackRequest,
    FollowUpSnoozeRequest
)
from app.services.auth_service import get_current_user
from app.services.follow_up_agent_service import (
    get_prioritized_follow_up_queue,
    get_prospect_follow_up_recommendation,
    list_commitments_service,
    create_commitment_service,
    complete_commitment_service,
    snooze_recommendation_service,
    dismiss_recommendation_service,
    complete_recommendation_service,
    record_follow_up_feedback_service
)

router = APIRouter(prefix="/follow-up", tags=["AI Follow-Up Agent"])


@router.get("/queue", response_model=FollowUpQueueResponse)
async def get_follow_up_queue_endpoint(
    limit: int = Query(50, ge=1, le=100),
    mine_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns the continuously prioritized Follow-Up Queue across all active prospects.
    """
    user_id = current_user.id if mine_only else None
    return await get_prioritized_follow_up_queue(
        db=db,
        organization_id=current_user.organization_id,
        user_id=user_id,
        limit=limit
    )


@router.get("/prospect/{prospect_id}", response_model=FollowUpRecommendationResponse)
async def get_prospect_follow_up_endpoint(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns the latest Follow-Up Recommendation and detected commitments for a single prospect.
    """
    try:
        return await get_prospect_follow_up_recommendation(
            db=db,
            prospect_id=prospect_id,
            organization_id=current_user.organization_id,
            user_id=current_user.id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/prospect/{prospect_id}/evaluate", response_model=FollowUpRecommendationResponse)
async def evaluate_prospect_follow_up_endpoint(
    prospect_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Forces real-time re-evaluation of Follow-Up Recommendation for a prospect.
    """
    try:
        return await get_prospect_follow_up_recommendation(
            db=db,
            prospect_id=prospect_id,
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            force_refresh=True
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.get("/commitments", response_model=List[CommitmentResponse])
def get_commitments_endpoint(
    prospect_id: Optional[int] = Query(None),
    status_filter: Optional[str] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lists commitments for the organization with optional prospect and status filters.
    """
    return list_commitments_service(
        db=db,
        organization_id=current_user.organization_id,
        prospect_id=prospect_id,
        status_filter=status_filter
    )


@router.post("/commitments", response_model=CommitmentResponse, status_code=status.HTTP_201_CREATED)
def create_commitment_endpoint(
    payload: CommitmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Creates a new explicit commitment / promise.
    """
    try:
        return create_commitment_service(
            db=db,
            commitment_in=payload,
            organization_id=current_user.organization_id,
            user_id=current_user.id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))


@router.post("/commitments/{commitment_id}/complete", response_model=CommitmentResponse)
async def complete_commitment_endpoint(
    commitment_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Marks a commitment as completed and triggers follow-up re-evaluation.
    """
    try:
        return await complete_commitment_service(
            db=db,
            commitment_id=commitment_id,
            organization_id=current_user.organization_id,
            user_id=current_user.id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/recommendations/{recommendation_id}/complete")
async def complete_recommendation_endpoint(
    recommendation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Marks a follow-up recommendation as completed.
    """
    try:
        return await complete_recommendation_service(
            db=db,
            recommendation_id=recommendation_id,
            organization_id=current_user.organization_id,
            user_id=current_user.id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/recommendations/{recommendation_id}/snooze")
def snooze_recommendation_endpoint(
    recommendation_id: int,
    payload: FollowUpSnoozeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Snoozes a recommendation for specified days or until a specific date.
    """
    try:
        return snooze_recommendation_service(
            db=db,
            recommendation_id=recommendation_id,
            days=payload.days or 1,
            snooze_until=payload.snooze_until,
            preset=payload.preset,
            organization_id=current_user.organization_id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/recommendations/{recommendation_id}/dismiss")
def dismiss_recommendation_endpoint(
    recommendation_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Dismisses a recommendation from the active follow-up queue.
    """
    try:
        return dismiss_recommendation_service(
            db=db,
            recommendation_id=recommendation_id,
            organization_id=current_user.organization_id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/recommendations/{recommendation_id}/feedback")
def submit_follow_up_feedback_endpoint(
    recommendation_id: int,
    payload: FollowUpFeedbackRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Records 👍/👎 feedback with category reason tags and notes.
    """
    try:
        payload.recommendation_id = recommendation_id
        return record_follow_up_feedback_service(
            db=db,
            payload=payload,
            organization_id=current_user.organization_id,
            user_id=current_user.id
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
