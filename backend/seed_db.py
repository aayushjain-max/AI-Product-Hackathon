"""
Database Initializer and Seeder
Populates the CRM database with initial users, prospects, activities, calls, and reminders.
"""
import os
import sys
from datetime import datetime, timedelta

# Add backend directory to sys.path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from app.database import engine, SessionLocal, Base
import app.models
from app.models.user import User, UserRole
from app.models.prospect import Prospect, PipelineStage, PriorityLevel
from app.models.activity import Activity, ActivityType, ActivityStatus
from app.models.call import Call, CallSentiment
from app.models.reminder import Reminder
from app.services.auth_service import get_password_hash


def seed_database():
    print("Creating all database tables...")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        print("Seeding users...")
        hashed_pwd = get_password_hash("admin123")
        
        user_admin = User(
            id=1,
            email="alex.mercer@apexcloud.io",
            hashed_password=hashed_pwd,
            full_name="Alex Mercer",
            role=UserRole.ADMIN,
            is_active=True
        )
        user_rep1 = User(
            id=2,
            email="sarah.chen@apexcloud.io",
            hashed_password=hashed_pwd,
            full_name="Sarah Chen",
            role=UserRole.SALES_REP,
            is_active=True
        )
        user_rep2 = User(
            id=3,
            email="marcus.vance@apexcloud.io",
            hashed_password=hashed_pwd,
            full_name="Marcus Vance",
            role=UserRole.SALES_REP,
            is_active=True
        )
        db.add_all([user_admin, user_rep1, user_rep2])
        db.commit()

        print("Seeding prospects...")
        now = datetime.utcnow()
        prospects = [
            Prospect(
                id=1,
                first_name="Elena",
                last_name="Rostova",
                email="elena.rostova@vanguardfintech.com",
                phone="+1 (415) 890-1244",
                company="Vanguard FinTech",
                title="VP of Revenue Operations",
                industry="Financial Technology",
                deal_value=85000.0,
                stage=PipelineStage.NEGOTIATION,
                score=92,
                priority=PriorityLevel.CRITICAL,
                source="Inbound Enterprise",
                notes="Evaluating enterprise tier for 250 sales reps. Legal reviewing MSA.",
                ai_summary="High-urgency enterprise opportunity with strong executive buy-in. Key focus on SOC2 compliance and automated call summaries.",
                next_action_recommendation="Send final master service agreement and schedule contract signing meeting",
                owner_id=2,
                last_contacted_at=now - timedelta(days=1)
            ),
            Prospect(
                id=2,
                first_name="David",
                last_name="Sterling",
                email="dsterling@nexuslogistics.co",
                phone="+1 (312) 554-9812",
                company="Nexus Logistics",
                title="Chief Operating Officer",
                industry="Supply Chain & Logistics",
                deal_value=45000.0,
                stage=PipelineStage.PROPOSAL,
                score=78,
                priority=PriorityLevel.HIGH,
                source="Outbound Campaign",
                notes="Looking to replace legacy CRM. Demo completed with positive feedback.",
                ai_summary="Qualified prospect with budget allocated for Q3 migration. Requesting custom ERP integration quote.",
                next_action_recommendation="Deliver revised proposal with volume discounts and implementation roadmap",
                owner_id=2,
                last_contacted_at=now - timedelta(days=2)
            ),
            Prospect(
                id=3,
                first_name="Sophia",
                last_name="Kowalski",
                email="sophia@hyperionbiotech.io",
                phone="+1 (617) 420-7731",
                company="Hyperion BioTech",
                title="Director of Commercial Strategy",
                industry="Biotechnology",
                deal_value=62000.0,
                stage=PipelineStage.QUALIFIED,
                score=84,
                priority=PriorityLevel.HIGH,
                source="Partner Referral",
                notes="Needs automated pipeline intelligence for genomics clinical trial sales team.",
                ai_summary="Strong product-market fit. Stakeholders impressed with AI lead scoring and predictive alerts.",
                next_action_recommendation="Coordinate technical architecture review with CTO and Head of Compliance",
                owner_id=3,
                last_contacted_at=now - timedelta(days=3)
            ),
            Prospect(
                id=4,
                first_name="Michael",
                last_name="Chang",
                email="m.chang@solarenergypartners.net",
                phone="+1 (206) 912-3341",
                company="Solar Energy Partners",
                title="Head of Business Development",
                industry="Renewable Energy",
                deal_value=28000.0,
                stage=PipelineStage.CONTACTED,
                score=56,
                priority=PriorityLevel.MEDIUM,
                source="Webinar Attendee",
                notes="Attended AI in Sales webinar. Expressed interest in automated email follow-ups.",
                ai_summary="Mid-market prospect exploring efficiency tools for field sales representatives.",
                next_action_recommendation="Send personalized product overview deck and invite to live demo session",
                owner_id=3,
                last_contacted_at=now - timedelta(days=4)
            ),
            Prospect(
                id=5,
                first_name="Jessica",
                last_name="Alvarez",
                email="jalvarez@quantumsaas.com",
                phone="+1 (512) 781-9920",
                company="Quantum SaaS Labs",
                title="Founder & CEO",
                industry="Cloud Software",
                deal_value=120000.0,
                stage=PipelineStage.CLOSED_WON,
                score=96,
                priority=PriorityLevel.CRITICAL,
                source="Executive Network",
                notes="Signed 3-year enterprise contract with dedicated support and custom integrations.",
                ai_summary="Key strategic account secured. Onboarding kickoff scheduled with customer success team.",
                next_action_recommendation="Deliver customer onboarding welcome packet and provision user seats",
                owner_id=2,
                last_contacted_at=now - timedelta(days=1)
            ),
            Prospect(
                id=6,
                first_name="Thomas",
                last_name="Wright",
                email="twright@orbitalelectronics.com",
                phone="+1 (408) 632-1188",
                company="Orbital Electronics",
                title="Purchasing Director",
                industry="Hardware Manufacturing",
                deal_value=18000.0,
                stage=PipelineStage.LEAD,
                score=42,
                priority=PriorityLevel.LOW,
                source="Inbound Web Form",
                notes="Downloaded whitepaper on AI workflow automation.",
                ai_summary="Early stage inquiry evaluating several vendor alternatives.",
                next_action_recommendation="Enroll in automated 4-step nurture email sequence",
                owner_id=3,
                last_contacted_at=now - timedelta(days=6)
            )
        ]
        db.add_all(prospects)
        db.commit()

        print("Seeding activities...")
        activities = [
            Activity(
                id=1,
                prospect_id=1,
                user_id=2,
                type=ActivityType.MEETING,
                status=ActivityStatus.COMPLETED,
                title="Executive Discovery & Security Review",
                description="Walked through platform architecture and SOC2 compliance certifications with Elena and InfoSec lead.",
                completed_at=now - timedelta(days=2)
            ),
            Activity(
                id=2,
                prospect_id=1,
                user_id=2,
                type=ActivityType.MEETING,
                status=ActivityStatus.PENDING,
                title="Final MSA & Pricing Alignment",
                description="Review final contractual terms with procurement director.",
                due_date=now + timedelta(days=2)
            ),
            Activity(
                id=3,
                prospect_id=2,
                user_id=2,
                type=ActivityType.CALL,
                status=ActivityStatus.COMPLETED,
                title="Discovery Call with COO",
                description="Discussed current bottlenecks with legacy CRM and team adoption metrics.",
                completed_at=now - timedelta(days=3)
            ),
            Activity(
                id=4,
                prospect_id=2,
                user_id=2,
                type=ActivityType.EMAIL,
                status=ActivityStatus.COMPLETED,
                title="Sent Custom ROI Model & Proposal",
                description="Delivered detailed spreadsheet modeling 35% time savings across 80 reps.",
                completed_at=now - timedelta(days=2)
            ),
            Activity(
                id=5,
                prospect_id=3,
                user_id=3,
                type=ActivityType.MEETING,
                status=ActivityStatus.COMPLETED,
                title="Technical Deep Dive Demo",
                description="Demonstrated automated call recording and predictive lead scoring in real-time.",
                completed_at=now - timedelta(days=1)
            ),
            Activity(
                id=6,
                prospect_id=5,
                user_id=2,
                type=ActivityType.TASK,
                status=ActivityStatus.COMPLETED,
                title="Finalize Enterprise Agreement Signing",
                description="All counter-signatures collected via DocuSign.",
                completed_at=now - timedelta(days=1)
            ),
            Activity(
                id=7,
                prospect_id=2,
                user_id=2,
                type=ActivityType.MEETING,
                status=ActivityStatus.PENDING,
                title="Custom ERP Migration Scope Demo",
                description="Review custom webhook endpoints and connector architecture.",
                due_date=now + timedelta(hours=3)
            ),
            Activity(
                id=8,
                prospect_id=3,
                user_id=3,
                type=ActivityType.MEETING,
                status=ActivityStatus.PENDING,
                title="Commercial Strategy Review Session",
                description="Coordinate genomics clinical trial sequencing pipeline pilot with CTO.",
                due_date=now + timedelta(days=1, hours=4)
            )
        ]
        db.add_all(activities)
        db.commit()

        print("Seeding calls...")
        calls = [
            Call(
                id=1,
                prospect_id=1,
                user_id=2,
                title="Enterprise Solution Architecture Review",
                duration_seconds=1840,
                transcript="""Sarah: Hi Elena, thanks for joining today. I want to make sure we address all security criteria from your team.
Elena: Thanks Sarah. Our chief concern is data isolation and how your AI handles sensitive transaction records.
Sarah: Completely understand. We deploy dedicated tenant isolation with zero data retention for model training.
Elena: That satisfies our compliance checklist. If the pricing proposal aligns with our $85k budget cap, we are ready to move forward with legal next Tuesday.""",
                ai_summary="High-intent commercial discussion addressing data governance and tenant security. Elena confirmed budget authorization and readiness to proceed with legal contracts.",
                sentiment=CallSentiment.POSITIVE,
                sentiment_score=0.92,
                key_objections='["Data isolation and SOC2 compliance validation", "Budget cap alignment at $85k"]',
                action_items='["Deliver final Master Services Agreement by Monday", "Schedule legal contract review meeting for Tuesday"]',
                talk_ratio=0.38,
                recorded_at=now - timedelta(days=2)
            ),
            Call(
                id=2,
                prospect_id=2,
                user_id=2,
                title="Discovery & Legacy CRM Pain Points",
                duration_seconds=1210,
                transcript="""Sarah: Hello David, great to connect. How is your team currently handling manual logging?
David: It is taking our reps over 2 hours a day. We need something automated. Our main hesitation is the implementation timeline because Q3 is our busiest quarter.
Sarah: Our average enterprise deployment takes under 10 days with automated CSV and API migration.
David: That sounds very reasonable. Can you send over a tailored proposal with implementation milestones?""",
                ai_summary="Productive discovery call identifying major workflow pain points with manual data entry. Prospect requested a detailed proposal and implementation roadmap for Q3.",
                sentiment=CallSentiment.POSITIVE,
                sentiment_score=0.82,
                key_objections='["Implementation timeline risk during busy Q3 quarter"]',
                action_items='["Send revised proposal with milestone roadmap", "Confirm integration details with technical team"]',
                talk_ratio=0.44,
                recorded_at=now - timedelta(days=3)
            ),
            Call(
                id=3,
                prospect_id=3,
                user_id=3,
                title="Biotech Commercial Strategy Pitch",
                duration_seconds=1450,
                transcript="""Marcus: Hi Sophia, thanks for taking time. How is your team currently organizing clinical trial sales prospects?
Sophia: We struggle with lead scoring. Too many unqualified leads slip through, wasting our scientists' time.
Marcus: Nexus automatically scores leads on 14 intent signals and delivers immediate next actions.
Sophia: Excellent! If you can demonstrate the integration with our sequencing pipeline by Friday, we'd like to pilot with 20 seats.""",
                ai_summary="High-potential discussion with biotechnology commercial director. Prospect confirmed need for automated 14-signal lead qualification and agreed to a 20-seat pilot pending pipeline demo.",
                sentiment=CallSentiment.POSITIVE,
                sentiment_score=0.88,
                key_objections='["Technical compatibility with sequencing pipeline"]',
                action_items='["Demonstrate clinical pipeline integration by Friday", "Draft 20-seat pilot onboarding agreement"]',
                talk_ratio=0.42,
                recorded_at=now - timedelta(days=1)
            )
        ]
        db.add_all(calls)
        db.commit()

        print("Seeding reminders...")
        reminders = [
            Reminder(
                id=1,
                user_id=2,
                prospect_id=1,
                title="Follow up on MSA signature with Elena",
                description="Check if procurement and legal team completed counter-signatures.",
                remind_at=now + timedelta(days=1),
                is_completed=False
            ),
            Reminder(
                id=2,
                user_id=2,
                prospect_id=2,
                title="Send updated proposal to David Sterling",
                description="Include discounted multi-year terms.",
                remind_at=now + timedelta(hours=4),
                is_completed=False
            ),
            Reminder(
                id=3,
                user_id=3,
                prospect_id=3,
                title="Confirm technical demo attendees",
                description="Ensure biotech compliance engineer is on the invite.",
                remind_at=now + timedelta(days=2),
                is_completed=False
            )
        ]
        db.add_all(reminders)
        db.commit()

        print("[OK] Database successfully seeded with rich initial CRM records!")

    finally:
        db.close()


if __name__ == "__main__":
    seed_database()
