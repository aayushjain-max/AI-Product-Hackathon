"""
Backwards compatible bridge for call analysis service.
Delegates to unified conversation_analysis_service.
"""
from app.services.conversation_analysis_service import analyze_conversation, analyze_call_transcript
from app.services.heuristic_analysis_service import analyze_transcript_heuristics

__all__ = ["analyze_conversation", "analyze_call_transcript", "analyze_transcript_heuristics"]
