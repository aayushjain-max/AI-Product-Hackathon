import asyncio
import json
import os
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models.call import Call, CallSentiment
from app.models.prospect import Prospect, PipelineStage
from app.models.prospect_file import ProspectFile
from app.models.activity import Activity, ActivityType, ActivityStatus
from app.models.commitment import Commitment, CommitmentOwner, CommitmentStatus
from app.services.conversation_analysis_service import analyze_conversation
from app.services.document_extraction_service import extract_document_text
from app.ai.priority import calculate_lead_priority, recalculate_prospect_score
from app.ai.summary import update_prospect_rolling_memory
from app.ai.follow_up_agent import follow_up_agent
from app.services.transcription_service import (
    transcription_service,
    TranscriptionError,
    TranscriptionUnavailableError,
    ALLOWED_AUDIO_EXTENSIONS
)

logger = logging.getLogger("crm.process_call")
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")


def _resolve_disk_path(file_path: str) -> str:
    """Resolves URL / database file path to an actual filesystem path."""
    if not file_path:
        return ""
    if os.path.exists(file_path):
        return os.path.abspath(file_path)
    
    clean_path = file_path.lstrip("/").replace("\\", "/")
    if clean_path.startswith("uploads/"):
        relative_part = clean_path[len("uploads/"):]
        candidate = os.path.join(UPLOAD_DIR, relative_part)
        if os.path.exists(candidate):
            return os.path.abspath(candidate)
    
    candidate = os.path.join(UPLOAD_DIR, clean_path)
    if os.path.exists(candidate):
        return os.path.abspath(candidate)
    
    if os.path.exists(clean_path):
        return os.path.abspath(clean_path)
        
    return os.path.abspath(candidate)


def _parse_commitment_due_date(due_val: Any, now: datetime) -> Optional[datetime]:
    """
    Deterministically resolves a due date from structured or string inputs.
    Returns None if no explicit date/timeframe was indicated in the source text.
    NEVER silently invents 'tomorrow'.
    """
    if due_val is None:
        return None

    if isinstance(due_val, datetime):
        return due_val

    if not isinstance(due_val, str) or not due_val.strip():
        return None

    val = due_val.strip().lower()

    # ISO Format parsing
    try:
        return datetime.fromisoformat(due_val.replace("Z", "+00:00")).replace(tzinfo=None)
    except Exception:
        pass

    # Relative text expressions
    if "today" in val or "eod" in val or "end of day" in val:
        return now.replace(hour=18, minute=0, second=0, microsecond=0)
    elif "tomorrow" in val or "24 hour" in val or "24h" in val:
        return now + timedelta(days=1)
    elif "in 2 days" in val or "48 hour" in val or "48h" in val or "2 days" in val:
        return now + timedelta(days=2)
    elif "in 3 days" in val or "3 days" in val or "72 hour" in val:
        return now + timedelta(days=3)
    elif "friday" in val:
        days_ahead = (4 - now.weekday()) % 7
        if days_ahead == 0:
            days_ahead = 7
        return now + timedelta(days=days_ahead)
    elif "next week" in val or "in a week" in val or "7 days" in val:
        return now + timedelta(days=7)
    elif "next month" in val:
        return now + timedelta(days=30)
    elif "q1" in val or "q2" in val or "q3" in val or "q4" in val:
        return now + timedelta(days=60)
    elif "asap" in val or "immediate" in val:
        return now + timedelta(days=1)

    return None


def _save_extracted_commitments(
    db: Session,
    ai_res,
    prospect_id: int,
    organization_id: int,
    user_id: int,
    call_id: Optional[int] = None
) -> List[Commitment]:
    """
    Extracts and stores explicit commitments into the database.
    Distinguishes REAL LLM extraction (source='llm') from heuristic fallback (source='fallback').
    Preserves actual model confidence (or None) and leaves due_date as None when no date is mentioned.
    """
    now = datetime.utcnow()
    is_llm_mode = getattr(ai_res, "analysis_mode", "") == "llm"
    fallback_used = not is_llm_mode or bool(getattr(ai_res, "fallback_reason", None))
    extraction_source = "llm" if is_llm_mode and not fallback_used else "fallback"

    commits_to_create = []
    
    # Check for structured extraction
    raw_structured = getattr(ai_res, "structured_commitments", None) or []
    if isinstance(raw_structured, list) and len(raw_structured) > 0:
        for item in raw_structured:
            if isinstance(item, dict):
                commits_to_create.append({
                    "action": item.get("action") or item.get("title") or "Follow-up commitment",
                    "owner": item.get("owner", "sales_rep"),
                    "due_date_str": item.get("due_date_str") or item.get("due_date"),
                    "confidence": float(item["confidence"]) if item.get("confidence") is not None else getattr(ai_res, "confidence", None),
                    "evidence": item.get("evidence"),
                    "extraction_source": item.get("extraction_source") or extraction_source
                })
    
    # Fallback to string list if structured extraction was unavailable
    if not commits_to_create:
        raw_list = getattr(ai_res, "commitments", None) or getattr(ai_res, "important_commitments", None) or []
        if isinstance(raw_list, list) and len(raw_list) > 0:
            for item in raw_list:
                if isinstance(item, dict):
                    action_val = item.get("action") or item.get("title") or ""
                    if not action_val:
                        continue
                    owner_val = item.get("owner") or item.get("actor") or "sales_rep"
                    due_val = item.get("due_date_str") or item.get("due_date") or item.get("deadline")
                    commits_to_create.append({
                        "action": str(action_val).strip(),
                        "owner": "prospect" if any(k in str(owner_val).lower() for k in ["prospect", "client", "customer"]) else "sales_rep",
                        "due_date_str": due_val,
                        "confidence": float(item["confidence"]) if item.get("confidence") is not None else getattr(ai_res, "confidence", None),
                        "evidence": item.get("evidence") or str(action_val),
                        "extraction_source": item.get("extraction_source") or extraction_source
                    })
                elif isinstance(item, str) and item.strip():
                    c_clean = item.strip()
                    c_lower = c_clean.lower()
                    detected_date_str = None
                    if "tomorrow" in c_lower or "24h" in c_lower:
                        detected_date_str = "tomorrow"
                    elif "next week" in c_lower:
                        detected_date_str = "next week"
                    elif "friday" in c_lower:
                        detected_date_str = "friday"
                    elif "48 hour" in c_lower or "2 days" in c_lower:
                        detected_date_str = "in 48 hours"

                    fallback_conf = getattr(ai_res, "confidence", None)
                    commits_to_create.append({
                        "action": c_clean,
                        "owner": "prospect" if ("prospect" in c_lower or "client" in c_lower or "they will" in c_lower or "customer" in c_lower) else "sales_rep",
                        "due_date_str": detected_date_str,
                        "confidence": fallback_conf,
                        "evidence": c_clean,
                        "extraction_source": "fallback"
                    })

    created_commitments: List[Commitment] = []

    for item in commits_to_create:
        action_text = str(item.get("action", "Follow-up commitment")).strip()
        if not action_text:
            continue

        owner_str = str(item.get("owner", "sales_rep")).lower()
        owner_enum = CommitmentOwner.PROSPECT if "prospect" in owner_str or "client" in owner_str else CommitmentOwner.SALES_REP
        due_date = _parse_commitment_due_date(item.get("due_date_str"), now)
        source_mode = item.get("extraction_source") or extraction_source
        confidence_val = item.get("confidence")
        if confidence_val is not None:
            try:
                confidence_val = float(confidence_val)
            except (ValueError, TypeError):
                confidence_val = None

        existing = db.query(Commitment).filter(
            Commitment.prospect_id == prospect_id,
            Commitment.action == action_text,
            Commitment.status.in_([CommitmentStatus.PENDING, CommitmentStatus.DUE_SOON, CommitmentStatus.OVERDUE])
        ).first()

        if not existing:
            commit = Commitment(
                organization_id=organization_id,
                prospect_id=prospect_id,
                user_id=user_id,
                call_id=call_id,
                title=action_text,
                action=action_text,
                owner=owner_enum.value if hasattr(owner_enum, 'value') else owner_enum,
                source="call" if call_id else "document",
                source_type="call" if call_id else "document",
                extraction_source=source_mode,
                source_id=str(call_id) if call_id else None,
                source_timestamp=now,
                due_date=due_date,
                status=CommitmentStatus.PENDING,
                confidence=confidence_val,
                evidence=item.get("evidence") or action_text
            )
            db.add(commit)
            created_commitments.append(commit)
        else:
            existing.extraction_source = source_mode
            if confidence_val is not None:
                existing.confidence = confidence_val
            if due_date is not None:
                existing.due_date = due_date
            created_commitments.append(existing)

    db.commit()

    logger.info(
        "[COMMITMENT_EXTRACTION] source=%s success=%s parse_success=%s commitments_found=%d fallback_used=%s (prospect_id=%d, call_id=%s)",
        extraction_source,
        True,
        bool(raw_structured),
        len(commits_to_create),
        fallback_used,
        prospect_id,
        call_id
    )

    return created_commitments


async def process_prospect_file_pipeline(
    file_id: int,
    selected_model: Optional[str] = None,
    allow_fallback: bool = False
):
    """
    Executes the truthful end-to-end processing pipeline for an uploaded call recording or document:
    1. uploaded -> processing
    2. Extraction (Real Speech-to-Text for Audio, Real text extraction for PDF/DOCX/XLSX/TXT)
    3. Analyzing (Unified Conversation Intelligence with LLM-First and Heuristic Fallback)
    4. Saving explicit commitments
    5. Updating Prospect memory, score, priority, next action, last contact
    6. Logging Activity and provenance metadata
    7. Triggering FollowUpAgent re-evaluation
    8. completed
    """
    db: Session = SessionLocal()
    try:
        p_file = db.query(ProspectFile).filter(ProspectFile.id == file_id).first()
        if not p_file:
            logger.error("ProspectFile id=%d not found.", file_id)
            return

        logger.info("Starting processing pipeline for file '%s' (id=%d, model=%s)",
                    p_file.file_name, p_file.id, selected_model or "(default)")
        
        # Step 1: Processing
        p_file.processing_status = "processing"
        p_file.error_message = None
        db.commit()

        disk_path = _resolve_disk_path(p_file.file_path)
        ext = os.path.splitext(p_file.file_name)[1].lower()
        is_audio = ext in ALLOWED_AUDIO_EXTENSIONS or "audio" in (p_file.file_type or "").lower()

        prospect = db.query(Prospect).filter(Prospect.id == p_file.prospect_id).first()
        company_name = prospect.company if prospect else "Client Account"

        content_for_analysis = ""
        duration_seconds = 0
        transcript_quality = "good"
        requires_review = False
        review_reason = None
        # Step 2: Real Extraction & Pipeline Execution
        if is_audio:
            p_file.processing_status = "transcribing"
            db.commit()
            logger.info("Transcribing audio file '%s' (path: %s, model: %s)",
                        p_file.file_name, disk_path, selected_model or "(default)")

            try:
                from app.services.audio_processing_service import audio_processing_service
                p_file.processing_status = "analyzing"
                db.commit()

                res = await audio_processing_service.process_audio(
                    db=db,
                    file_path=disk_path,
                    prospect_id=p_file.prospect_id,
                    user_id=p_file.user_id,
                    organization_id=p_file.organization_id,
                    title=f"Call: {company_name}",
                    file_name=p_file.file_name,
                    prospect_file_id=p_file.id,
                    selected_model=selected_model,
                    allow_fallback=allow_fallback
                )
                logger.info("Audio pipeline completed for file id=%d (call_id=%s)", file_id, res.call.id if res.call else None)
                return

            except (TranscriptionUnavailableError, TranscriptionError, Exception) as trans_err:
                error_msg = f"Transcription failed: {trans_err}"
                logger.error("Transcription failed for file id=%d: %s", file_id, trans_err)
                p_file.processing_status = "failed"
                p_file.error_message = str(trans_err)
                p_file.requires_review = True
                db.commit()
                return

        else:
            # Document Text Extraction Layer (PDF, DOCX, XLSX, TXT, CSV)
            p_file.processing_status = "extracting_text"
            db.commit()
            logger.info("Extracting structured text from document '%s' (path: %s)", p_file.file_name, disk_path)

            doc_res = extract_document_text(disk_path, content_type=p_file.file_type, file_name=p_file.file_name)
            
            if not doc_res.is_supported:
                # Explicitly mark storage-only assets (images, zip, binaries) without faking analysis
                logger.info("File '%s' is storage-only (%s). Marking ready without fake analysis.", p_file.file_name, doc_res.file_type)
                p_file.processing_status = "completed"
                p_file.error_message = doc_res.error or "Storage-only document asset"
                p_file.requires_review = False
                db.commit()
                return

            if doc_res.is_empty or doc_res.error:
                error_msg = doc_res.error or f"Document '{p_file.file_name}' contains no readable text."
                logger.warning("Document text extraction warning for file id=%d: %s", file_id, error_msg)
                p_file.processing_status = "completed"
                p_file.error_message = error_msg
                p_file.requires_review = True
                db.commit()
                return

            content_for_analysis = doc_res.text
            logger.info("Document text extraction succeeded for '%s' (%d chars, %d page(s)/sheet(s))",
                        p_file.file_name, doc_res.extracted_chars, doc_res.page_or_sheet_count)

        if not content_for_analysis or not content_for_analysis.strip():
            content_for_analysis = f"(Empty content for {company_name})"
            requires_review = True
            review_reason = "Empty content with no readable text"

        # Step 3: Analyzing with Unified Intelligence Engine
        p_file.processing_status = "analyzing"
        db.commit()
        analysis_source = "document"
        logger.info("Analyzing %s content for file '%s' with model %s",
                    analysis_source, p_file.file_name, selected_model or "(default)")

        # Pass current prospect state for diffing and historical comparison
        prev_meta = {
            "company": company_name,
            "file_name": p_file.file_name,
            "previous_sentiment": prospect.ai_sentiment if prospect else None,
            "previous_buying_intent": prospect.ai_buying_intent if prospect else None,
            "previous_stage": prospect.stage.value if (prospect and prospect.stage) else None,
            "previous_score": prospect.score if prospect else None,
        }

        ai_res = await analyze_conversation(
            content=content_for_analysis,
            source_type=analysis_source,
            metadata=prev_meta,
            selected_model=selected_model,
            allow_fallback=allow_fallback
        )

        if requires_review:
            ai_res.requires_review = True
            ai_res.review_reason = review_reason

        # Step 4: Create Call record (if audio) or document activity
        db_call_id = None
        if is_audio:
            sent_str = (ai_res.sentiment or "neutral").lower()
            if sent_str == "positive":
                sentiment_enum = CallSentiment.POSITIVE
            elif sent_str == "negative":
                sentiment_enum = CallSentiment.NEGATIVE
            elif sent_str == "mixed":
                sentiment_enum = CallSentiment.MIXED
            else:
                sentiment_enum = CallSentiment.NEUTRAL

            db_call = Call(
                organization_id=p_file.organization_id,
                prospect_id=p_file.prospect_id,
                user_id=p_file.user_id,
                title=f"Call: {company_name}",
                duration_seconds=duration_seconds or 180,
                audio_file_path=p_file.file_path,
                transcript=content_for_analysis,
                ai_summary=ai_res.summary,
                sentiment=sentiment_enum,
                sentiment_score=ai_res.sentiment_score,
                key_objections=json.dumps(ai_res.key_objections or ai_res.objections or []),
                action_items=json.dumps(ai_res.action_items or []),
                key_topics=json.dumps(ai_res.key_topics or ai_res.topics or []),
                customer_pain_points=json.dumps(ai_res.customer_pain_points or ai_res.pain_points or []),
                buyer_intent_signals=json.dumps(ai_res.buyer_intent_signals or ai_res.buying_signals or []),
                recommended_next_action=ai_res.recommended_next_action or ai_res.recommended_follow_up,
                talk_ratio=ai_res.talk_ratio,
                transcript_quality=transcript_quality,
                requires_review=requires_review,
                review_reason=review_reason,
                analysis_mode=ai_res.analysis_mode,
                model=ai_res.model,
                confidence=ai_res.confidence,
                fallback_reason=ai_res.fallback_reason,
                recorded_at=datetime.utcnow()
            )
            db.add(db_call)
            db.commit()
            db.refresh(db_call)
            db_call_id = db_call.id

        # Step 5: Save Explicit Commitments
        _save_extracted_commitments(
            db=db,
            ai_res=ai_res,
            prospect_id=p_file.prospect_id,
            organization_id=p_file.organization_id,
            user_id=p_file.user_id,
            call_id=db_call_id
        )

        # Step 6: Log timeline Activity
        activity_title = f"Call Recording Processed: {company_name}" if is_audio else f"Document Analyzed: {p_file.file_name}"
        activity_type = ActivityType.CALL if is_audio else ActivityType.NOTE
        activity = Activity(
            organization_id=p_file.organization_id,
            prospect_id=p_file.prospect_id,
            user_id=p_file.user_id,
            type=activity_type,
            status=ActivityStatus.COMPLETED,
            title=activity_title,
            description=f"AI Summary: {ai_res.summary}\n\nKey Objections/Topics: {', '.join((ai_res.key_objections or ai_res.key_topics)[:2]) if (ai_res.key_objections or ai_res.key_topics) else 'None'}",
            source="ai",
            activity_metadata=json.dumps({
                "sentiment": ai_res.sentiment,
                "sentiment_score": ai_res.sentiment_score,
                "deal_outcome": ai_res.deal_outcome,
                "analysis_mode": ai_res.analysis_mode,
                "model": ai_res.model,
                "confidence": ai_res.confidence,
                "objections": ai_res.key_objections,
                "next_action": ai_res.recommended_next_action,
                "commitments_count": len(ai_res.structured_commitments or [])
            }),
            completed_at=datetime.utcnow()
        )
        db.add(activity)

        # Step 7: Update Prospect Multi-Touch Memory, Score, Priority & Next Action
        if prospect:
            prospect.last_contacted_at = datetime.utcnow()
            
            # Update rolling multi-touch memory
            mem, _ = await update_prospect_rolling_memory(
                prospect=prospect,
                new_interaction=f"{analysis_source.title()} ({company_name} - {p_file.file_name}): {content_for_analysis[:1000]}",
                source_type=analysis_source,
                selected_model=selected_model,
                allow_fallback=allow_fallback
            )
            prospect.ai_memory = json.dumps(mem.model_dump())
            prospect.ai_summary = mem.summary or ai_res.summary
            prospect.ai_sentiment = ai_res.sentiment
            prospect.deal_outcome = ai_res.deal_outcome
            prospect.change_type = ai_res.change_type
            prospect.change_magnitude = ai_res.change_magnitude
            prospect.sentiment_trend = ai_res.sentiment_trend
            prospect.evidence = json.dumps(ai_res.evidence or [])

            # Update historical sentiment array
            try:
                hist_sent = json.loads(prospect.sentiment_history) if prospect.sentiment_history else []
            except Exception:
                hist_sent = []
            hist_sent.append({
                "sentiment": ai_res.sentiment,
                "sentiment_score": ai_res.sentiment_score,
                "timestamp": datetime.utcnow().isoformat(),
                "source": analysis_source
            })
            prospect.sentiment_history = json.dumps(hist_sent[-20:])

            # Update historical buying intent array
            try:
                hist_intent = json.loads(prospect.buying_intent_history) if prospect.buying_intent_history else []
            except Exception:
                hist_intent = []
            
            if prospect.rep_sentiment and prospect.rep_sentiment.lower() != ai_res.sentiment.lower():
                prospect.sentiment_conflict = True

            # Map intent & signals to prospect state
            is_terminal = ai_res.deal_outcome in ["competitor_selected", "explicit_rejection", "soft_rejection", "budget_lost", "on_hold"] or ai_res.intent in ["rejection", "lost", "unsubscribe", "not_interested"] or ai_res.recommended_stage == PipelineStage.CLOSED_LOST

            if is_terminal:
                prospect.ai_buying_intent = "rejection"
                prospect.stage = PipelineStage.CLOSED_LOST
            elif ai_res.deal_outcome in ["drastic_positive", "closed_won"] or ai_res.intent == "ready_to_buy" or any("budget approved" in s.lower() or "ready to move forward" in s.lower() for s in (ai_res.buyer_intent_signals or [])):
                prospect.ai_buying_intent = "very_high"
                if ai_res.deal_outcome == "closed_won":
                    prospect.stage = PipelineStage.CLOSED_WON
                elif ai_res.recommended_stage:
                    prospect.stage = ai_res.recommended_stage
            elif ai_res.buyer_intent_signals or ai_res.buying_signals:
                prospect.ai_buying_intent = "high"
                if ai_res.recommended_stage and ai_res.recommended_stage != PipelineStage.CLOSED_LOST:
                    prospect.stage = ai_res.recommended_stage

            hist_intent.append({
                "intent": prospect.ai_buying_intent,
                "deal_outcome": ai_res.deal_outcome,
                "timestamp": datetime.utcnow().isoformat(),
                "source": analysis_source
            })
            prospect.buying_intent_history = json.dumps(hist_intent[-20:])

            if ai_res.action_items:
                prospect.next_action = ai_res.action_items[0]
                prospect.next_action_recommendation = ai_res.action_items[0]
                prospect.next_action_source = "ai"
                prospect.next_action_priority = ai_res.follow_up_urgency or "high"
                prospect.next_action_completed = False
            
            # Recalculate Lead Score & Priority (Authoritative Two-Layer Engine)
            recalculate_prospect_score(db, prospect)

            # Re-evaluate FollowUpAgent
            try:
                await follow_up_agent.generate_recommendation(db, prospect)
            except Exception as fe:
                logger.warning("FollowUpAgent evaluation after file processing: %s", fe)

        # Step 8: Persist extraction & analysis on ProspectFile and mark completed
        p_file.extracted_text = content_for_analysis
        p_file.analysis_json = json.dumps(ai_res.model_dump())
        p_file.commitments_json = json.dumps(ai_res.structured_commitments or [])
        p_file.evidence_json = json.dumps(ai_res.evidence or [])
        p_file.summary = ai_res.summary
        p_file.sentiment = ai_res.sentiment
        p_file.buying_intent = prospect.ai_buying_intent if prospect else ai_res.intent
        p_file.deal_outcome = ai_res.deal_outcome
        p_file.next_best_action = ai_res.recommended_next_action
        p_file.objections_json = json.dumps(ai_res.key_objections or ai_res.objections or [])
        p_file.processing_status = "completed"
        db.commit()
        logger.info("File processing pipeline completed successfully for file id=%d, prospect id=%d", file_id, p_file.prospect_id)

    except Exception as e:
        logger.error("File processing pipeline failed for file id=%d: %s", file_id, e, exc_info=True)
        try:
            p_file = db.query(ProspectFile).filter(ProspectFile.id == file_id).first()
            if p_file:
                p_file.processing_status = "failed"
                p_file.error_message = str(e)
                db.commit()
        except Exception:
            pass
    finally:
        db.close()


async def background_process_call(call_id: int):
    """
    Background worker for re-analyzing an existing Call record with real transcript.
    """
    db: Session = SessionLocal()
    try:
        call = db.query(Call).filter(Call.id == call_id).first()
        if not call or not call.transcript:
            return

        logger.info("Re-analyzing call record id=%d", call_id)
        ai_result = await analyze_conversation(call.transcript, source_type="call")
        
        sent_str = (ai_result.sentiment or "neutral").lower()
        if sent_str == "positive":
            sentiment_enum = CallSentiment.POSITIVE
        elif sent_str == "negative":
            sentiment_enum = CallSentiment.NEGATIVE
        elif sent_str == "mixed":
            sentiment_enum = CallSentiment.MIXED
        else:
            sentiment_enum = CallSentiment.NEUTRAL

        call.ai_summary = ai_result.summary
        call.sentiment = sentiment_enum
        call.sentiment_score = ai_result.sentiment_score
        call.talk_ratio = ai_result.talk_ratio
        call.key_objections = json.dumps(ai_result.key_objections or ai_result.objections or [])
        call.action_items = json.dumps(ai_result.action_items or [])
        call.key_topics = json.dumps(ai_result.key_topics or ai_result.topics or [])
        call.customer_pain_points = json.dumps(ai_result.customer_pain_points or ai_result.pain_points or [])
        call.buyer_intent_signals = json.dumps(ai_result.buyer_intent_signals or ai_result.buying_signals or [])
        call.recommended_next_action = ai_result.recommended_next_action or ai_result.recommended_follow_up
        call.analysis_mode = ai_result.analysis_mode
        call.model = ai_result.model
        call.confidence = ai_result.confidence
        call.fallback_reason = ai_result.fallback_reason

        # Save commitments
        _save_extracted_commitments(
            db=db,
            ai_res=ai_result,
            prospect_id=call.prospect_id,
            organization_id=call.organization_id,
            user_id=call.user_id,
            call_id=call.id
        )

        prospect = db.query(Prospect).filter(Prospect.id == call.prospect_id).first()
        if prospect:
            prospect.last_contacted_at = datetime.utcnow()
            if ai_result.action_items:
                prospect.next_action_recommendation = ai_result.action_items[0]
                prospect.next_action = ai_result.action_items[0]
            
            # Update rolling memory
            mem, _ = await update_prospect_rolling_memory(
                prospect=prospect,
                new_interaction=f"Call: {call.transcript[:1000]}",
                source_type="call"
            )
            prospect.ai_memory = json.dumps(mem.model_dump())
            prospect.ai_summary = mem.summary or ai_result.summary
            prospect.ai_sentiment = ai_result.sentiment
            
            if prospect.rep_sentiment and prospect.rep_sentiment.lower() != ai_result.sentiment.lower():
                prospect.sentiment_conflict = True
            
            recalculate_prospect_score(db, prospect)

            # Re-evaluate FollowUpAgent
            try:
                await follow_up_agent.generate_recommendation(db, prospect)
            except Exception:
                pass

        db.commit()
        logger.info("Call record id=%d re-analyzed successfully", call_id)
    except Exception as e:
        logger.error("background_process_call error for id=%d: %s", call_id, e)
    finally:
        db.close()
