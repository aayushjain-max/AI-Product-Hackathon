import pytest
from app.ai.chunking import chunk_text, aggregate_chunk_signals


def test_chunk_text_short():
    short_content = "This is a brief call discussion regarding enterprise pricing."
    chunks = chunk_text(short_content, max_chunk_chars=4000)
    assert len(chunks) == 1
    assert chunks[0] == short_content


def test_chunk_text_long_paragraphs():
    p1 = "Paragraph 1 discussing initial discovery and product requirements. " * 30
    p2 = "Paragraph 2 discussing security concerns and SOC2 compliance. " * 30
    p3 = "Paragraph 3 discussing budget allocation of $50k and contract signing. " * 30

    full_text = f"{p1}\n\n{p2}\n\n{p3}"
    chunks = chunk_text(full_text, max_chunk_chars=1500, max_chunks=5)

    assert len(chunks) > 1
    assert len(chunks) <= 5
    # Verify that content from both the beginning and the end of the text is preserved in chunks
    assert "Paragraph 1" in chunks[0]
    assert "Paragraph 3" in chunks[-1]


def test_aggregate_chunk_signals():
    chunk1_data = {
        "summary": "Initial discussion covered team onboarding requirements.",
        "sentiment": "neutral",
        "sentiment_score": 0.55,
        "topics": ["Team Workflow", "Onboarding"],
        "pain_points": ["Manual CRM data entry"],
        "objections": ["Timeline constraints"],
        "buying_signals": [],
        "commitments": ["Send team onboarding guide"],
        "structured_commitments": [{"action": "Send onboarding guide", "owner": "sales_rep", "confidence": 0.85}],
        "recommended_stage": "contacted"
    }

    chunk2_data = {
        "summary": "Final wrap-up: Client approved $40k budget and requested MSA contract.",
        "sentiment": "positive",
        "sentiment_score": 0.90,
        "topics": ["Contract Terms", "Pricing"],
        "pain_points": ["Manual CRM data entry", "Lack of forecasting visibility"],
        "objections": ["Timeline constraints"],
        "buying_signals": ["Budget approved for $40,000", "Requested MSA contract"],
        "commitments": ["Send MSA contract tomorrow"],
        "structured_commitments": [{"action": "Send MSA contract", "owner": "sales_rep", "due_date_str": "tomorrow", "confidence": 0.95}],
        "recommended_stage": "proposal",
        "recommended_next_action": "Deliver Master Services Agreement"
    }

    aggregated = aggregate_chunk_signals([chunk1_data, chunk2_data])

    assert len(aggregated["topics"]) == 4  # 4 distinct topics
    assert len(aggregated["pain_points"]) == 2  # Deduplicated "Manual CRM data entry" + "Lack of forecasting visibility"
    assert len(aggregated["buying_signals"]) == 2
    assert len(aggregated["commitments"]) == 2
    assert len(aggregated["structured_commitments"]) == 2
    assert aggregated["recommended_stage"] == "proposal"
    assert aggregated["recommended_next_action"] == "Deliver Master Services Agreement"
    assert aggregated["sentiment"] == "positive"
    assert "Initial discussion" in aggregated["summary"]
