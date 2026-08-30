from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, desc

from app.database import get_db
from app.models.user import User
from app.models.prospect import Prospect, PipelineStage
from app.models.activity import Activity
from app.models.call import Call
from app.models.note import Note
from app.services.auth_service import get_current_user

router = APIRouter(prefix="/search", tags=["Global Search"])


@router.get("")
def global_search(
    q: str = Query(..., min_length=1, description="Search query string"),
    limit: int = Query(6, ge=1, le=20),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
) -> Dict[str, Any]:
    search_term = q.strip()
    search_fmt = f"%{search_term}%"
    org_id = current_user.organization_id

    # 1. Search Prospects & Deals
    prospect_query = db.query(Prospect).filter(
        Prospect.organization_id == org_id,
        or_(
            Prospect.first_name.ilike(search_fmt),
            Prospect.last_name.ilike(search_fmt),
            Prospect.company.ilike(search_fmt),
            Prospect.email.ilike(search_fmt),
            Prospect.phone.ilike(search_fmt),
            Prospect.title.ilike(search_fmt),
            Prospect.industry.ilike(search_fmt),
            Prospect.notes.ilike(search_fmt)
        )
    )

    if search_term.isdigit() and len(search_term) <= 9:
        prospect_query = db.query(Prospect).filter(
            Prospect.organization_id == org_id,
            or_(
                Prospect.id == int(search_term),
                Prospect.first_name.ilike(search_fmt),
                Prospect.last_name.ilike(search_fmt),
                Prospect.company.ilike(search_fmt),
                Prospect.email.ilike(search_fmt),
                Prospect.phone.ilike(search_fmt)
            )
        )

    matched_prospects = prospect_query.order_by(desc(Prospect.score)).limit(limit * 2).all()

    prospect_results = []
    deal_results = []

    for p in matched_prospects:
        stage_str = p.stage.value if hasattr(p.stage, "value") else str(p.stage)
        priority_str = p.priority.value if hasattr(p.priority, "value") else str(p.priority)

        prospect_results.append({
            "id": p.id,
            "name": f"{p.first_name} {p.last_name}",
            "company": p.company,
            "email": p.email,
            "phone": p.phone or "",
            "title": p.title or "Executive",
            "score": p.score,
            "priority": priority_str,
            "stage": stage_str,
            "deal_value": p.deal_value,
            "type": "prospect"
        })

        deal_results.append({
            "id": p.id,
            "deal_name": f"{p.company} — ${(p.deal_value or 0):,.0f} Enterprise Contract",
            "company": p.company,
            "contact": f"{p.first_name} {p.last_name}",
            "deal_value": p.deal_value,
            "stage": stage_str,
            "score": p.score,
            "type": "deal"
        })

    prospect_results = prospect_results[:limit]
    deal_results = deal_results[:limit]

    # 2. Search Activities
    activity_query = db.query(Activity).join(Prospect, Activity.prospect_id == Prospect.id).filter(
        Activity.organization_id == org_id,
        or_(
            Activity.title.ilike(search_fmt),
            Activity.description.ilike(search_fmt),
            Prospect.company.ilike(search_fmt),
            Prospect.first_name.ilike(search_fmt),
            Prospect.last_name.ilike(search_fmt)
        )
    ).order_by(desc(Activity.created_at)).limit(limit).all()

    activity_results = []
    for act in activity_query:
        prospect_name = f"{act.prospect.first_name} {act.prospect.last_name}" if act.prospect else "Account"
        company_name = act.prospect.company if act.prospect else ""
        act_type_str = act.type.value if hasattr(act.type, "value") else str(act.type)
        act_status_str = act.status.value if hasattr(act.status, "value") else str(act.status)
        activity_results.append({
            "id": act.id,
            "title": act.title,
            "description": (act.description or "")[:120],
            "activity_type": act_type_str,
            "status": act_status_str,
            "prospect_id": act.prospect_id,
            "prospect_name": prospect_name,
            "company": company_name,
            "created_at": act.created_at.isoformat() if act.created_at else None,
            "type": "activity"
        })

    # 3. Search Calls
    call_query = db.query(Call).join(Prospect, Call.prospect_id == Prospect.id).filter(
        Call.organization_id == org_id,
        or_(
            Call.title.ilike(search_fmt),
            Call.ai_summary.ilike(search_fmt),
            Call.transcript.ilike(search_fmt),
            Prospect.company.ilike(search_fmt),
            Prospect.first_name.ilike(search_fmt),
            Prospect.last_name.ilike(search_fmt)
        )
    ).order_by(desc(Call.created_at)).limit(limit).all()

    call_results = []
    for c in call_query:
        prospect_name = f"{c.prospect.first_name} {c.prospect.last_name}" if c.prospect else "Contact"
        company_name = c.prospect.company if c.prospect else ""
        sentiment_str = c.sentiment.value if hasattr(c.sentiment, "value") else str(c.sentiment)
        call_results.append({
            "id": c.id,
            "prospect_id": c.prospect_id,
            "prospect_name": prospect_name,
            "company": company_name,
            "title": c.title or "Discovery Call",
            "summary": (c.ai_summary or "Call recorded")[:120],
            "sentiment": sentiment_str,
            "duration_seconds": c.duration_seconds or 0,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "type": "call"
        })

    # 4. Search Notes
    note_query = db.query(Note).join(Prospect, Note.prospect_id == Prospect.id).filter(
        Note.organization_id == org_id,
        or_(
            Note.title.ilike(search_fmt),
            Note.content.ilike(search_fmt),
            Prospect.company.ilike(search_fmt)
        )
    ).order_by(desc(Note.updated_at)).limit(limit).all()

    note_results = []
    for n in note_query:
        prospect_name = f"{n.prospect.first_name} {n.prospect.last_name}" if n.prospect else "Account"
        company_name = n.prospect.company if n.prospect else ""
        note_results.append({
            "id": n.id,
            "prospect_id": n.prospect_id,
            "prospect_name": prospect_name,
            "company": company_name,
            "title": n.title or "Note",
            "content": (n.content or "")[:120],
            "created_at": n.created_at.isoformat() if n.created_at else None,
            "type": "note"
        })

    total_matches = len(prospect_results) + len(deal_results) + len(activity_results) + len(call_results) + len(note_results)

    return {
        "query": search_term,
        "total": total_matches,
        "prospects": prospect_results,
        "deals": deal_results,
        "activities": activity_results,
        "calls": call_results,
        "notes": note_results
    }
