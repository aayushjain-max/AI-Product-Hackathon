import os
from datetime import datetime, timedelta
from sqlalchemy.orm import Session
from app.database import SessionLocal, engine, Base
from app.models.user import User
from app.models.prospect import Prospect
from app.models.commitment import Commitment, CommitmentOwner, CommitmentStatus


def seed_commitments_if_needed(db: Session):
    """
    Seeds initial realistic commitments for demo opportunities if none exist.
    """
    commit_count = db.query(Commitment).count()
    if commit_count > 0:
        return

    now = datetime.utcnow()
    prospects = db.query(Prospect).order_by(Prospect.id.asc()).limit(10).all()
    if not prospects:
        return

    sample_commitments = []
    
    # Prospect 1 (e.g. Acme Corp / Top Account) -> Overdue commitments (Hackathon Demo Scenario)
    p1 = prospects[0]
    sample_commitments.append(Commitment(
        organization_id=p1.organization_id or 1,
        prospect_id=p1.id,
        user_id=p1.owner_id or 1,
        title="Send enterprise pricing",
        action="Send enterprise pricing",
        owner=CommitmentOwner.SALES_REP,
        source="call",
        source_type="call",
        source_id="call_1",
        source_timestamp=now - timedelta(days=3),
        due_date=now - timedelta(days=2),
        status=CommitmentStatus.OVERDUE,
        confidence=0.96,
        evidence=f"Prospect: 'Please send us enterprise pricing and the SOC2 documentation tomorrow.' Rep: 'Absolutely, I\\'ll send those tomorrow.'"
    ))
    sample_commitments.append(Commitment(
        organization_id=p1.organization_id or 1,
        prospect_id=p1.id,
        user_id=p1.owner_id or 1,
        title="Send SOC2 documentation",
        action="Send SOC2 documentation",
        owner=CommitmentOwner.SALES_REP,
        source="call",
        source_type="call",
        source_id="call_1",
        source_timestamp=now - timedelta(days=3),
        due_date=now - timedelta(days=2),
        status=CommitmentStatus.OVERDUE,
        confidence=0.96,
        evidence=f"Prospect: 'Please send us enterprise pricing and the SOC2 documentation tomorrow.' Rep: 'Absolutely, I\\'ll send those tomorrow.'"
    ))

    # Prospect 2 -> Due today commitment
    if len(prospects) > 1:
        p2 = prospects[1]
        sample_commitments.append(Commitment(
            organization_id=p2.organization_id or 1,
            prospect_id=p2.id,
            user_id=p2.owner_id or 1,
            title="Deliver custom ROI calculator",
            action="Deliver custom ROI calculator",
            owner=CommitmentOwner.SALES_REP,
            source_type="email",
            source_id="email_thread_2",
            source_timestamp=now - timedelta(days=1),
            due_date=now + timedelta(hours=6),
            status=CommitmentStatus.DUE_SOON,
            confidence=0.92,
            evidence="Rep: 'I\\'ll follow up with a customized ROI calculator tailored for your headcount today.'"
        ))

    # Prospect 3 -> Prospect commitment pending
    if len(prospects) > 2:
        p3 = prospects[2]
        sample_commitments.append(Commitment(
            organization_id=p3.organization_id or 1,
            prospect_id=p3.id,
            user_id=p3.owner_id or 1,
            title="Review proposal with IT evaluation committee",
            action="Review proposal with IT evaluation committee",
            owner=CommitmentOwner.PROSPECT,
            source_type="call",
            source_id="call_3",
            source_timestamp=now - timedelta(days=2),
            due_date=now + timedelta(days=3),
            status=CommitmentStatus.PENDING,
            confidence=0.89,
            evidence="Prospect: 'We will review the proposal with our technical committee and get back to you by Thursday.'"
        ))

    db.add_all(sample_commitments)
    db.commit()
    print(f"[SEED] Seeded {len(sample_commitments)} initial commitments for Follow-Up Agent.")


def seed_digest_integrations_if_needed(db: Session):
    from app.models.notification import NotificationIntegration, NotificationPlatform
    count = db.query(NotificationIntegration).filter(NotificationIntegration.organization_id == 1).count()
    if count == 0:
        db.add(NotificationIntegration(
            organization_id=1,
            user_id=1,
            platform=NotificationPlatform.SLACK,
            webhook_url="https://example.com/slack-webhook-placeholder",
            channel_name="#sales-leads",
            is_enabled=True,
            digest_time="08:30",
            top_n_prospects=5
        ))
        db.add(NotificationIntegration(
            organization_id=1,
            user_id=1,
            platform=NotificationPlatform.TEAMS,
            webhook_url="https://outlook.office.com/webhook/xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx@xxxxxxxx/IncomingWebhook/xxxxxxxx/xxxxxxxx",
            channel_name="Enterprise Sales Notifications",
            is_enabled=True,
            digest_time="08:30",
            top_n_prospects=5
        ))
        db.commit()


def seed_database_if_needed():
    from app.migrations import run_migrations
    Base.metadata.create_all(bind=engine)
    run_migrations(engine)
    db: Session = SessionLocal()
    try:
        user_count = db.query(User).count()
        prospect_count = db.query(Prospect).count()
        if user_count == 0 or prospect_count < 6:
            print("[SEED] Database has partial/empty dataset. Running full archive dataset import...")
            from app.import_archive_data import run_import
            run_import()
        else:
            # Ensure default admin user exists
            admin = db.query(User).filter(User.email == "alex.mercer@apexcloud.io").first()
            if not admin:
                from app.services.auth_service import get_password_hash
                from app.models.user import UserRole
                admin = User(
                    email="alex.mercer@apexcloud.io",
                    hashed_password=get_password_hash("admin123"),
                    full_name="Alex Mercer",
                    role=UserRole.ADMIN,
                    is_active=True,
                    organization_id=1
                )
                db.add(admin)
                db.commit()
            print(f"[SEED] Database verified with {prospect_count} opportunities and {user_count} users.")
        
        seed_commitments_if_needed(db)
        seed_digest_integrations_if_needed(db)
    finally:
        db.close()
