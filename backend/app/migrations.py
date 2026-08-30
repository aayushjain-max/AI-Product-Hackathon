import logging
from sqlalchemy import text, inspect
from sqlalchemy.engine import Engine

logger = logging.getLogger("nexus.migrations")


def run_migrations(engine: Engine):
    """
    Auto-migrates schema changes safely (PostgreSQL & SQLite compatible).
    Ensures new columns and tables are created without dropping existing records.
    """
    inspector = inspect(engine)
    existing_tables = inspector.get_table_names()

    # Column additions for 'users'
    if "users" in existing_tables:
        user_columns = [col["name"] for col in inspector.get_columns("users")]
        with engine.begin() as conn:
            if "team_id" not in user_columns:
                logger.info("[Migration] Adding column 'team_id' to users table")
                conn.execute(text("ALTER TABLE users ADD COLUMN team_id INTEGER"))
            if "organization_id" not in user_columns:
                logger.info("[Migration] Adding column 'organization_id' to users table")
                conn.execute(text("ALTER TABLE users ADD COLUMN organization_id INTEGER DEFAULT 1 NOT NULL"))

    # Column additions for 'prospects'
    if "prospects" in existing_tables:
        prospect_columns = [col["name"] for col in inspector.get_columns("prospects")]
        with engine.begin() as conn:
            if "team_id" not in prospect_columns:
                logger.info("[Migration] Adding column 'team_id' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN team_id INTEGER"))
            if "is_stale" not in prospect_columns:
                logger.info("[Migration] Adding column 'is_stale' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN is_stale BOOLEAN DEFAULT 0 NOT NULL"))
            if "stale_reason_code" not in prospect_columns:
                logger.info("[Migration] Adding column 'stale_reason_code' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN stale_reason_code VARCHAR(100)"))
            if "stale_reason" not in prospect_columns:
                logger.info("[Migration] Adding column 'stale_reason' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN stale_reason TEXT"))
            if "stale_severity" not in prospect_columns:
                logger.info("[Migration] Adding column 'stale_severity' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN stale_severity VARCHAR(50) DEFAULT 'high'"))
            if "stale_evidence" not in prospect_columns:
                logger.info("[Migration] Adding column 'stale_evidence' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN stale_evidence TEXT"))
            if "stale_triggered_at" not in prospect_columns:
                logger.info("[Migration] Adding column 'stale_triggered_at' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN stale_triggered_at TIMESTAMP"))
            if "rep_sentiment" not in prospect_columns:
                logger.info("[Migration] Adding column 'rep_sentiment' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN rep_sentiment VARCHAR(50)"))
            if "sentiment_conflict" not in prospect_columns:
                logger.info("[Migration] Adding column 'sentiment_conflict' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN sentiment_conflict BOOLEAN DEFAULT 0 NOT NULL"))
            if "response_status" not in prospect_columns:
                logger.info("[Migration] Adding column 'response_status' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN response_status VARCHAR(50) DEFAULT 'unresolved' NOT NULL"))
            if "ai_memory" not in prospect_columns:
                logger.info("[Migration] Adding column 'ai_memory' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN ai_memory TEXT"))
            if "previous_score" not in prospect_columns:
                logger.info("[Migration] Adding column 'previous_score' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN previous_score INTEGER"))
            if "score_change" not in prospect_columns:
                logger.info("[Migration] Adding column 'score_change' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN score_change INTEGER DEFAULT 0"))
            if "previous_priority" not in prospect_columns:
                logger.info("[Migration] Adding column 'previous_priority' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN previous_priority VARCHAR(50)"))
            if "previous_stage" not in prospect_columns:
                logger.info("[Migration] Adding column 'previous_stage' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN previous_stage VARCHAR(50)"))
            if "previous_sentiment" not in prospect_columns:
                logger.info("[Migration] Adding column 'previous_sentiment' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN previous_sentiment VARCHAR(50)"))
            if "previous_buying_intent" not in prospect_columns:
                logger.info("[Migration] Adding column 'previous_buying_intent' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN previous_buying_intent VARCHAR(50)"))
            if "sentiment_history" not in prospect_columns:
                logger.info("[Migration] Adding column 'sentiment_history' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN sentiment_history TEXT"))
            if "sentiment_trend" not in prospect_columns:
                logger.info("[Migration] Adding column 'sentiment_trend' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN sentiment_trend VARCHAR(50) DEFAULT 'stable'"))
            if "buying_intent_history" not in prospect_columns:
                logger.info("[Migration] Adding column 'buying_intent_history' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN buying_intent_history TEXT"))
            if "deal_outcome" not in prospect_columns:
                logger.info("[Migration] Adding column 'deal_outcome' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN deal_outcome VARCHAR(50)"))
            if "change_type" not in prospect_columns:
                logger.info("[Migration] Adding column 'change_type' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN change_type VARCHAR(50) DEFAULT 'unchanged'"))
            if "change_magnitude" not in prospect_columns:
                logger.info("[Migration] Adding column 'change_magnitude' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN change_magnitude FLOAT DEFAULT 0.0"))
            if "evidence" not in prospect_columns:
                logger.info("[Migration] Adding column 'evidence' to prospects table")
                conn.execute(text("ALTER TABLE prospects ADD COLUMN evidence TEXT"))

    # Column additions & constraint updates for 'activities'
    if "activities" in existing_tables:
        activity_cols = {col["name"]: col for col in inspector.get_columns("activities")}
        with engine.begin() as conn:
            if "organization_id" not in activity_cols:
                conn.execute(text("ALTER TABLE activities ADD COLUMN organization_id INTEGER DEFAULT 1 NOT NULL"))
            
            # In SQLite, if prospect_id is NOT NULL, recreate table to allow NULL prospect_id
            if "prospect_id" in activity_cols and not activity_cols["prospect_id"].get("nullable", True):
                if engine.dialect.name == "sqlite":
                    logger.info("[Migration] Migrating activities table to allow nullable prospect_id")
                    conn.execute(text("""
                        CREATE TABLE IF NOT EXISTS activities_migration_temp (
                            id INTEGER PRIMARY KEY AUTOINCREMENT,
                            organization_id INTEGER DEFAULT 1 NOT NULL,
                            prospect_id INTEGER,
                            user_id INTEGER NOT NULL,
                            type VARCHAR(50) NOT NULL,
                            status VARCHAR(50) NOT NULL,
                            title VARCHAR(255) NOT NULL,
                            description TEXT,
                            source VARCHAR(50) DEFAULT 'manual' NOT NULL,
                            activity_metadata TEXT,
                            due_date TIMESTAMP,
                            completed_at TIMESTAMP,
                            created_at TIMESTAMP NOT NULL,
                            FOREIGN KEY(prospect_id) REFERENCES prospects (id),
                            FOREIGN KEY(user_id) REFERENCES users (id)
                        )
                    """))
                    conn.execute(text("""
                        INSERT INTO activities_migration_temp (id, organization_id, prospect_id, user_id, type, status, title, description, source, activity_metadata, due_date, completed_at, created_at)
                        SELECT id, organization_id, prospect_id, user_id, type, status, title, description, source, activity_metadata, due_date, completed_at, created_at FROM activities
                    """))
                    conn.execute(text("DROP TABLE activities"))
                    conn.execute(text("ALTER TABLE activities_migration_temp RENAME TO activities"))
                    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_activities_id ON activities (id)"))
                    conn.execute(text("CREATE INDEX IF NOT EXISTS ix_activities_organization_id ON activities (organization_id)"))

    # Column additions for 'calls'
    if "calls" in existing_tables:
        call_columns = [col["name"] for col in inspector.get_columns("calls")]
        with engine.begin() as conn:
            if "analysis_mode" not in call_columns:
                logger.info("[Migration] Adding column 'analysis_mode' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN analysis_mode VARCHAR(50) DEFAULT 'llm'"))
            if "model" not in call_columns:
                logger.info("[Migration] Adding column 'model' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN model VARCHAR(100)"))
            if "confidence" not in call_columns:
                logger.info("[Migration] Adding column 'confidence' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN confidence FLOAT DEFAULT 0.90"))
            if "fallback_reason" not in call_columns:
                logger.info("[Migration] Adding column 'fallback_reason' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN fallback_reason VARCHAR(255)"))
            if "key_topics" not in call_columns:
                logger.info("[Migration] Adding column 'key_topics' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN key_topics TEXT"))
            if "customer_pain_points" not in call_columns:
                logger.info("[Migration] Adding column 'customer_pain_points' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN customer_pain_points TEXT"))
            if "buyer_intent_signals" not in call_columns:
                logger.info("[Migration] Adding column 'buyer_intent_signals' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN buyer_intent_signals TEXT"))
            if "recommended_next_action" not in call_columns:
                logger.info("[Migration] Adding column 'recommended_next_action' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN recommended_next_action VARCHAR(255)"))
            if "transcript_quality" not in call_columns:
                logger.info("[Migration] Adding column 'transcript_quality' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN transcript_quality VARCHAR(50) DEFAULT 'good'"))
            if "requires_review" not in call_columns:
                logger.info("[Migration] Adding column 'requires_review' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN requires_review BOOLEAN DEFAULT 0 NOT NULL"))
            if "review_reason" not in call_columns:
                logger.info("[Migration] Adding column 'review_reason' to calls table")
                conn.execute(text("ALTER TABLE calls ADD COLUMN review_reason VARCHAR(255)"))

    # Column additions for 'recommendations'
    if "recommendations" in existing_tables:
        rec_columns = [col["name"] for col in inspector.get_columns("recommendations")]
        with engine.begin() as conn:
            if "follow_up_urgency_score" not in rec_columns:
                logger.info("[Migration] Adding column 'follow_up_urgency_score' to recommendations table")
                conn.execute(text("ALTER TABLE recommendations ADD COLUMN follow_up_urgency_score INTEGER DEFAULT 50 NOT NULL"))
            if "why_now" not in rec_columns:
                logger.info("[Migration] Adding column 'why_now' to recommendations table")
                conn.execute(text("ALTER TABLE recommendations ADD COLUMN why_now TEXT"))
            if "suggested_timing" not in rec_columns:
                logger.info("[Migration] Adding column 'suggested_timing' to recommendations table")
                conn.execute(text("ALTER TABLE recommendations ADD COLUMN suggested_timing VARCHAR(50) DEFAULT 'today' NOT NULL"))
            if "evidence_json" not in rec_columns:
                logger.info("[Migration] Adding column 'evidence_json' to recommendations table")
                conn.execute(text("ALTER TABLE recommendations ADD COLUMN evidence_json TEXT"))
            if "commitments_json" not in rec_columns:
                logger.info("[Migration] Adding column 'commitments_json' to recommendations table")
                conn.execute(text("ALTER TABLE recommendations ADD COLUMN commitments_json TEXT"))
            if "escalation_level" not in rec_columns:
                logger.info("[Migration] Adding column 'escalation_level' to recommendations table")
                conn.execute(text("ALTER TABLE recommendations ADD COLUMN escalation_level INTEGER DEFAULT 0 NOT NULL"))
            if "escalation_message" not in rec_columns:
                logger.info("[Migration] Adding column 'escalation_message' to recommendations table")
                conn.execute(text("ALTER TABLE recommendations ADD COLUMN escalation_message TEXT"))
            if "snoozed_until" not in rec_columns:
                logger.info("[Migration] Adding column 'snoozed_until' to recommendations table")
                conn.execute(text("ALTER TABLE recommendations ADD COLUMN snoozed_until TIMESTAMP"))
            if "status" not in rec_columns:
                logger.info("[Migration] Adding column 'status' to recommendations table")
    # Column additions for 'commitments'
    if "commitments" in existing_tables:
        commit_columns = [col["name"] for col in inspector.get_columns("commitments")]
        with engine.begin() as conn:
            if "call_id" not in commit_columns:
                logger.info("[Migration] Adding column 'call_id' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN call_id INTEGER"))
            if "activity_id" not in commit_columns:
                logger.info("[Migration] Adding column 'activity_id' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN activity_id INTEGER"))
            if "title" not in commit_columns:
                logger.info("[Migration] Adding column 'title' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN title VARCHAR(255) DEFAULT 'Commitment'"))
            if "action" not in commit_columns:
                logger.info("[Migration] Adding column 'action' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN action VARCHAR(255) DEFAULT 'Follow-up'"))
            if "owner" not in commit_columns:
                logger.info("[Migration] Adding column 'owner' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN owner VARCHAR(50) DEFAULT 'sales_rep'"))
            if "source_type" not in commit_columns:
                logger.info("[Migration] Adding column 'source_type' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN source_type VARCHAR(50) DEFAULT 'call'"))
            if "source_id" not in commit_columns:
                logger.info("[Migration] Adding column 'source_id' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN source_id VARCHAR(100)"))
            if "source_timestamp" not in commit_columns:
                logger.info("[Migration] Adding column 'source_timestamp' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN source_timestamp TIMESTAMP"))
            if "due_date" not in commit_columns:
                logger.info("[Migration] Adding column 'due_date' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN due_date TIMESTAMP"))
            if "status" not in commit_columns:
                logger.info("[Migration] Adding column 'status' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN status VARCHAR(50) DEFAULT 'pending'"))
            if "confidence" not in commit_columns:
                logger.info("[Migration] Adding column 'confidence' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN confidence FLOAT DEFAULT 0.95"))
            if "completed_at" not in commit_columns:
                logger.info("[Migration] Adding column 'completed_at' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN completed_at TIMESTAMP"))
            if "extraction_source" not in commit_columns:
                logger.info("[Migration] Adding column 'extraction_source' to commitments table")
                conn.execute(text("ALTER TABLE commitments ADD COLUMN extraction_source VARCHAR(50) DEFAULT 'legacy'"))

    # Column additions for 'recommendation_feedback'
    if "recommendation_feedback" in existing_tables:
        fb_columns = [col["name"] for col in inspector.get_columns("recommendation_feedback")]
        with engine.begin() as conn:
            if "feedback_rating" not in fb_columns:
                logger.info("[Migration] Adding column 'feedback_rating' to recommendation_feedback table")
                conn.execute(text("ALTER TABLE recommendation_feedback ADD COLUMN feedback_rating VARCHAR(50)"))
            if "feedback_reason" not in fb_columns:
                logger.info("[Migration] Adding column 'feedback_reason' to recommendation_feedback table")
                conn.execute(text("ALTER TABLE recommendation_feedback ADD COLUMN feedback_reason VARCHAR(100)"))

    # Column additions for 'prospect_files'
    if "prospect_files" in existing_tables:
        pfile_columns = [col["name"] for col in inspector.get_columns("prospect_files")]
        with engine.begin() as conn:
            if "transcription_provider" not in pfile_columns:
                logger.info("[Migration] Adding column 'transcription_provider' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN transcription_provider VARCHAR(50)"))
            if "transcription_model" not in pfile_columns:
                logger.info("[Migration] Adding column 'transcription_model' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN transcription_model VARCHAR(100)"))
            if "transcript_quality" not in pfile_columns:
                logger.info("[Migration] Adding column 'transcript_quality' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN transcript_quality VARCHAR(50) DEFAULT 'good'"))
            if "requires_review" not in pfile_columns:
                logger.info("[Migration] Adding column 'requires_review' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN requires_review BOOLEAN DEFAULT 0 NOT NULL"))
            if "extracted_text" not in pfile_columns:
                logger.info("[Migration] Adding column 'extracted_text' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN extracted_text TEXT"))
            if "analysis_json" not in pfile_columns:
                logger.info("[Migration] Adding column 'analysis_json' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN analysis_json TEXT"))
            if "commitments_json" not in pfile_columns:
                logger.info("[Migration] Adding column 'commitments_json' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN commitments_json TEXT"))
            if "evidence_json" not in pfile_columns:
                logger.info("[Migration] Adding column 'evidence_json' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN evidence_json TEXT"))
            if "summary" not in pfile_columns:
                logger.info("[Migration] Adding column 'summary' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN summary TEXT"))
            if "sentiment" not in pfile_columns:
                logger.info("[Migration] Adding column 'sentiment' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN sentiment VARCHAR(50)"))
            if "buying_intent" not in pfile_columns:
                logger.info("[Migration] Adding column 'buying_intent' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN buying_intent VARCHAR(50)"))
            if "deal_outcome" not in pfile_columns:
                logger.info("[Migration] Adding column 'deal_outcome' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN deal_outcome VARCHAR(50)"))
            if "next_best_action" not in pfile_columns:
                logger.info("[Migration] Adding column 'next_best_action' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN next_best_action VARCHAR(255)"))
            if "objections_json" not in pfile_columns:
                logger.info("[Migration] Adding column 'objections_json' to prospect_files table")
                conn.execute(text("ALTER TABLE prospect_files ADD COLUMN objections_json TEXT"))

    # Column additions for 'email_threads'
    if "email_threads" in existing_tables:
        thread_columns = [col["name"] for col in inspector.get_columns("email_threads")]
        with engine.begin() as conn:
            if "response_status" not in thread_columns:
                logger.info("[Migration] Adding column 'response_status' to email_threads table")
                conn.execute(text("ALTER TABLE email_threads ADD COLUMN response_status VARCHAR(50) DEFAULT 'unresolved' NOT NULL"))
            if "match_status" not in thread_columns:
                logger.info("[Migration] Adding column 'match_status' to email_threads table")
                conn.execute(text("ALTER TABLE email_threads ADD COLUMN match_status VARCHAR(50) DEFAULT 'matched' NOT NULL"))

    # Column additions for 'email_messages'
    if "email_messages" in existing_tables:
        msg_columns = [col["name"] for col in inspector.get_columns("email_messages")]
        with engine.begin() as conn:
            if "is_analyzed" not in msg_columns:
                logger.info("[Migration] Adding column 'is_analyzed' to email_messages table")
                conn.execute(text("ALTER TABLE email_messages ADD COLUMN is_analyzed BOOLEAN DEFAULT 0 NOT NULL"))

    logger.info("[Migration] Schema migration check completed.")
