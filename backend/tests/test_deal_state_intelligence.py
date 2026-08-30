import os
import json
import pytest
import asyncio
from datetime import datetime, timedelta
from unittest.mock import patch, AsyncMock, MagicMock
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.prospect_file import ProspectFile
from app.models.call import Call, CallSentiment
from app.models.commitment import Commitment, CommitmentOwner, CommitmentStatus
from app.models.activity import Activity
from app.models.user import User, UserRole
from app.services.heuristic_analysis_service import analyze_transcript_heuristics
from app.ai.conversation_analysis import analyze_conversation
from app.ai.priority import calculate_lead_priority, recalculate_prospect_score
from app.tasks.process_call import process_prospect_file_pipeline, _save_extracted_commitments
from app.services.transcription_service import TranscriptionResult


@pytest.fixture
def db_session(tmp_path):
    """Provides an isolated in-memory SQLite database session."""
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = Session()

    user = User(
        id=1,
        organization_id=1,
        email="rep@nexus.io",
        full_name="Alex Vance",
        hashed_password="hash",
        role=UserRole.SALES_REP
    )
    db.add(user)
    db.commit()

    yield db, Session, str(tmp_path)
    db.close()


# =============================================================================
# TEST 1: Non-keyword competitor selection -> closed_lost, low priority, score drops
# "went with another vendor" (no 'reject' / 'rejected' word)
# =============================================================================
@pytest.mark.asyncio
async def test_1_competitor_selection_semantic_rejection(db_session):
    db, _, _ = db_session
    transcript = "Thanks for all the time and information. After comparing our options, our team went with another vendor for our CRM needs this quarter."
    
    # 1. Heuristic engine evaluation
    res = analyze_transcript_heuristics(transcript, source_type="call")
    assert res.deal_outcome == "competitor_selected"
    assert res.recommended_stage == PipelineStage.CLOSED_LOST
    assert res.sentiment == "negative"
    assert res.intent == "rejection"
    assert len(res.evidence) > 0

    # 2. Prospect state transition
    prospect = Prospect(
        organization_id=1,
        owner_id=1,
        first_name="Samantha",
        last_name="Reed",
        company="Apex Logistics",
        email="samantha@apex.io",
        deal_value=95000.0,
        stage=PipelineStage.NEGOTIATION,
        score=85,
        priority=PriorityLevel.CRITICAL,
        ai_sentiment="positive",
        ai_buying_intent="very_high"
    )
    db.add(prospect)
    db.commit()
    db.refresh(prospect)

    # Apply outcome
    prospect.deal_outcome = res.deal_outcome
    prospect.stage = res.recommended_stage
    prospect.ai_sentiment = res.sentiment
    prospect.ai_buying_intent = "rejection"
    
    recalculate_prospect_score(db, prospect)
    db.refresh(prospect)

    assert prospect.score <= 10
    assert prospect.priority == PriorityLevel.LOW
    assert prospect.score_change <= -70
    assert prospect.stage == PipelineStage.CLOSED_LOST


# =============================================================================
# TEST 2: Price objection -> at_risk, qualified/proposal stage, NOT closed_lost
# "pricing is higher than expected"
# =============================================================================
@pytest.mark.asyncio
async def test_2_price_objection_at_risk_not_closed_lost(db_session):
    db, _, _ = db_session
    transcript = "We like the feature set and demo, but the pricing is higher than expected. Can we explore commercial flexibility?"

    res = analyze_transcript_heuristics(transcript, source_type="call", metadata={"previous_stage": "proposal"})
    assert res.deal_outcome == "at_risk"
    assert res.recommended_stage in [PipelineStage.PROPOSAL, PipelineStage.QUALIFIED]
    assert res.recommended_stage != PipelineStage.CLOSED_LOST
    assert "pricing" in "".join(res.key_objections).lower()

    prospect = Prospect(
        organization_id=1,
        owner_id=1,
        first_name="Jordan",
        last_name="Blake",
        company="FinScale",
        email="jordan@finscale.io",
        deal_value=45000.0,
        stage=PipelineStage.PROPOSAL,
        score=65,
        priority=PriorityLevel.HIGH,
        ai_sentiment="positive",
        ai_buying_intent="high"
    )
    db.add(prospect)
    db.commit()

    prospect.deal_outcome = res.deal_outcome
    prospect.stage = res.recommended_stage
    recalculate_prospect_score(db, prospect)
    db.refresh(prospect)

    assert prospect.stage != PipelineStage.CLOSED_LOST
    assert prospect.score > 20
    assert prospect.priority in [PriorityLevel.MEDIUM, PriorityLevel.HIGH]


# =============================================================================
# TEST 3: Score drop of 77 points (87 -> 10) with multi-level priority jump
# Critical -> Low in a single interaction
# =============================================================================
def test_3_two_layer_authoritative_event_override_score_drop():
    # Prospect previously at 87 / Critical with $150k deal value in negotiation
    p = Prospect(
        stage=PipelineStage.CLOSED_LOST,
        deal_value=150000.0,
        score=87,
        priority=PriorityLevel.CRITICAL,
        ai_sentiment="negative",
        ai_buying_intent="rejection",
        deal_outcome="competitor_selected",
        notes="Chose competitor"
    )
    from app.ai.priority import calculate_lead_score_heuristics
    res = calculate_lead_score_heuristics(p, call_count=12)

    assert res.score == 10
    assert res.priority == PriorityLevel.LOW
    assert res.score_change == -77
    assert res.previous_score == 87
    assert res.current_score == 10
    assert "OVERRIDE" in res.event_override
    assert any("Decisive Event Override" in f.name for f in res.factors)


# =============================================================================
# TEST 4: Drastic jump to Critical (30 -> 85+) in a single interaction
# Low -> Critical with budget approved & contract requested
# =============================================================================
def test_4_drastic_jump_to_critical_on_purchase_authorization():
    p = Prospect(
        stage=PipelineStage.NEGOTIATION,
        deal_value=120000.0,
        score=30,
        priority=PriorityLevel.LOW,
        ai_sentiment="positive",
        ai_buying_intent="very_high",
        deal_outcome="drastic_positive",
        notes="Budget approved"
    )
    from app.ai.priority import calculate_lead_score_heuristics
    res = calculate_lead_score_heuristics(p, call_count=3)

    assert res.score >= 85
    assert res.priority == PriorityLevel.CRITICAL
    assert res.score_change >= 55
    assert res.previous_score == 30
    assert res.current_score >= 85
    assert "OVERRIDE" in res.event_override


# =============================================================================
# TEST 5: Audio Pipeline End-to-End Linking
# Audio file -> STT -> Call record -> Conversation analysis -> Commitments -> Score recalculation
# =============================================================================
@pytest.mark.asyncio
async def test_5_audio_pipeline_end_to_end_linking(db_session):
    db, SessionMaker, tmp_dir = db_session

    audio_path = os.path.join(tmp_dir, "discovery_call.mp3")
    with open(audio_path, "wb") as f:
        f.write(b"ID3" + b"\x00" * 200)

    prospect = Prospect(
        organization_id=1,
        owner_id=1,
        first_name="Elena",
        last_name="Rostova",
        company="Solaris Systems",
        email="elena@solaris.com",
        deal_value=60000.0,
        stage=PipelineStage.CONTACTED,
        score=40,
        priority=PriorityLevel.MEDIUM
    )
    db.add(prospect)
    db.commit()
    db.refresh(prospect)

    p_file = ProspectFile(
        organization_id=1,
        prospect_id=prospect.id,
        user_id=1,
        file_name="discovery_call.mp3",
        file_type="audio/mp3",
        file_path=audio_path,
        size_bytes=len(b"ID3" + b"\x00" * 200),
        processing_status="uploaded"
    )
    db.add(p_file)
    db.commit()
    db.refresh(p_file)

    mock_transcript = "Rep: How is evaluation? Elena: We approved the $60,000 budget and want to move forward. Please send the contract tomorrow."

    with patch("app.tasks.process_call.SessionLocal", SessionMaker), \
         patch("app.services.transcription_service.transcription_service.transcribe_audio_file", new_callable=AsyncMock) as mock_stt:
        
        mock_stt.return_value = TranscriptionResult(
            transcript=mock_transcript,
            language="en",
            duration_seconds=120.0,
            quality="good",
            provider="openai",
            model="whisper-1",
            requires_review=False
        )

        await process_prospect_file_pipeline(p_file.id)

    db.refresh(p_file)
    db.refresh(prospect)

    # 1. File state
    assert p_file.processing_status == "completed"
    assert p_file.extracted_text == mock_transcript
    assert p_file.deal_outcome in ["drastic_positive", "qualified", "closed_won"]
    assert p_file.summary is not None

    # 2. Call record linking
    call = db.query(Call).filter(Call.prospect_id == prospect.id).first()
    assert call is not None
    assert call.transcript == mock_transcript
    assert call.sentiment == CallSentiment.POSITIVE

    # 3. Commitments extracted
    commits = db.query(Commitment).filter(Commitment.prospect_id == prospect.id).all()
    assert len(commits) > 0

    # 4. Lead Score update
    assert prospect.score > 40
    assert prospect.ai_sentiment == "positive"
    assert prospect.ai_buying_intent == "very_high"


# =============================================================================
# TEST 6: Document Extraction & Intelligence Persistence (PDF / TXT)
# =============================================================================
@pytest.mark.asyncio
async def test_6_document_extraction_and_persistence(db_session):
    db, SessionMaker, tmp_dir = db_session

    txt_path = os.path.join(tmp_dir, "meeting_notes.txt")
    doc_content = "Security review completed with CTO. SOC2 compliance confirmed. Sales rep promised to deliver customized quote by Friday."
    with open(txt_path, "w", encoding="utf-8") as f:
        f.write(doc_content)

    prospect = Prospect(
        organization_id=1,
        owner_id=1,
        first_name="Marcus",
        last_name="Vance",
        company="CyberShield",
        email="marcus@cybershield.io",
        deal_value=35000.0,
        stage=PipelineStage.CONTACTED,
        score=45,
        priority=PriorityLevel.MEDIUM
    )
    db.add(prospect)
    db.commit()
    db.refresh(prospect)

    p_file = ProspectFile(
        organization_id=1,
        prospect_id=prospect.id,
        user_id=1,
        file_name="meeting_notes.txt",
        file_type="text/plain",
        file_path=txt_path,
        size_bytes=len(doc_content.encode("utf-8")),
        processing_status="uploaded"
    )
    db.add(p_file)
    db.commit()
    db.refresh(p_file)

    with patch("app.tasks.process_call.SessionLocal", SessionMaker):
        await process_prospect_file_pipeline(p_file.id)

    db.refresh(p_file)
    assert p_file.processing_status == "completed"
    assert p_file.extracted_text == doc_content
    assert p_file.summary is not None
    assert p_file.commitments_json is not None


# =============================================================================
# TEST 7: Semantic Rejection without explicit keywords
# "We've decided to handle this internally" & "Halting all software initiatives"
# =============================================================================
@pytest.mark.asyncio
async def test_7_semantic_rejection_internal_decision_and_freeze():
    # Case A: Internal handling
    text_a = "After discussing with our engineering leads, we've decided to build and handle this internally rather than procuring third-party software."
    res_a = analyze_transcript_heuristics(text_a, source_type="call")
    assert res_a.deal_outcome in ["soft_rejection", "explicit_rejection", "competitor_selected"]
    assert res_a.recommended_stage == PipelineStage.CLOSED_LOST
    assert res_a.sentiment == "negative"
    assert res_a.intent == "rejection"

    # Case B: Budget freeze / cancelled initiative
    text_b = "Due to corporate restructuring, all software initiatives are cancelled and procurement is indefinitely frozen."
    res_b = analyze_transcript_heuristics(text_b, source_type="call")
    assert res_b.deal_outcome in ["budget_lost", "on_hold", "soft_rejection", "explicit_rejection"]
    assert res_b.recommended_stage == PipelineStage.CLOSED_LOST


# =============================================================================
# TEST 8: False Positive Avoidance (Part 14)
# 1. "We rejected the old proposal but are still interested in your new proposal." -> NOT closed_lost
# 2. "The competitor rejected our proposal." -> NOT prospect rejecting Nexus
# =============================================================================
@pytest.mark.asyncio
async def test_8_false_positive_avoidance():
    # False Positive 1: Rejected old but interested in new
    text_1 = "We rejected the old proposal from last month, but we are very interested in your new proposal with updated seat pricing."
    res_1 = analyze_transcript_heuristics(text_1, source_type="call")
    assert res_1.deal_outcome != "competitor_selected"
    assert res_1.deal_outcome != "explicit_rejection"
    assert res_1.recommended_stage != PipelineStage.CLOSED_LOST
    assert res_1.intent in ["interested_with_objection", "evaluating_solution", "pricing_inquiry", "exploratory"]

    # False Positive 2: Competitor rejected our proposal
    text_2 = "Salesforce rejected our partnership proposal, so we are now actively evaluating Nexus as our primary CRM partner."
    res_2 = analyze_transcript_heuristics(text_2, source_type="call")
    assert res_2.deal_outcome != "competitor_selected"
    assert res_2.deal_outcome != "explicit_rejection"
    assert res_2.recommended_stage != PipelineStage.CLOSED_LOST
