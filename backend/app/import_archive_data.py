import os
import sys
import json
import hashlib
from datetime import datetime, timedelta
import pandas as pd

# Add backend to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app.database import engine, Base, SessionLocal
from app.models.organization import Organization, Team
from app.models.user import User, UserRole
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.activity import Activity, ActivityType, ActivityStatus
from app.models.call import Call, CallSentiment
from app.models.reminder import Reminder
from app.models.note import Note
from app.models.prospect_file import ProspectFile
from app.models.email_sync import EmailAccount, EmailThread, EmailMessage, EmailProviderType, MessageDirection
from app.models.stale_event import StaleEvent
from app.models.recommendation import Recommendation, RecommendationFeedback, FeedbackStatus
from app.models.notification import NotificationIntegration, NotificationPlatform
from app.models.ai_insight import AIInsight
from app.services.auth_service import get_password_hash

DATA_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '../../data'))

FIRST_NAMES = [
    "Alexander", "Sophia", "Ethan", "Olivia", "Liam", "Emma", "Noah", "Ava", "William", "Isabella",
    "James", "Mia", "Benjamin", "Charlotte", "Lucas", "Amelia", "Henry", "Harper", "Michael", "Evelyn",
    "Daniel", "Abigail", "Matthew", "Emily", "Jackson", "Ella", "David", "Elizabeth", "Joseph", "Camila",
    "Samuel", "Luna", "Sebastian", "Sofia", "Gabriel", "Avery", "Carter", "Mila", "Jayden", "Aria",
    "John", "Scarlett", "Owen", "Penelope", "Dylan", "Layla", "Luke", "Chloe", "Anthony", "Victoria"
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller", "Davis", "Rodriguez", "Martinez",
    "Hernandez", "Lopez", "Gonzalez", "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
    "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark", "Ramirez", "Lewis", "Robinson",
    "Walker", "Young", "Allen", "King", "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores",
    "Green", "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell", "Carter", "Roberts"
]

TITLES = [
    "VP of Sales Operations", "Director of Procurement", "Chief Technology Officer", "Head of IT Infrastructure",
    "Director of Commercial Strategy", "VP of Supply Chain", "Chief Operating Officer", "Purchasing Director",
    "Senior Director of Engineering", "Enterprise Account Lead", "VP of Information Technology", "Head of Business Development",
    "Commercial Operations Director", "Chief Commercial Officer", "Director of Global Sourcing"
]

SECTOR_MAP = {
    "technolgy": "Technology & IT",
    "technology": "Technology & IT",
    "medical": "Healthcare & Medical",
    "software": "Software & SaaS",
    "retail": "Retail & Consumer",
    "marketing": "Marketing & Media",
    "finance": "Financial Services",
    "employment": "Human Resources & Staffing",
    "entertainment": "Media & Entertainment",
    "telecommunications": "Telecommunications",
    "services": "Professional Services"
}

def deterministic_name(opp_id, account_name):
    h = int(hashlib.md5(f"{opp_id}:{account_name}".encode('utf-8')).hexdigest(), 16)
    fn = FIRST_NAMES[h % len(FIRST_NAMES)]
    ln = LAST_NAMES[(h // len(FIRST_NAMES)) % len(LAST_NAMES)]
    title = TITLES[(h // 100) % len(TITLES)]
    return fn, ln, title

def run_import():
    print("=" * 60)
    print("NEXUS CRM - DATASET IMPORT & RE-SEEDING")
    print("=" * 60)

    # 1. Read CSVs
    accounts_df = pd.read_csv(os.path.join(DATA_DIR, 'accounts.csv'))
    products_df = pd.read_csv(os.path.join(DATA_DIR, 'products.csv'))
    teams_df = pd.read_csv(os.path.join(DATA_DIR, 'sales_teams.csv'))
    pipeline_df = pd.read_csv(os.path.join(DATA_DIR, 'sales_pipeline.csv'))

    print(f"Loaded CSVs: {len(accounts_df)} accounts, {len(products_df)} products, {len(teams_df)} team members, {len(pipeline_df)} opportunities.")

    # 2. Reset and Recreate all tables
    print("[1/6] Clearing existing database tables...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        now = datetime.utcnow()

        # 3. Create Organization
        print("[2/6] Creating Organization...")
        org = Organization(
            id=1,
            name="Apex Global Enterprises",
            domain="apexcloud.io",
            settings=json.dumps({"currency": "USD", "timezone": "America/New_York", "version": "2.0"})
        )
        db.add(org)
        db.commit()

        # 4. Create Managers, Teams, and Sales Reps
        print("[3/6] Creating Teams and Users...")
        manager_groups = teams_df.groupby(['manager', 'regional_office']).groups.keys()
        
        teams_map = {}
        manager_user_map = {}
        
        admin_pwd = get_password_hash("admin123")
        rep_pwd = get_password_hash("rep12345")

        # Admin user
        admin_user = User(
            id=1,
            email="alex.mercer@apexcloud.io",
            hashed_password=admin_pwd,
            full_name="Alex Mercer",
            role=UserRole.ADMIN,
            is_active=True,
            organization_id=1,
            team_id=None
        )
        db.add(admin_user)
        db.commit()

        user_id_counter = 2
        team_id_counter = 1

        for mgr_name, reg_office in manager_groups:
            mgr_slug = mgr_name.lower().replace(' ', '.').replace('-', '')
            mgr_email = f"{mgr_slug}@apexcloud.io"
            mgr_user = User(
                id=user_id_counter,
                email=mgr_email,
                hashed_password=admin_pwd,
                full_name=mgr_name,
                role=UserRole.MANAGER,
                is_active=True,
                organization_id=1,
                team_id=None
            )
            db.add(mgr_user)
            db.commit()
            manager_user_map[mgr_name] = mgr_user
            user_id_counter += 1

            team = Team(
                id=team_id_counter,
                organization_id=1,
                name=f"{reg_office} - {mgr_name}",
                description=f"{reg_office} Regional Commercial Sales Division led by {mgr_name}",
                manager_id=mgr_user.id
            )
            db.add(team)
            db.commit()
            teams_map[(mgr_name, reg_office)] = team
            mgr_user.team_id = team.id
            db.commit()
            team_id_counter += 1

        # Sales Reps
        rep_user_map = {}
        for _, row in teams_df.iterrows():
            rep_name = str(row['sales_agent']).strip()
            mgr_name = str(row['manager']).strip()
            reg_office = str(row['regional_office']).strip()
            team = teams_map.get((mgr_name, reg_office))

            rep_slug = rep_name.lower().replace(' ', '.').replace('-', '')
            rep_email = f"{rep_slug}@apexcloud.io"
            rep_user = User(
                id=user_id_counter,
                email=rep_email,
                hashed_password=rep_pwd,
                full_name=rep_name,
                role=UserRole.SALES_REP,
                is_active=True,
                organization_id=1,
                team_id=team.id if team else None
            )
            db.add(rep_user)
            rep_user_map[rep_name] = rep_user
            user_id_counter += 1
        
        db.commit()
        print(f"Created 1 Admin, {len(manager_user_map)} Managers, {len(teams_map)} Teams, and {len(rep_user_map)} Sales Reps.")

        # 5. Build lookup tables for Products and Accounts
        product_prices = {}
        for _, row in products_df.iterrows():
            p_name = str(row['product']).strip()
            price = float(row['sales_price'])
            product_prices[p_name] = price
            product_prices[p_name.replace(' ', '')] = price

        accounts_dict = {}
        for _, row in accounts_df.iterrows():
            acc_name = str(row['account']).strip()
            accounts_dict[acc_name] = {
                "sector": SECTOR_MAP.get(str(row['sector']).lower().strip(), str(row['sector']).title() if pd.notna(row['sector']) else "Technology"),
                "year_established": int(row['year_established']) if pd.notna(row['year_established']) else 2010,
                "revenue": float(row['revenue']) if pd.notna(row['revenue']) else 100.0,
                "employees": int(row['employees']) if pd.notna(row['employees']) else 500,
                "office_location": str(row['office_location']) if pd.notna(row['office_location']) else "United States",
                "subsidiary_of": str(row['subsidiary_of']) if pd.notna(row['subsidiary_of']) else None
            }

        # 6. Import Opportunities / Prospects
        print("[4/6] Processing 8,800 opportunities into prospects...")

        prospect_objects = []
        
        engaging_stages = [
            PipelineStage.QUALIFIED,
            PipelineStage.PROPOSAL,
            PipelineStage.NEGOTIATION,
            PipelineStage.CONTACTED
        ]

        for idx, row in pipeline_df.iterrows():
            opp_id = str(row['opportunity_id']).strip()
            rep_name = str(row['sales_agent']).strip() if pd.notna(row['sales_agent']) else None
            prod_name = str(row['product']).strip() if pd.notna(row['product']) else "GTX Basic"
            raw_acc = str(row['account']).strip() if pd.notna(row['account']) and str(row['account']).strip() != "" else None
            deal_stage_raw = str(row['deal_stage']).strip() if pd.notna(row['deal_stage']) else "Engaging"
            
            if raw_acc and raw_acc in accounts_dict:
                acc_info = accounts_dict[raw_acc]
                company_name = raw_acc
            elif raw_acc:
                company_name = raw_acc
                acc_info = {
                    "sector": "Commercial Technology",
                    "year_established": 2012,
                    "revenue": 250.0,
                    "employees": 650,
                    "office_location": "United States",
                    "subsidiary_of": None
                }
            else:
                company_name = f"Enterprise Account ({opp_id})"
                acc_info = {
                    "sector": "Enterprise Software",
                    "year_established": 2015,
                    "revenue": 180.0,
                    "employees": 320,
                    "office_location": "United States",
                    "subsidiary_of": None
                }

            first_name, last_name, contact_title = deterministic_name(opp_id, company_name)
            clean_company_slug = ''.join(c for c in company_name.lower() if c.isalnum())[:15] or "enterprise"
            contact_email = f"{first_name.lower()}.{last_name.lower()}@{clean_company_slug}.com"
            contact_phone = f"+1 ({200 + (idx % 700)}) {300 + (idx % 600)}-{1000 + (idx % 9000)}"

            std_price = product_prices.get(prod_name, product_prices.get(prod_name.replace(' ', ''), 4821.0))
            if pd.notna(row['close_value']) and float(row['close_value']) > 0:
                deal_val = float(row['close_value'])
            else:
                deal_val = std_price

            if deal_stage_raw.lower() == 'won':
                stage = PipelineStage.CLOSED_WON
            elif deal_stage_raw.lower() == 'lost':
                stage = PipelineStage.CLOSED_LOST
            elif deal_stage_raw.lower() == 'prospecting':
                stage = PipelineStage.LEAD if (idx % 3 != 0) else PipelineStage.QUALIFIED
            else:
                stage = engaging_stages[idx % len(engaging_stages)]

            owner_user = rep_user_map.get(rep_name)
            owner_id = owner_user.id if owner_user else 1
            team_id = owner_user.team_id if owner_user else 1

            engage_date = None
            if pd.notna(row['engage_date']):
                try:
                    engage_date = datetime.strptime(str(row['engage_date']).strip(), "%Y-%m-%d")
                except Exception:
                    engage_date = now - timedelta(days=(idx % 180) + 10)
            else:
                engage_date = now - timedelta(days=(idx % 180) + 10)

            close_date = None
            if pd.notna(row['close_date']):
                try:
                    close_date = datetime.strptime(str(row['close_date']).strip(), "%Y-%m-%d")
                except Exception:
                    close_date = None

            last_contact = close_date or engage_date or (now - timedelta(days=5))

            if stage == PipelineStage.CLOSED_WON:
                score = min(98, 85 + (idx % 14))
                priority = PriorityLevel.CRITICAL if deal_val >= 5000 else PriorityLevel.HIGH
                sentiment = "positive"
                intent = "very_high"
            elif stage == PipelineStage.CLOSED_LOST:
                score = max(15, 20 + (idx % 20))
                priority = PriorityLevel.LOW
                sentiment = "negative"
                intent = "low"
            elif stage in [PipelineStage.NEGOTIATION, PipelineStage.PROPOSAL]:
                score = min(92, 70 + (idx % 23))
                priority = PriorityLevel.CRITICAL if (score >= 80 or deal_val >= 10000) else PriorityLevel.HIGH
                sentiment = "positive"
                intent = "high"
            elif stage == PipelineStage.QUALIFIED:
                score = 55 + (idx % 25)
                priority = PriorityLevel.HIGH if score >= 70 else PriorityLevel.MEDIUM
                sentiment = "positive" if (idx % 3 != 0) else "neutral"
                intent = "medium"
            else:
                score = 35 + (idx % 30)
                priority = PriorityLevel.MEDIUM if score >= 50 else PriorityLevel.LOW
                sentiment = "neutral"
                intent = "medium" if score >= 50 else "low"

            is_stale = False
            stale_reason_code = None
            stale_reason = None
            stale_severity = None
            stale_evidence = None
            stale_triggered_at = None

            if stage in [PipelineStage.PROPOSAL, PipelineStage.NEGOTIATION, PipelineStage.QUALIFIED, PipelineStage.CONTACTED]:
                days_since = (now - last_contact).days
                if days_since > 25 or (idx % 7 == 0):
                    is_stale = True
                    stale_reason_code = "PROPOSAL_NO_RESPONSE" if stage == PipelineStage.PROPOSAL else "STALLED_ENGAGEMENT"
                    stale_reason = f"No rep touchpoint recorded for {max(7, days_since % 30)} days during {stage.value} phase."
                    stale_severity = "high" if deal_val > 5000 else "medium"
                    stale_evidence = json.dumps({"days_inactive": max(7, days_since % 30), "product": prod_name, "stage": stage.value})
                    stale_triggered_at = now - timedelta(days=2)

            next_action_due = now + timedelta(days=((idx % 5) + 1), hours=(idx % 12))
            if stage == PipelineStage.CLOSED_WON:
                next_action = f"Deliver onboarding package for {prod_name}"
            elif stage == PipelineStage.CLOSED_LOST:
                next_action = f"Nurture opportunity for next renewal cycle"
            elif stage == PipelineStage.NEGOTIATION:
                next_action = f"Finalize contract terms and pricing for {prod_name}"
            elif stage == PipelineStage.PROPOSAL:
                next_action = f"Deliver formal solution proposal & ROI analysis for {prod_name}"
            elif stage == PipelineStage.QUALIFIED:
                next_action = f"Schedule technical deep-dive demo with engineering leads"
            else:
                next_action = f"Conduct initial discovery call & qualify requirement"

            notes = f"Opportunity ID: {opp_id} | Product: {prod_name} | Location: {acc_info['office_location']}"
            if acc_info.get('subsidiary_of'):
                notes += f" | Subsidiary of: {acc_info['subsidiary_of']}"

            ai_summary = f"Commercial opportunity with {company_name} in the {acc_info['sector']} industry. Evaluating {prod_name} with committed budget of ${deal_val:,.2f}."

            p = Prospect(
                id=idx + 1,
                first_name=first_name,
                last_name=last_name,
                email=contact_email,
                phone=contact_phone,
                company=company_name,
                title=contact_title,
                industry=acc_info['sector'],
                deal_value=deal_val,
                stage=stage,
                score=score,
                priority=priority,
                source=f"Sales Pipeline ({prod_name})",
                notes=notes,
                ai_summary=ai_summary,
                next_action_recommendation=f"Recommended: {next_action}",
                next_action=next_action,
                next_action_due=next_action_due,
                next_action_priority="high" if priority in [PriorityLevel.HIGH, PriorityLevel.CRITICAL] else "medium",
                next_action_source="ai",
                next_action_completed=False,
                ai_sentiment=sentiment,
                ai_buying_intent=intent,
                last_contacted_at=last_contact,
                is_stale=is_stale,
                stale_reason_code=stale_reason_code,
                stale_reason=stale_reason,
                stale_severity=stale_severity,
                stale_evidence=stale_evidence,
                stale_triggered_at=stale_triggered_at,
                created_at=engage_date or (now - timedelta(days=90)),
                updated_at=last_contact,
                owner_id=owner_id,
                team_id=team_id,
                organization_id=1
            )
            prospect_objects.append(p)

        print(f"Bulk saving {len(prospect_objects)} prospects...")
        db.bulk_save_objects(prospect_objects)
        db.commit()
        print("Bulk insert of prospects completed successfully.")

        # 7. Create Activities, Calls, Reminders, Notes, and Integrations
        print("[5/6] Generating rich activities, calls, and intelligence records...")
        
        sample_prospect_ids = list(range(1, min(100, len(prospect_objects)) + 1))
        activities = []
        calls = []
        reminders = []
        stale_events = []
        recs = []

        for p_id in sample_prospect_ids:
            p = prospect_objects[p_id - 1]
            
            act1 = Activity(
                organization_id=1,
                prospect_id=p_id,
                user_id=p.owner_id,
                type=ActivityType.MEETING,
                status=ActivityStatus.COMPLETED,
                title=f"Solution Discovery Demo - {p.company}",
                description=f"Walked through platform capabilities for {p.company} executive team.",
                due_date=p.created_at + timedelta(days=2),
                completed_at=p.created_at + timedelta(days=2),
                created_at=p.created_at
            )
            act2 = Activity(
                organization_id=1,
                prospect_id=p_id,
                user_id=p.owner_id,
                type=ActivityType.EMAIL,
                status=ActivityStatus.COMPLETED,
                title="Sent Commercial Proposal & Licensing Spec",
                description=f"Delivered tailored quote and implementation timeline.",
                due_date=p.created_at + timedelta(days=5),
                completed_at=p.created_at + timedelta(days=5),
                created_at=p.created_at + timedelta(days=5)
            )
            activities.extend([act1, act2])

            if p_id <= 20:
                call_obj = Call(
                    id=p_id,
                    organization_id=1,
                    prospect_id=p_id,
                    user_id=p.owner_id,
                    title=f"Commercial Alignment & Scope Review - {p.company}",
                    duration_seconds=1240 + (p_id * 45),
                    audio_file_path=None,
                    transcript=f"Sales Rep: Thanks for joining today. Let us review your requirements for {p.company}.\nClient: Our primary objective is accelerating pipeline velocity with automated lead intelligence.\nSales Rep: We can deploy within 5 business days and integrate with your existing workflows.\nClient: That sounds great. Please send over the revised scope.",
                    ai_summary=f"High-intent sales conversation with {p.first_name} {p.last_name} at {p.company}. Strong interest in AI intelligence and fast onboarding.",
                    sentiment=CallSentiment.POSITIVE if p.score > 60 else CallSentiment.NEUTRAL,
                    sentiment_score=round(p.score / 100.0, 2),
                    key_objections=json.dumps(["Integration timeline verification", "Multi-seat volume licensing"]),
                    action_items=json.dumps([f"Send revised enterprise agreement to {p.email}", "Schedule follow-up with procurement lead"]),
                    talk_ratio=0.42,
                    recorded_at=p.last_contacted_at,
                    created_at=p.last_contacted_at
                )
                calls.append(call_obj)

            if p.stage not in [PipelineStage.CLOSED_WON, PipelineStage.CLOSED_LOST] and p_id <= 30:
                rem = Reminder(
                    organization_id=1,
                    user_id=p.owner_id,
                    prospect_id=p_id,
                    title=f"Follow up with {p.first_name} at {p.company}",
                    description=p.next_action,
                    remind_at=p.next_action_due,
                    is_completed=False,
                    created_at=now
                )
                reminders.append(rem)

            if p.is_stale:
                se = StaleEvent(
                    organization_id=1,
                    prospect_id=p_id,
                    reason_code=p.stale_reason_code or "PROPOSAL_NO_RESPONSE",
                    reason=p.stale_reason or "No follow-up logged in 14 days",
                    severity=p.stale_severity or "high",
                    is_active=True,
                    evidence=p.stale_evidence or json.dumps({"deal_value": p.deal_value, "stage": p.stage.value}),
                    recommended_action=f"Dispatch executive check-in email to {p.first_name} {p.last_name}",
                    triggered_at=p.stale_triggered_at or (now - timedelta(days=1)),
                    analysis_mode="rule_based",
                    model="nexus-rule-engine"
                )
                stale_events.append(se)

            if p_id <= 40:
                rec = Recommendation(
                    organization_id=1,
                    prospect_id=p_id,
                    user_id=p.owner_id,
                    recommendation_type="follow_up_email",
                    action_title=f"Send Milestone Follow-up to {p.company}",
                    action_description=f"Actionable follow-up recommendation for ${p.deal_value:,.2f} opportunity.",
                    urgency="high" if p.priority == PriorityLevel.CRITICAL else "medium",
                    recommended_channel="email",
                    suggested_subject=f"Next steps regarding {p.company} and Apex",
                    suggested_body=f"Hi {p.first_name},\n\nFollowing up on our discussion regarding your {p.industry} initiatives. Let me know if tomorrow works for a quick sync.\n\nBest regards,\nSales Team",
                    analysis_mode="llm",
                    model="gpt-4o-mini",
                    confidence=0.92
                )
                recs.append(rec)

        db.bulk_save_objects(activities)
        db.bulk_save_objects(calls)
        db.bulk_save_objects(reminders)
        db.bulk_save_objects(stale_events)
        db.bulk_save_objects(recs)
        db.commit()

        slack_integ = NotificationIntegration(
            id=1,
            organization_id=1,
            user_id=1,
            platform=NotificationPlatform.SLACK,
            webhook_url="https://example.com/slack-webhook-placeholder",
            channel_name="#crm-daily-intelligence",
            is_enabled=True,
            digest_time="08:30",
            top_n_prospects=5
        )
        teams_integ = NotificationIntegration(
            id=2,
            organization_id=1,
            user_id=1,
            platform=NotificationPlatform.TEAMS,
            webhook_url="https://outlook.office.com/webhook/00000000-0000-0000-0000-000000000000/IncomingWebhook/...",
            channel_name="Sales Executive Team",
            is_enabled=True,
            digest_time="08:30",
            top_n_prospects=5
        )
        db.add_all([slack_integ, teams_integ])
        db.commit()

        print("[6/6] Verified all tables and seeded successfully!")
        
        print("-" * 60)
        print("IMPORT SUMMARY:")
        print(f"Users: {db.query(User).count()}")
        print(f"Teams: {db.query(Team).count()}")
        print(f"Prospects: {db.query(Prospect).count()}")
        print(f"Activities: {db.query(Activity).count()}")
        print(f"Calls: {db.query(Call).count()}")
        print(f"Reminders: {db.query(Reminder).count()}")
        print(f"Stale Events: {db.query(StaleEvent).count()}")
        print(f"Recommendations: {db.query(Recommendation).count()}")
        print("-" * 60)

    except Exception as e:
        db.rollback()
        print(f"ERROR during import: {e}")
        raise
    finally:
        db.close()

if __name__ == '__main__':
    run_import()
