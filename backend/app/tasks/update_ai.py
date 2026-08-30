import logging
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models.prospect import Prospect
from app.ai.summary import summarize_prospect_heuristics

logger = logging.getLogger("crm.tasks")


def update_prospect_ai_insights(prospect_id: int):
    db: Session = SessionLocal()
    try:
        prospect = db.query(Prospect).filter(Prospect.id == prospect_id).first()
        if prospect:
            res = summarize_prospect_heuristics(prospect)
            prospect.ai_summary = res.executive_summary
            db.commit()
    finally:
        db.close()
