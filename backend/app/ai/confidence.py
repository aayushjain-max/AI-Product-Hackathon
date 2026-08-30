from typing import Optional, Dict, Any, List


def clamp_confidence(val: Optional[float], default: float = 0.50) -> float:
    """
    Ensures confidence is strictly bounded between 0.0 and 1.0.
    """
    if val is None:
        return default
    try:
        f_val = float(val)
        return max(0.0, min(1.0, round(f_val, 2)))
    except (ValueError, TypeError):
        return default


def calculate_heuristic_confidence(
    categories_matched: int,
    signal_count: int,
    content_length: int,
    is_direct_intent_match: bool = False,
    is_rejection: bool = False
) -> float:
    """
    Derives deterministic confidence empirically from observable evidence:
    - 0 matching signal categories -> very low confidence (0.15 - 0.35)
    - 1 matching category -> low/moderate confidence (0.45 - 0.55)
    - 2 matching categories -> moderate confidence (0.65 - 0.75)
    - 3+ independent categories -> high confidence (0.80 - 0.94)

    Takes into account text length and direct unambiguous pattern matches (e.g. rejection or explicit buying confirmation).
    """
    if is_rejection or is_direct_intent_match:
        base = 0.88 if is_rejection else 0.84
        if signal_count > 1:
            base += 0.05
        return clamp_confidence(base)

    if categories_matched <= 0:
        conf = 0.25 if content_length > 50 else 0.15
        if signal_count > 0:
            conf += 0.05
        return clamp_confidence(conf)

    elif categories_matched == 1:
        conf = 0.48
        if signal_count >= 2:
            conf += 0.05
        if content_length > 200:
            conf += 0.03
        return clamp_confidence(conf)

    elif categories_matched == 2:
        conf = 0.68
        if signal_count >= 3:
            conf += 0.06
        if content_length > 200:
            conf += 0.03
        return clamp_confidence(conf)

    else:  # 3 or more matching categories
        conf = 0.82
        extra = min(0.12, (categories_matched - 3) * 0.03 + (signal_count * 0.02))
        return clamp_confidence(conf + extra)


def calculate_composite_confidence(
    llm_reported_conf: Optional[float],
    evidence_count: int,
    content_length: int,
    is_valid_structure: bool = True
) -> float:
    """
    Combines LLM reported confidence with empirical signal counts and validation outcomes.
    Never blindly trusts self-reported LLM confidence alone.
    """
    raw_llm_conf = clamp_confidence(llm_reported_conf, default=0.70)

    # Calculate empirical evidence weight
    if evidence_count >= 4:
        empirical_conf = 0.90
    elif evidence_count >= 2:
        empirical_conf = 0.75
    elif evidence_count == 1:
        empirical_conf = 0.55
    else:
        empirical_conf = 0.35

    # If structure had validation anomalies, apply penalty
    penalty = 0.15 if not is_valid_structure else 0.0

    # Weighted blend: 40% LLM reported confidence, 60% empirical grounding
    blended = (0.40 * raw_llm_conf) + (0.60 * empirical_conf) - penalty

    # Bonus for rich conversation context
    if content_length > 300 and evidence_count >= 2:
        blended += 0.04

    return clamp_confidence(blended)


def calculate_commitment_confidence(
    has_action: bool,
    has_owner: bool,
    has_due_date: bool,
    has_evidence: bool,
    source: str = "llm",
    raw_conf: Optional[float] = None
) -> float:
    """
    Calculates evidence-grounded confidence for a structured commitment.
    """
    base = 0.30
    if has_action:
        base += 0.25
    if has_owner:
        base += 0.15
    if has_evidence:
        base += 0.15
    if has_due_date:
        base += 0.10

    if source == "llm" and raw_conf is not None:
        model_conf = clamp_confidence(raw_conf, default=0.75)
        return clamp_confidence((base * 0.6) + (model_conf * 0.4))

    return clamp_confidence(base)
