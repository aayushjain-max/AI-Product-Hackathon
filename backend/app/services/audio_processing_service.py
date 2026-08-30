"""
Centralized, production-grade Audio Processing Service for Nexus CRM.
Handles:
  1. Real Speech-to-Text Transcription via TranscriptionService
  2. LLM-first / Heuristic Conversation Intelligence Extraction
  3. Structured Explicit Commitments Extraction
  4. Call & Activity Record Persistence
  5. Multi-touch Prospect Memory, Sentiment & Intent State Synchronization
  6. Authoritative Lead Score & Priority Recalculation
  7. Follow-Up Agent Recommendation Re-evaluation
"""
import os
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session

from app.models.call import Call, CallSentiment
from app.models.prospect import Prospect, PipelineStage
from app.models.activity import Activity, ActivityType, ActivityStatus
from app.models.prospect_file import ProspectFile
from app.services.transcription_service import (
    transcription_service,
    TranscriptionResult,
    TranscriptionError,
    TranscriptionUnavailableError,
    TranscriptionValidationError
)
from app.services.conversation_analysis_service import analyze_conversation
from app.ai.priority import recalculate_prospect_score
from app.ai.summary import update_prospect_rolling_memory
from app.ai.follow_up_agent import follow_up_agent

logger = logging.getLogger("nexus.audio_processing")


class AudioProcessingResult:
    def __init__(
        self,
        status: str,
        transcript: str,
        analysis: Any,
        call: Optional[Call] = None,
        prospect: Optional[Prospect] = None,
        duration_seconds: Optional[float] = None,
        error: Optional[str] = None
    ):
        self.status = status
        self.transcript = transcript
        self.analysis = analysis
        self.call = call
        self.prospect = prospect
        self.duration_seconds = duration_seconds
        self.error = error


class AudioProcessingService:
    """
    Unified Audio Processing Service ensuring all audio upload paths
    execute the exact same robust STT, AI analysis, prospect state update,
    and lead score recalculation.
    """

    async def process_audio(
        self,
        db: Session,
        file_path: str,
        prospect_id: int,
        user_id: int,
        organization_id: int = 1,
        title: Optional[str] = None,
        file_name: Optional[str] = None,
        prospect_file_id: Optional[int] = None,
        existing_call_id: Optional[int] = None,
        selected_model: Optional[str] = None,
        allow_fallback: bool = True
    ) -> AudioProcessingResult:
        """
        Executes the end-to-end audio pipeline:
        Audio -> Validate -> Real STT -> Real Transcript -> AI Conversation Analysis
        -> Commitments -> Prospect State Update -> Lead Score Recalculate -> Persist.
        """
        clean_filename = file_name or os.path.basename(file_path)
        logger.info("[AudioProcessing] file=%s prospect_id=%d org_id=%d user_id=%d model=%s starting...",
                    clean_filename, prospect_id, organization_id, user_id, selected_model or "(default)")

        # 1. Validate audio file
        transcription_service.validate_audio_file(file_path)

        # 2. Real Transcription
        stt_cfg = transcription_service.get_config(selected_model=selected_model)
        logger.info("[AudioProcessing] file=%s status=transcribing provider=%s",
                    clean_filename, stt_cfg["provider"])
        trans_res = await transcription_service.transcribe_audio_file(
            file_path,
            allow_fallback=allow_fallback,
            selected_model=selected_model
        )
        actual_transcript = trans_res.transcript
        duration_seconds = trans_res.duration_seconds
        transcript_quality = trans_res.quality
        requires_review = trans_res.requires_review
        review_reason = "Audio transcript quality is low or inaudible" if requires_review else None

        logger.info("[AudioProcessing] file=%s transcription_complete duration=%ss chars=%d quality=%s",
                    clean_filename, str(duration_seconds), len(actual_transcript), transcript_quality)

        if not actual_transcript or not actual_transcript.strip():
            raise TranscriptionError("Transcription yielded empty content with no speech detected.")

        # 3. AI Conversation Analysis
        logger.info("[AudioProcessing] file=%s status=analyzing prospect_id=%d model=%s",
                    clean_filename, prospect_id, selected_model or "(default)")
        prospect = db.query(Prospect).filter(
            Prospect.id == prospect_id,
            Prospect.organization_id == organization_id
        ).first()

        prev_meta = {
            "company": prospect.company if prospect else "Client Account",
            "file_name": clean_filename,
            "previous_sentiment": prospect.ai_sentiment if prospect else None,
            "previous_buying_intent": prospect.ai_buying_intent if prospect else None,
            "previous_stage": prospect.stage.value if (prospect and prospect.stage) else None,
            "previous_score": prospect.score if prospect else None,
        }

        ai_res = await analyze_conversation(
            content=actual_transcript,
            source_type="call",
            metadata=prev_meta,
            selected_model=selected_model,
            allow_fallback=allow_fallback
        )

        if requires_review:
            ai_res.requires_review = True
            ai_res.review_reason = review_reason

        logger.info("[AudioProcessing] file=%s analysis_complete sentiment=%s deal_outcome=%s intent=%s",
                    clean_filename, ai_res.sentiment, ai_res.deal_outcome, ai_res.intent)

        # 4. Map Call Sentiment Enum
        sent_str = (ai_res.sentiment or "neutral").lower()
        if sent_str == "positive":
            sentiment_enum = CallSentiment.POSITIVE
        elif sent_str == "negative":
            sentiment_enum = CallSentiment.NEGATIVE
        elif sent_str == "mixed":
            sentiment_enum = CallSentiment.MIXED
        else:
            sentiment_enum = CallSentiment.NEUTRAL

        call_title = title or (f"Call: {prospect.company}" if prospect else f"Call Recording ({clean_filename})")

        # 5. Create or update Call record
        db_call = None
        if existing_call_id:
            db_call = db.query(Call).filter(
                Call.id == existing_call_id,
                Call.organization_id == organization_id
            ).first()

        if not db_call:
            # Check if matching call already created for this audio file path to avoid duplicates on retry
            db_call = db.query(Call).filter(
                Call.prospect_id == prospect_id,
                Call.audio_file_path == file_path,
                Call.organization_id == organization_id
            ).first()

        if not db_call:
            db_call = Call(
                organization_id=organization_id,
                prospect_id=prospect_id,
                user_id=user_id,
                title=call_title,
                duration_seconds=int(duration_seconds or 0),
                audio_file_path=file_path,
                recorded_at=datetime.utcnow()
            )
            db.add(db_call)
            db.flush()

        # Update Call record insights
        db_call.title = call_title
        db_call.duration_seconds = int(duration_seconds or db_call.duration_seconds or 0)
        db_call.transcript = actual_transcript
        db_call.ai_summary = ai_res.summary
        db_call.sentiment = sentiment_enum
        db_call.sentiment_score = ai_res.sentiment_score
        db_call.talk_ratio = ai_res.talk_ratio
        db_call.key_objections = json.dumps(ai_res.key_objections or ai_res.objections or [])
        db_call.action_items = json.dumps(ai_res.action_items or [])
        db_call.key_topics = json.dumps(ai_res.key_topics or ai_res.topics or [])
        db_call.customer_pain_points = json.dumps(ai_res.customer_pain_points or ai_res.pain_points or [])
        db_call.buyer_intent_signals = json.dumps(ai_res.buyer_intent_signals or ai_res.buying_signals or [])
        db_call.recommended_next_action = ai_res.recommended_next_action or ai_res.recommended_follow_up
        db_call.transcript_quality = transcript_quality
        db_call.requires_review = requires_review
        db_call.review_reason = review_reason
        db_call.analysis_mode = ai_res.analysis_mode
        db_call.model = ai_res.model
        db_call.confidence = ai_res.confidence
        db_call.fallback_reason = ai_res.fallback_reason
        db.flush()

        # 6. Save Explicit Commitments
        from app.tasks.process_call import _save_extracted_commitments
        _save_extracted_commitments(
            db=db,
            ai_res=ai_res,
            prospect_id=prospect_id,
            organization_id=organization_id,
            user_id=user_id,
            call_id=db_call.id
        )

        # 7. Log Activity Record (idempotent lookup)
        activity_title = f"Call Recording Processed: {prospect.company if prospect else clean_filename}"
        existing_act = db.query(Activity).filter(
            Activity.prospect_id == prospect_id,
            Activity.title == activity_title,
            Activity.organization_id == organization_id
        ).first()

        if not existing_act:
            activity = Activity(
                organization_id=organization_id,
                prospect_id=prospect_id,
                user_id=user_id,
                type=ActivityType.CALL,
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
                    "call_id": db_call.id
                }),
                completed_at=datetime.utcnow()
            )
            db.add(activity)
        else:
            existing_act.description = f"AI Summary: {ai_res.summary}"
            existing_act.activity_metadata = json.dumps({
                "sentiment": ai_res.sentiment,
                "sentiment_score": ai_res.sentiment_score,
                "deal_outcome": ai_res.deal_outcome,
                "analysis_mode": ai_res.analysis_mode,
                "model": ai_res.model,
                "confidence": ai_res.confidence,
                "call_id": db_call.id
            })

        # 8. Update Prospect Multi-Touch Memory, State, Intent, Stage
        if prospect:
            old_score = prospect.score
            prospect.last_contacted_at = datetime.utcnow()

            # Update rolling multi-touch memory
            mem, _ = await update_prospect_rolling_memory(
                prospect=prospect,
                new_interaction=f"Call ({clean_filename}): {actual_transcript[:1000]}",
                source_type="call",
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

            # Update sentiment history
            try:
                hist_sent = json.loads(prospect.sentiment_history) if prospect.sentiment_history else []
            except Exception:
                hist_sent = []
            hist_sent.append({
                "sentiment": ai_res.sentiment,
                "sentiment_score": ai_res.sentiment_score,
                "timestamp": datetime.utcnow().isoformat(),
                "source": "call"
            })
            prospect.sentiment_history = json.dumps(hist_sent[-20:])

            if prospect.rep_sentiment and prospect.rep_sentiment.lower() != ai_res.sentiment.lower():
                prospect.sentiment_conflict = True

            # Map intent & decisive outcomes
            is_terminal_rejection = (
                ai_res.deal_outcome in ["competitor_selected", "explicit_rejection", "soft_rejection", "budget_lost", "on_hold"] or
                ai_res.intent in ["rejection", "lost", "unsubscribe", "not_interested"] or
                ai_res.recommended_stage == PipelineStage.CLOSED_LOST
            )

            if is_terminal_rejection:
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
            elif ai_res.recommended_stage:
                prospect.stage = ai_res.recommended_stage

            # Update buying intent history
            try:
                hist_intent = json.loads(prospect.buying_intent_history) if prospect.buying_intent_history else []
            except Exception:
                hist_intent = []
            hist_intent.append({
                "intent": prospect.ai_buying_intent,
                "deal_outcome": ai_res.deal_outcome,
                "timestamp": datetime.utcnow().isoformat(),
                "source": "call"
            })
            prospect.buying_intent_history = json.dumps(hist_intent[-20:])

            if ai_res.action_items:
                prospect.next_action = ai_res.action_items[0]
                prospect.next_action_recommendation = ai_res.action_items[0]
                prospect.next_action_source = "ai"
                prospect.next_action_priority = ai_res.follow_up_urgency or "high"
                prospect.next_action_completed = False

            # 9. Authoritative Lead Score Recalculation (AFTER all AI extraction & stage updates)
            recalculate_prospect_score(db, prospect)
            logger.info("[AudioProcessing] prospect_id=%d score %s -> %s (priority: %s)",
                        prospect.id, old_score, prospect.score, prospect.priority.value if prospect.priority else "none")

            # 10. Re-evaluate FollowUpAgent
            try:
                await follow_up_agent.generate_recommendation(db, prospect)
            except Exception as fe:
                logger.warning("FollowUpAgent evaluation after audio processing: %s", fe)

        # 11. Update ProspectFile if attached
        if prospect_file_id:
            p_file = db.query(ProspectFile).filter(ProspectFile.id == prospect_file_id).first()
            if p_file:
                p_file.extracted_text = actual_transcript
                p_file.analysis_json = json.dumps(ai_res.model_dump())
                p_file.commitments_json = json.dumps(ai_res.structured_commitments or [])
                p_file.evidence_json = json.dumps(ai_res.evidence or [])
                p_file.summary = ai_res.summary
                p_file.sentiment = ai_res.sentiment
                p_file.buying_intent = prospect.ai_buying_intent if prospect else ai_res.intent
                p_file.deal_outcome = ai_res.deal_outcome
                p_file.next_best_action = ai_res.recommended_next_action
                p_file.objections_json = json.dumps(ai_res.key_objections or ai_res.objections or [])
                p_file.transcription_provider = trans_res.provider
                p_file.transcription_model = trans_res.model
                p_file.transcript_quality = transcript_quality
                p_file.requires_review = requires_review
                p_file.error_message = None
                p_file.processing_status = "completed"

        db.commit()
        db.refresh(db_call)
        if prospect:
            db.refresh(prospect)

        logger.info("[AudioProcessing] Pipeline completed successfully for file=%s prospect_id=%d call_id=%d",
                    clean_filename, prospect_id, db_call.id)

        return AudioProcessingResult(
            status="completed",
            transcript=actual_transcript,
            analysis=ai_res,
            call=db_call,
            prospect=prospect,
            duration_seconds=duration_seconds
        )


audio_processing_service = AudioProcessingService()