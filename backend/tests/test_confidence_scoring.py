import pytest
from app.ai.confidence import (
    clamp_confidence,
    calculate_heuristic_confidence,
    calculate_composite_confidence,
    calculate_commitment_confidence
)
from app.services.heuristic_analysis_service import analyze_transcript_heuristics


def test_clamp_confidence_bounds():
    assert clamp_confidence(1.5) == 1.0
    assert clamp_confidence(-0.5) == 0.0
    assert clamp_confidence(0.754) == 0.75
    assert clamp_confidence(None, default=0.5) == 0.5
    assert clamp_confidence("invalid", default=0.6) == 0.6


def test_heuristic_confidence_zero_categories():
    # Plain text with no recognized sales categories
    conf = calculate_heuristic_confidence(categories_matched=0, signal_count=0, content_length=40)
    assert 0.0 <= conf <= 0.35

    res = analyze_transcript_heuristics("Quick check on the weather outside.")
    assert res.confidence < 0.45


def test_heuristic_confidence_one_category():
    conf = calculate_heuristic_confidence(categories_matched=1, signal_count=1, content_length=100)
    assert 0.45 <= conf <= 0.60


def test_heuristic_confidence_two_categories():
    conf = calculate_heuristic_confidence(categories_matched=2, signal_count=3, content_length=300)
    assert 0.65 <= conf <= 0.80


def test_heuristic_confidence_multiple_categories():
    conf = calculate_heuristic_confidence(categories_matched=4, signal_count=6, content_length=500)
    assert 0.80 <= conf <= 0.98

    # Rich sales conversation
    rich_text = "We have $50,000 budget approved. Main pain point is manual CRM logging. Salesforce is a competitor. We need SOC2 compliance and will review proposal next week."
    res = analyze_transcript_heuristics(rich_text)
    assert res.confidence >= 0.80
    assert 0.0 <= res.confidence <= 1.0


def test_composite_confidence_blending():
    # LLM reports 0.95, but zero empirical signals found
    blended_low = calculate_composite_confidence(llm_reported_conf=0.95, evidence_count=0, content_length=50)
    assert blended_low < 0.70  # Model's self-report is discounted by lack of evidence

    # LLM reports 0.70, with 5 empirical signals found in long context
    blended_high = calculate_composite_confidence(llm_reported_conf=0.70, evidence_count=5, content_length=600)
    assert blended_high >= 0.80
    assert 0.0 <= blended_high <= 1.0


def test_commitment_confidence():
    conf_full = calculate_commitment_confidence(has_action=True, has_owner=True, has_due_date=True, has_evidence=True)
    conf_partial = calculate_commitment_confidence(has_action=True, has_owner=False, has_due_date=False, has_evidence=False)
    assert conf_full > conf_partial
    assert 0.0 <= conf_full <= 1.0
    assert 0.0 <= conf_partial <= 1.0
