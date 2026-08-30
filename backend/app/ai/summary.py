import json
import logging
from typing import List, Optional, Dict, Any, Tuple
from datetime import datetime
from app.ai.client import ai_client
from app.ai.security import format_untrusted_content
from app.ai.confidence import calculate_heuristic_confidence, calculate_composite_confidence, clamp_confidence
from app.models.prospect import Prospect
from app.schemas.ai import ProspectSummaryAIResult, StructuredProspectMemory

logger = logging.getLogger("nexus.ai_summary")


def parse_existing_memory(prospect: Prospect) -> StructuredProspectMemory:
    """Parses existing ai_memory field or extracts initial structure from ai_summary."""
    if prospect.ai_memory:
        try:
            data = json.loads(prospect.ai_memory)
            if isinstance(data, dict):
                return StructuredProspectMemory(
                    current_needs=data.get("current_needs", []),
                    pain_points=data.get("pain_points", []),
                    objections=data.get("objections", []),
                    competitors=data.get("competitors", []),
                    timeline=data.get("timeline"),
                    decision_makers=data.get("decision_makers", []),
                    commitments=data.get("commitments", []),
                    open_questions=data.get("open_questions", []),
                    relationship_status=data.get("relationship_status", "active"),
                    summary=data.get("summary", prospect.ai_summary or "")
                )
        except Exception:
            pass

    return StructuredProspectMemory(
        current_needs=[],
        pain_points=[],
        objections=[],
        competitors=[],
        timeline=None,
        decision_makers=[prospect.title] if prospect.title else [],
        commitments=[],
        open_questions=[],
        relationship_status="active",
        summary=prospect.ai_summary or f"{prospect.first_name} {prospect.last_name} at {prospect.company}"
    )


def update_prospect_memory_heuristics(
    prospect: Prospect,
    new_interaction: str,
    source_type: str = "call",
    fallback_reason: Optional[str] = "LLM_API_KEY_NOT_CONFIGURED"
) -> Tuple[StructuredProspectMemory, ProspectSummaryAIResult]:
    """
    Deterministic multi-touch rolling memory consolidation.
    Combines existing historical context with new interaction while keeping summary bounded.
    """
    prev_mem = parse_existing_memory(prospect)
    lower = new_interaction.lower() if new_interaction else ""

    # Merge pain points
    new_pain_points = list(prev_mem.pain_points)
    if "manual" in lower and "Manual processes" not in new_pain_points:
        new_pain_points.append("Manual data entry and slow turnaround")
    if ("security" in lower or "soc2" in lower) and "Security compliance" not in new_pain_points:
        new_pain_points.append("Security & SOC2 compliance prerequisites")
    if "visibility" in lower and "Pipeline visibility" not in new_pain_points:
        new_pain_points.append("Lack of real-time pipeline visibility")

    # Merge objections
    new_objections = list(prev_mem.objections)
    if ("expensive" in lower or "budget" in lower) and "Budget constraints" not in new_objections:
        new_objections.append("Budget allocation & pricing tiers")
    if "competitor" in lower and "Competitive evaluation" not in new_objections:
        new_objections.append("Competitive evaluation in progress")

    # Merge commitments
    new_commitments = list(prev_mem.commitments)
    if "proposal" in lower and "Send pricing proposal" not in new_commitments:
        new_commitments.append("Sales rep committed to deliver customized proposal")
    if "review" in lower and "Review with team" not in new_commitments:
        new_commitments.append("Prospect committed to review proposal with stakeholders")

    # Keep list lengths bounded (max 5 items each)
    new_pain_points = new_pain_points[:5]
    new_objections = new_objections[:5]
    new_commitments = new_commitments[:5]

    # Executive rolling summary
    company = prospect.company
    stage_name = prospect.stage.value.replace('_', ' ').title()
    summary_text = (
        f"{prospect.first_name} {prospect.last_name} ({company}) is in the {stage_name} stage. "
        f"Key priorities: {', '.join(new_pain_points[:2]) if new_pain_points else 'Enterprise pipeline efficiency'}. "
        f"Active commitments: {', '.join(new_commitments[:2]) if new_commitments else 'Follow up scheduled'}."
    )

    updated_mem = StructuredProspectMemory(
        current_needs=prev_mem.current_needs or [f"Streamline sales operations at {company}"],
        pain_points=new_pain_points,
        objections=new_objections,
        competitors=prev_mem.competitors,
        timeline=prev_mem.timeline,
        decision_makers=prev_mem.decision_makers,
        commitments=new_commitments,
        open_questions=prev_mem.open_questions,
        relationship_status="active",
        summary=summary_text
    )

    health = "Strong" if prospect.score >= 70 else ("Moderate" if prospect.score >= 45 else "At Risk")
    
    dyn_conf = calculate_heuristic_confidence(
        categories_matched=len(new_pain_points) + len(new_objections) + len(new_commitments),
        signal_count=len(new_pain_points) + len(new_commitments),
        content_length=len(new_interaction or "")
    )

    result = ProspectSummaryAIResult(
        executive_summary=summary_text,
        relationship_health=health,
        key_deal_drivers=[
            f"Active deal valued at ${prospect.deal_value:,.2f}",
            f"Stage: {stage_name}",
            f"Persistent multi-touch context across {source_type}s"
        ],
        suggested_next_steps=[
            prospect.next_action_recommendation or "Execute scheduled follow-up",
            "Deliver updated executive materials"
        ],
        structured_memory=updated_mem,
        analysis_mode="heuristic",
        model="crm-deterministic-engine",
        fallback_reason=fallback_reason,
        confidence=dyn_conf,
        timestamp=datetime.utcnow().isoformat()
    )

    return updated_mem, result


async def update_prospect_rolling_memory(
    prospect: Prospect,
    new_interaction: str,
    source_type: str = "call",
    selected_model: Optional[str] = None,
    allow_fallback: bool = False
) -> Tuple[StructuredProspectMemory, ProspectSummaryAIResult]:
    """
    Core memory synthesis engine.
    Combines: previous_memory + new_interaction -> updated_memory + summary.
    """
    prev_mem = parse_existing_memory(prospect)
    formatted_interaction = format_untrusted_content(new_interaction, label=f"new {source_type} interaction")

    prompt = f"""
You are maintaining persistent, rolling multi-touch sales memory for an enterprise CRM account.
Account: {prospect.first_name} {prospect.last_name} at {prospect.company} (Stage: {prospect.stage.value}, Deal Value: ${prospect.deal_value})

Previous Prospect Memory:
{json.dumps(prev_mem.model_dump(), indent=2)}

New Interaction:
{formatted_interaction}

Task:
Synthesize and update the rolling prospect memory.
1. Preserve confirmed needs, historical commitments, prior promises, unresolved objections, and pain points.
2. Incorporate new facts from this interaction without hallucinating or inventing details.
3. Update relationship status and generate an executive rolling summary (2-3 sentences max).
4. Keep lists compact and bounded (max 5 items each).

Return strictly valid JSON with:
- current_needs (list of strings)
- pain_points (list of strings)
- objections (list of strings)
- competitors (list of strings)
- timeline (string or null)
- decision_makers (list of strings)
- commitments (list of strings)
- open_questions (list of strings)
- relationship_status (string: 'Strong', 'Moderate', 'At Risk', 'Advancing')
- summary (string, 2-3 sentence rolling executive summary)
- key_deal_drivers (list of 3 strings)
- suggested_next_steps (list of 2 strings)
- confidence (float 0.0 to 1.0)
"""

    system_prompt = "You are an expert enterprise CRM AI memory engine. Output valid JSON only."

    logger.info("Updating rolling prospect memory for prospect id=%d (%s) with model %s",
                prospect.id, prospect.company, selected_model or "(default)")
    res, mode, model, fallback_reason, raw_conf = await ai_client.generate_json(
        prompt,
        system_prompt=system_prompt,
        selected_model=selected_model,
        allow_fallback=allow_fallback
    )

    if mode == "llm" and res and isinstance(res, dict) and "summary" in res:
        try:
            raw_commits = res.get("commitments") or []
            clean_commits = []
            for c in raw_commits:
                if isinstance(c, dict):
                    actor = c.get("actor") or c.get("owner") or ""
                    action = c.get("action") or c.get("title") or ""
                    clean_commits.append(f"{actor}: {action}" if actor else str(action))
                elif c:
                    clean_commits.append(str(c))

            mem = StructuredProspectMemory(
                current_needs=res.get("current_needs") or [],
                pain_points=res.get("pain_points") or [],
                objections=res.get("objections") or [],
                competitors=res.get("competitors") or [],
                timeline=res.get("timeline"),
                decision_makers=res.get("decision_makers") or [],
                commitments=clean_commits,
                open_questions=res.get("open_questions") or [],
                relationship_status=res.get("relationship_status") or "Advancing",
                summary=res.get("summary", "")
            )

            comp_conf = calculate_composite_confidence(
                llm_reported_conf=raw_conf or res.get("confidence"),
                evidence_count=len(mem.pain_points) + len(mem.commitments),
                content_length=len(new_interaction or "")
            )

            result = ProspectSummaryAIResult(
                executive_summary=mem.summary,
                relationship_health=res.get("relationship_status") or "Strong",
                key_deal_drivers=res.get("key_deal_drivers") or [f"Opportunity committed at ${prospect.deal_value:,.2f}"],
                suggested_next_steps=res.get("suggested_next_steps") or ["Follow up with client"],
                structured_memory=mem,
                analysis_mode="llm",
                model=model,
                fallback_reason=None,
                confidence=comp_conf,
                timestamp=datetime.utcnow().isoformat()
            )

            logger.info("[PROSPECT_MEMORY_UPDATED] Successfully updated rolling memory for prospect id=%d (mode: llm, model: %s)",
                        prospect.id, model)
            return mem, result
        except Exception as e:
            logger.warning("Failed to parse rolling memory LLM output: %s", e)
            fallback_reason = f"PARSE_ERROR: {e}"

    if not allow_fallback and selected_model and selected_model.lower() not in ["heuristic", "deterministic", "rule"]:
        raise RuntimeError(f"Rolling memory update AI failed for provider/model '{model}': {fallback_reason}")

    logger.info("[PROSPECT_MEMORY_UPDATED] Updating rolling memory with heuristic fallback (reason: %s)", fallback_reason)
    return update_prospect_memory_heuristics(prospect, new_interaction, source_type=source_type, fallback_reason=fallback_reason)


def summarize_prospect_heuristics(
    prospect: Prospect,
    activities_summary: Optional[List[str]] = None,
    fallback_reason: Optional[str] = "LLM_API_KEY_NOT_CONFIGURED"
) -> ProspectSummaryAIResult:
    mem, res = update_prospect_memory_heuristics(
        prospect=prospect,
        new_interaction=" ".join(activities_summary or []),
        source_type="crm_activity",
        fallback_reason=fallback_reason
    )
    return res


async def summarize_prospect(
    prospect: Prospect,
    activities_summary: Optional[List[str]] = None,
    selected_model: Optional[str] = None,
    allow_fallback: bool = False
) -> ProspectSummaryAIResult:
    """
    Generates executive CRM summary combining historical memory and recent activities.
    """
    interaction_text = " ".join(activities_summary or []) or f"Account profile for {prospect.first_name} {prospect.last_name} at {prospect.company}."
    mem, res = await update_prospect_rolling_memory(
        prospect=prospect,
        new_interaction=interaction_text,
        source_type="crm_activity",
        selected_model=selected_model,
        allow_fallback=allow_fallback
    )
    return res
