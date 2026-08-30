import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import Base
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.activity import Activity, ActivityType, ActivityStatus
from app.models.call import Call
from app.ai.priority import recalculate_prospect_score, calculate_lead_score_heuristics
from app.services.activity_service import create_activity
from app.schemas.activity import ActivityCreate


@pytest.fixture
def db_session():
    test_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_lead_score_recalculation_on_rejection_activity(db_session):
    # 1. Create active prospect in proposal stage
    prospect = Prospect(
        organization_id=1,
        owner_id=1,
        first_name="Jane",
        last_name="Doe",
        company="Horizon Corp",
        email="jane@horizon.com",
        deal_value=60000.0,
        stage=PipelineStage.PROPOSAL,
        score=75,
        priority=PriorityLevel.HIGH,
        ai_sentiment="positive",
        ai_buying_intent="high"
    )
    db_session.add(prospect)
    db_session.commit()
    db_session.refresh(prospect)

    initial_score = prospect.score

    # 2. Log rejection activity
    act_in = ActivityCreate(
        prospect_id=prospect.id,
        type=ActivityType.EMAIL,
        title="Email from Jane: Proposal Decision",
        description="We appreciate the proposal, but we have decided not to move forward and went with another vendor. Please remove us from your follow-up list.",
        status=ActivityStatus.COMPLETED
    )

    create_activity(db=db_session, activity_in=act_in, user_id=1, organization_id=1)

    db_session.refresh(prospect)

    # 3. Assert lead score recalculated, sentiment changed to negative, stage set to closed_lost
    assert prospect.ai_sentiment == "negative"
    assert prospect.ai_buying_intent == "rejection"
    assert prospect.stage == PipelineStage.CLOSED_LOST
    assert prospect.score < initial_score
    assert prospect.priority == PriorityLevel.LOW


def test_lead_score_recalculation_on_positive_signal(db_session):
    prospect = Prospect(
        organization_id=1,
        owner_id=1,
        first_name="Mark",
        last_name="Smith",
        company="Summit AI",
        email="mark@summit.ai",
        deal_value=50000.0,
        stage=PipelineStage.LEAD,
        score=45,
        priority=PriorityLevel.MEDIUM,
        ai_sentiment="neutral",
        ai_buying_intent="medium"
    )
    db_session.add(prospect)
    db_session.commit()
    db_session.refresh(prospect)

    initial_score = prospect.score

    # Log positive purchase signal
    act_in = ActivityCreate(
        prospect_id=prospect.id,
        type=ActivityType.CALL,
        title="Call: Commercial Terms",
        description="Client confirmed budget approved for $50,000 and asked to send the contract for signature.",
        status=ActivityStatus.COMPLETED
    )

    create_activity(db=db_session, activity_in=act_in, user_id=1, organization_id=1)

    db_session.refresh(prospect)

    assert prospect.ai_sentiment == "positive"
    assert prospect.ai_buying_intent == "very_high"
    assert prospect.score > initial_score
    assert prospect.stage == PipelineStage.PROPOSAL
