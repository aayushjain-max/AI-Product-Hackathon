from typing import Optional, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import or_, func
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.user import User
from app.schemas.prospect import ProspectCreate, ProspectUpdate, PipelineMetrics


def get_prospects(
    db: Session,
    skip: int = 0,
    limit: int = 50,
    search: Optional[str] = None,
    stage: Optional[PipelineStage] = None,
    priority: Optional[PriorityLevel] = None,
    owner_id: Optional[int] = None,
    organization_id: Optional[int] = 1
) -> Tuple[List[Prospect], int]:
    query = db.query(Prospect)

    if organization_id is not None:
        query = query.filter(Prospect.organization_id == organization_id)

    if search:
        search_fmt = f"%{search}%"
        query = query.filter(
            or_(
                Prospect.first_name.ilike(search_fmt),
                Prospect.last_name.ilike(search_fmt),
                Prospect.email.ilike(search_fmt),
                Prospect.company.ilike(search_fmt),
                Prospect.title.ilike(search_fmt)
            )
        )

    if stage:
        query = query.filter(Prospect.stage == stage)

    if priority:
        query = query.filter(Prospect.priority == priority)

    if owner_id:
        query = query.filter(Prospect.owner_id == owner_id)

    total = query.count()
    items = query.order_by(Prospect.updated_at.desc()).offset(skip).limit(limit).all()
    return items, total


def get_prospect_by_id(
    db: Session,
    prospect_id: int,
    organization_id: Optional[int] = None
) -> Optional[Prospect]:
    query = db.query(Prospect).filter(Prospect.id == prospect_id)
    if organization_id is not None:
        query = query.filter(Prospect.organization_id == organization_id)
    return query.first()


def create_prospect(
    db: Session,
    prospect_in: ProspectCreate,
    current_user_id: Optional[int] = None,
    organization_id: Optional[int] = 1,
    is_admin: bool = False
) -> Prospect:
    from app.ai.priority import recalculate_prospect_score

    # Never trust client-supplied owner_id for non-admin requests
    if is_admin and prospect_in.owner_id:
        owner_id = prospect_in.owner_id
    else:
        owner_id = current_user_id

    prospect_data = prospect_in.model_dump()
    prospect_data["owner_id"] = owner_id
    prospect_data["organization_id"] = organization_id or 1

    db_prospect = Prospect(**prospect_data)
    db.add(db_prospect)
    db.flush()

    if not prospect_in.score:
        recalculate_prospect_score(db, db_prospect)

    db.commit()
    db.refresh(db_prospect)
    return db_prospect


def update_prospect(db: Session, prospect: Prospect, prospect_in: ProspectUpdate) -> Prospect:
    from app.ai.priority import recalculate_prospect_score

    old_stage = prospect.stage
    update_data = prospect_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(prospect, field, value)

    # If stage changed, log a PIPELINE_CHANGE activity
    if "stage" in update_data and update_data["stage"] != old_stage:
        from app.models.activity import Activity, ActivityType, ActivityStatus
        import json
        stage_label_old = old_stage.value.replace('_', ' ').title() if old_stage else "Lead"
        stage_label_new = prospect.stage.value.replace('_', ' ').title()
        act = Activity(
            organization_id=prospect.organization_id,
            prospect_id=prospect.id,
            user_id=prospect.owner_id or 1,
            type=ActivityType.PIPELINE_CHANGE,
            title="Pipeline Stage Updated",
            description=f"{stage_label_old} → {stage_label_new}",
            source="system",
            status=ActivityStatus.COMPLETED,
            activity_metadata=json.dumps({"old_stage": str(old_stage), "new_stage": str(prospect.stage)})
        )
        db.add(act)
        db.flush()

    # Recalculate score if scoring factors were updated and score not explicitly pinned
    scoring_fields = {
        "stage", "deal_value", "ai_buying_intent", "ai_sentiment",
        "next_action_due", "next_action_completed", "last_contacted_at"
    }
    if "score" not in update_data and (scoring_fields.intersection(update_data.keys()) or ("stage" in update_data and update_data["stage"] != old_stage)):
        recalculate_prospect_score(db, prospect)

    db.commit()
    db.refresh(prospect)
    return prospect


def delete_prospect(db: Session, prospect: Prospect) -> None:
    db.delete(prospect)
    db.commit()


def get_related_records_for_prospect(
    db: Session,
    prospect_id: int,
    organization_id: Optional[int] = None
):
    from app.models.activity import Activity, ActivityType, ActivityStatus
    from app.models.note import Note
    from app.models.prospect_file import ProspectFile
    from app.schemas.prospect import (
        RelatedCompanyInfo,
        RelatedContact,
        RelatedDeal,
        RelatedMeeting,
        RelatedRecordsResponse
    )

    prospect = get_prospect_by_id(db, prospect_id, organization_id=organization_id)
    if not prospect:
        return None

    # Find other contacts in the same company & organization
    same_company_query = db.query(Prospect).filter(
        Prospect.company.ilike(f"%{prospect.company}%")
    )
    if organization_id is not None:
        same_company_query = same_company_query.filter(Prospect.organization_id == organization_id)
    same_company_prospects = same_company_query.all()

    contacts = []
    total_company_value = 0.0
    for p in same_company_prospects:
        total_company_value += (p.deal_value or 0.0)
        contacts.append(
            RelatedContact(
                id=p.id,
                first_name=p.first_name,
                last_name=p.last_name,
                email=p.email,
                phone=p.phone,
                title=p.title,
                company=p.company,
                stage=p.stage,
                score=p.score,
                priority=p.priority
            )
        )

    company_info = RelatedCompanyInfo(
        name=prospect.company,
        industry=prospect.industry or "Technology",
        total_deal_value=total_company_value or prospect.deal_value,
        active_prospects_count=len(contacts),
        phone=prospect.phone or "+1 (555) 100-2000",
        website=f"https://www.{prospect.company.lower().replace(' ', '')}.com"
    )

    # Associated Deal representation
    probability_map = {
        PipelineStage.LEAD: 20,
        PipelineStage.CONTACTED: 35,
        PipelineStage.QUALIFIED: 60,
        PipelineStage.PROPOSAL: 75,
        PipelineStage.NEGOTIATION: 90,
        PipelineStage.CLOSED_WON: 100,
        PipelineStage.CLOSED_LOST: 0
    }
    deals = [
        RelatedDeal(
            id=prospect.id,
            title=f"Enterprise Opportunity · {prospect.company}",
            deal_value=prospect.deal_value,
            stage=prospect.stage,
            probability=probability_map.get(prospect.stage, 50),
            expected_close="Current Quarter"
        )
    ]

    # Associated Meetings from CRM activities
    meeting_acts = db.query(Activity).filter(
        Activity.prospect_id == prospect.id,
        Activity.type == ActivityType.MEETING
    ).order_by(Activity.due_date.desc().nullslast()).limit(5).all()

    meetings = []
    for m in meeting_acts:
        start_time_str = m.due_date.strftime("%I:%M %p") if m.due_date else "Scheduled"
        meetings.append(
            RelatedMeeting(
                id=f"m-act-{m.id}",
                title=m.title,
                date=m.due_date.strftime("%b %d, %Y") if m.due_date else "Pending Schedule",
                time=start_time_str,
                type="demo" if "demo" in m.title.lower() else "meeting",
                location="CRM Scheduled Meeting",
                meeting_url=None,
                status="confirmed" if (hasattr(m, "status") and m.status in [ActivityStatus.COMPLETED, "completed"]) else "scheduled"
            )
        )

    files_count = db.query(ProspectFile).filter(ProspectFile.prospect_id == prospect.id).count()
    notes_count = db.query(Note).filter(Note.prospect_id == prospect.id).count()
    activities_count = db.query(Activity).filter(Activity.prospect_id == prospect.id).count()

    return RelatedRecordsResponse(
        company=company_info,
        contacts=contacts,
        deals=deals,
        meetings=meetings,
        files_count=files_count,
        notes_count=notes_count,
        activities_count=activities_count
    )


def get_pipeline_metrics(db: Session, organization_id: Optional[int] = 1) -> PipelineMetrics:
    query = db.query(Prospect)
    if organization_id is not None:
        query = query.filter(Prospect.organization_id == organization_id)

    total_prospects = query.count()
    total_deal_value = query.with_entities(func.sum(Prospect.deal_value)).scalar() or 0.0
    avg_score = query.with_entities(func.avg(Prospect.score)).scalar() or 0.0

    # Group by stage across all 7 stages
    stage_counts_query = (
        db.query(
            Prospect.stage,
            func.count(Prospect.id),
            func.sum(Prospect.deal_value)
        )
    )
    if organization_id is not None:
        stage_counts_query = stage_counts_query.filter(Prospect.organization_id == organization_id)
    stage_counts_query = stage_counts_query.group_by(Prospect.stage).all()

    by_stage = {}
    stage_counts = {}
    stage_values = {}
    for stage_enum in PipelineStage:
        val = stage_enum.value
        by_stage[val] = {"count": 0, "deal_value": 0.0}
        stage_counts[val] = 0
        stage_values[val] = 0.0

    for stage_val, count, deal_sum in stage_counts_query:
        key = stage_val.value if hasattr(stage_val, "value") else str(stage_val)
        cnt = count or 0
        d_val = float(deal_sum or 0.0)
        by_stage[key] = {
            "count": cnt,
            "deal_value": d_val
        }
        stage_counts[key] = cnt
        stage_values[key] = d_val

    # Group by priority
    prio_query = db.query(Prospect.priority, func.count(Prospect.id))
    if organization_id is not None:
        prio_query = prio_query.filter(Prospect.organization_id == organization_id)
    priority_counts_query = prio_query.group_by(Prospect.priority).all()

    by_priority = {}
    for prio_enum in PriorityLevel:
        by_priority[prio_enum.value] = 0

    for prio_val, count in priority_counts_query:
        key = prio_val.value if hasattr(prio_val, "value") else str(prio_val)
        by_priority[key] = count or 0

    won_count = stage_counts.get("closed_won", 0)
    conversion_rate = round((won_count / total_prospects * 100), 1) if total_prospects > 0 else 0.0

    # Active pipeline value excludes closed lost
    active_pipeline_value = sum(
        v["deal_value"] for k, v in by_stage.items() if k != "closed_lost"
    )

    return PipelineMetrics(
        total_prospects=total_prospects,
        total_deal_value=float(total_deal_value),
        total_pipeline_value=float(active_pipeline_value),
        average_score=round(float(avg_score), 1),
        average_lead_score=round(float(avg_score), 1),
        by_stage=by_stage,
        stage_counts=stage_counts,
        stage_values=stage_values,
        by_priority=by_priority,
        priority_distribution=by_priority,
        conversion_rate=conversion_rate
    )
