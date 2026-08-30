import pytest
from app.ai.validation import validate_and_sanitize_analysis
from app.models.prospect import PipelineStage


def test_validation_downgrades_unsupported_closed_won():
    raw_content = "We had a preliminary 15-minute chat about CRM features."
    llm_output = {
        "summary": "Initial chat on features.",
        "sentiment": "positive",
        "sentiment_score": 0.8,
        "intent": "exploratory",
        "recommended_stage": "closed_won",  # Unsupported escalation
        "buying_signals": [],
        "topics": ["Features"]
    }

    sanitized, is_valid, note = validate_and_sanitize_analysis(llm_output, raw_content)
    assert is_valid is True
    assert sanitized["recommended_stage"] == PipelineStage.QUALIFIED.value
    assert "Downgraded stage from 'closed_won'" in note


def test_validation_corrects_contradictory_rejection():
    raw_content = "Thank you for the demo, but we have decided not to move forward and went with a competitor."
    llm_hallucination = {
        "summary": "Prospect loved the demo and is excited.",
        "sentiment": "positive",
        "sentiment_score": 0.95,
        "intent": "ready_to_buy",  # Contradicts clear rejection
        "recommended_stage": "proposal",
        "buying_signals": ["Excited about demo"]
    }

    sanitized, is_valid, note = validate_and_sanitize_analysis(llm_hallucination, raw_content)
    assert is_valid is True
    assert sanitized["intent"] == "rejection"
    assert sanitized["sentiment"] == "negative"
    assert sanitized["recommended_stage"] == PipelineStage.CLOSED_LOST.value
    assert sanitized["buying_signals"] == []


def test_validation_clamps_invalid_values():
    raw_content = "General discussion on roadmap."
    malformed_output = {
        "summary": "Discussion summary.",
        "sentiment": "unknown_sentiment_enum",
        "sentiment_score": 5.5,  # Out of bounds float
        "follow_up_urgency": "extreme_urgent",  # Invalid urgency
        "topics": "Single string instead of list",
        "structured_commitments": [
            {"action": "Valid action", "confidence": 1.99},  # Clamped confidence
            {"action": ""}  # Filtered empty commitment
        ]
    }

    sanitized, is_valid, note = validate_and_sanitize_analysis(malformed_output, raw_content)
    assert sanitized["sentiment"] == "neutral"
    assert sanitized["sentiment_score"] == 1.0  # Clamped to max 1.0
    assert sanitized["follow_up_urgency"] == "medium"
    assert isinstance(sanitized["topics"], list)
    assert len(sanitized["structured_commitments"]) == 1
    assert sanitized["structured_commitments"][0]["confidence"] == 1.0
