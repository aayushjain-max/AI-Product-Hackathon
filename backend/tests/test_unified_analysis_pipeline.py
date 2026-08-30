import os
import pytest
import docx
import openpyxl
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from unittest.mock import patch, AsyncMock

from app.database import Base
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.prospect_file import ProspectFile
from app.models.commitment import Commitment
from app.models.activity import Activity
from app.tasks.process_call import process_prospect_file_pipeline
from app.ai.conversation_analysis import analyze_conversation


@pytest.fixture
def test_db_and_prospect(tmp_path):
    test_engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    db = TestingSessionLocal()

    prospect = Prospect(
        organization_id=1,
        owner_id=1,
        first_name="David",
        last_name="Miller",
        company="NexTech",
        email="david@nextech.io",
        deal_value=40000.0,
        stage=PipelineStage.CONTACTED,
        score=50,
        priority=PriorityLevel.MEDIUM
    )
    db.add(prospect)
    db.commit()
    db.refresh(prospect)

    yield db, prospect, str(tmp_path), TestingSessionLocal
    db.close()


@pytest.mark.asyncio
async def test_unified_document_processing_pipeline(test_db_and_prospect):
    db, prospect, tmp_dir, SessionMaker = test_db_and_prospect

    # 1. Create a realistic DOCX document
    docx_file = os.path.join(tmp_dir, "evaluation_notes.docx")
    doc = docx.Document()
    doc.add_paragraph("NexTech Evaluation & Security Requirements")
    doc.add_paragraph("Budget approved for $40,000 for 30 seats. Main competitor is Salesforce.")
    doc.add_paragraph("Sales rep promised to send SOC2 documentation tomorrow.")
    doc.save(docx_file)

    p_file = ProspectFile(
        organization_id=1,
        prospect_id=prospect.id,
        user_id=1,
        file_name="evaluation_notes.docx",
        file_type="document",
        file_path=docx_file,
        size_bytes=os.path.getsize(docx_file),
        processing_status="uploaded"
    )
    db.add(p_file)
    db.commit()
    db.refresh(p_file)

    # 2. Run background pipeline with SessionLocal mocked to our test session
    with patch("app.tasks.process_call.SessionLocal", SessionMaker):
        from app.ai.client import ai_client
        with patch.object(ai_client, "_call_gemini", new_callable=AsyncMock) as mock_gem:
            mock_gem.return_value = (
                {
                    "summary": "NexTech Evaluation: Budget approved for $40,000. SOC2 documentation requested.",
                    "sentiment": "positive",
                    "intent": "very_high",
                    "deal_outcome": "positive_advancement",
                    "commitments": ["Send SOC2 documentation tomorrow"],
                    "structured_commitments": [
                        {
                            "action": "Send SOC2 documentation tomorrow",
                            "owner": "sales_rep",
                            "due_date_str": "tomorrow",
                            "confidence": 0.95
                        }
                    ],
                    "buying_signals": ["budget approved"],
                    "confidence": 0.95
                },
                None,
                0.95
            )
            await process_prospect_file_pipeline(p_file.id)

    db.refresh(p_file)
    db.refresh(prospect)

    # 3. Assertions
    assert p_file.processing_status == "completed"
    assert p_file.error_message is None

    # Verify commitments extracted
    commits = db.query(Commitment).filter(Commitment.prospect_id == prospect.id).all()
    assert len(commits) > 0
    assert any("soc2" in c.action.lower() or "pricing" in c.action.lower() for c in commits)

    # Verify Activity logged
    acts = db.query(Activity).filter(Activity.prospect_id == prospect.id).all()
    assert len(acts) > 0
    assert any("evaluation_notes.docx" in a.title for a in acts)

    # Verify prospect lead score updated
    assert prospect.score > 50
    assert prospect.ai_sentiment == "positive"
    assert prospect.ai_buying_intent == "very_high"


@pytest.mark.asyncio
async def test_unified_conversation_analysis_email_and_transcript():
    from app.ai.client import ai_client

    # Email interaction
    email_text = "Hi Alex, we reviewed the proposal. Budget is approved for $50k and we want to schedule a demo for our engineering team."
    with patch.object(ai_client, "_call_gemini", new_callable=AsyncMock) as mock_gem:
        mock_gem.return_value = (
            {
                "summary": "Proposal reviewed and $50k budget approved.",
                "sentiment": "positive",
                "intent": "very_high",
                "deal_outcome": "positive_advancement",
                "buying_signals": ["budget approved", "schedule a demo"],
                "confidence": 0.92
            },
            None,
            0.92
        )
        res_email = await analyze_conversation(email_text, source_type="email")
        assert res_email.sentiment == "positive"
        assert len(res_email.buying_signals) > 0
        assert res_email.confidence > 0.60

    # Audio transcript interaction
    call_text = "Client mentioned that they are passing on this proposal and chose a competitor due to timeline delays."
    with patch.object(ai_client, "_call_gemini", new_callable=AsyncMock) as mock_gem:
        mock_gem.return_value = (
            {
                "summary": "Client passing on proposal due to timeline delays.",
                "sentiment": "negative",
                "intent": "rejection",
                "deal_outcome": "competitor_selected",
                "competitors_mentioned": ["Competitor"],
                "confidence": 0.90
            },
            None,
            0.90
        )
        res_call = await analyze_conversation(call_text, source_type="call")
        assert res_call.sentiment == "negative"
        assert res_call.intent == "rejection"
        assert res_call.recommended_stage.value == "closed_lost"
        assert res_call.confidence > 0.50
