import pytest
from app.ai.cache import AnalysisCache, PROMPT_VERSION


def test_cache_miss_then_hit():
    cache = AnalysisCache()
    cache.clear()

    content = "Discussion about enterprise contract terms for 50 seats."
    analysis_type = "conversation"
    model = "gpt-4o-mini"

    # 1. First lookup -> Miss
    assert cache.get(content, analysis_type, model) is None

    # 2. Store valid result
    data = {
        "summary": "Enterprise contract discussion",
        "sentiment": "positive",
        "analysis_mode": "llm",
        "confidence": 0.91
    }
    stored = cache.set(content, analysis_type, model, data, prompt_version=PROMPT_VERSION)
    assert stored is True

    # 3. Second lookup -> Hit
    cached = cache.get(content, analysis_type, model)
    assert cached is not None
    assert cached["summary"] == "Enterprise contract discussion"


def test_cache_miss_on_different_content():
    cache = AnalysisCache()
    cache.clear()

    content1 = "Discussion 1 regarding sales onboarding."
    content2 = "Discussion 2 regarding technical architecture."
    model = "gpt-4o-mini"

    cache.set(content1, "conversation", model, {"summary": "Summary 1"}, prompt_version=PROMPT_VERSION)

    assert cache.get(content1, "conversation", model) is not None
    assert cache.get(content2, "conversation", model) is None


def test_cache_miss_on_prompt_version_change():
    cache = AnalysisCache()
    cache.clear()

    content = "Discussion regarding pricing discounts."
    model = "gpt-4o-mini"

    cache.set(content, "conversation", model, {"summary": "Old prompt summary"}, prompt_version="v1.0")

    # Lookup with new prompt version v2.1 -> Miss
    assert cache.get(content, "conversation", model, prompt_version="v2.1") is None
    # Lookup with old prompt version v1.0 -> Hit
    assert cache.get(content, "conversation", model, prompt_version="v1.0") is not None


def test_cache_does_not_store_failed_analysis():
    cache = AnalysisCache()
    cache.clear()

    content = "Failing interaction content."
    model = "gpt-4o-mini"

    failed_data = {
        "summary": "",
        "fallback_reason": "OPENAI_HTTP_500",
        "analysis_mode": "heuristic"
    }

    stored = cache.set(content, "conversation", model, failed_data)
    assert stored is False
    assert cache.get(content, "conversation", model) is None
