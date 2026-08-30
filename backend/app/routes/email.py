from typing import Optional, List
from datetime import datetime
from pydantic import BaseModel, EmailStr
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session


from app.database import get_db
from app.models.user import User
from app.models.email_sync import EmailAccount, EmailThread, EmailMessage, EmailProviderType
from app.services.auth_service import get_current_user
from app.services.email_service import send_email_to_prospect, get_email_templates, sync_account_emails
from app.services.token_encryption import encrypt_token
from app.integrations.email.gmail import gmail_client
from app.integrations.email.outlook import outlook_email_client

router = APIRouter(prefix="/email", tags=["Email Intelligence & Synchronization"])


class SendEmailRequest(BaseModel):
    prospect_id: int
    subject: str
    body: str
    recipient_email: Optional[EmailStr] = None


class ConnectDemoEmailRequest(BaseModel):
    provider: str  # "gmail" | "outlook"
    email_address: Optional[str] = None


class LogDraftOpenedRequest(BaseModel):
    prospect_id: int
    provider: str  # "gmail" | "outlook" | "mailto"
    subject: str
    body: Optional[str] = None
    recipient_email: Optional[str] = None



@router.get("/templates")
def list_email_templates(
    prospect_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_email_templates(prospect_id=prospect_id, db=db)


@router.get("/accounts")
def list_email_accounts(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Lists connected Gmail / Outlook accounts with status (never returns secret tokens).
    """
    accounts = db.query(EmailAccount).filter(
        EmailAccount.user_id == current_user.id,
        EmailAccount.organization_id == current_user.organization_id
    ).all()
    return [
        {
            "id": a.id,
            "provider": a.provider.value,
            "email_address": a.email_address,
            "is_active": a.is_active,
            "sync_status": a.sync_status,
            "last_synced_at": a.last_synced_at.isoformat() if a.last_synced_at else None,
            "error_message": a.error_message
        }
        for a in accounts
    ]


@router.get("/oauth/{provider}/connect")
def connect_email_oauth(
    provider: str,
    current_user: User = Depends(get_current_user)
):
    """
    Returns the OAuth authorization URL for Gmail or Outlook.
    """
    state = f"{current_user.id}:{current_user.organization_id}"
    if provider.lower() == "gmail":
        if not gmail_client.is_configured:
            return {
                "configured": False,
                "provider": "gmail",
                "auth_url": None,
                "message": "Google Client ID and Secret are not configured in environment variables."
            }
        return {
            "configured": True,
            "provider": "gmail",
            "auth_url": gmail_client.get_auth_url(state=state)
        }
    elif provider.lower() == "outlook":
        if not outlook_email_client.is_configured:
            return {
                "configured": False,
                "provider": "outlook",
                "auth_url": None,
                "message": "Microsoft / Outlook Client ID and Secret are not configured in environment variables."
            }
        return {
            "configured": True,
            "provider": "outlook",
            "auth_url": outlook_email_client.get_auth_url(state=state)
        }
    raise HTTPException(status_code=400, detail="Unsupported email provider.")


@router.get("/oauth/{provider}/callback")
async def email_oauth_callback(
    provider: str,
    code: str,
    state: str,
    db: Session = Depends(get_db)
):
    """
    OAuth redirect callback handling token exchange and secure token storage.
    """
    try:
        user_id_str, org_id_str = state.split(":")
        user_id = int(user_id_str)
        org_id = int(org_id_str)
    except Exception:
        user_id, org_id = 1, 1

    if provider.lower() == "gmail":
        token_data = await gmail_client.exchange_code_for_tokens(code)
        access_token = token_data.get("access_token")
        refresh_token = token_data.get("refresh_token")
        profile = await gmail_client.fetch_user_profile(access_token)
        email_addr = profile.get("emailAddress", "user@gmail.com")
        provider_type = EmailProviderType.GMAIL
    elif provider.lower() == "outlook":
        token_data = await outlook_email_client.exchange_code_for_tokens(code)
        access_token = token_data.get("access_token")
        refresh_token = token_data.get("refresh_token")
        profile = await outlook_email_client.fetch_user_profile(access_token)
        email_addr = profile.get("emailAddress", "user@outlook.com")
        provider_type = EmailProviderType.OUTLOOK
    else:
        raise HTTPException(status_code=400, detail="Unsupported provider")

    # Upsert account
    account = db.query(EmailAccount).filter(
        EmailAccount.user_id == user_id,
        EmailAccount.provider == provider_type
    ).first()

    if not account:
        account = EmailAccount(
            organization_id=org_id,
            user_id=user_id,
            provider=provider_type,
            email_address=email_addr,
            encrypted_access_token=encrypt_token(access_token),
            encrypted_refresh_token=encrypt_token(refresh_token) if refresh_token else None,
            sync_status="connected",
            is_active=True
        )
        db.add(account)
    else:
        account.email_address = email_addr
        account.encrypted_access_token = encrypt_token(access_token)
        if refresh_token:
            account.encrypted_refresh_token = encrypt_token(refresh_token)
        account.sync_status = "connected"
        account.is_active = True

    db.commit()
    frontend_base = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
    # Redirect back to settings page
    return RedirectResponse(url=f"{frontend_base}/?tab=settings&email_connected=true")


@router.post("/disconnect/{account_id}")
def disconnect_email_account(
    account_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    account = db.query(EmailAccount).filter(
        EmailAccount.id == account_id,
        EmailAccount.user_id == current_user.id
    ).first()
    if not account:
        raise HTTPException(status_code=404, detail="Account not found")

    account.is_active = False
    account.sync_status = "disconnected"
    account.encrypted_access_token = None
    account.encrypted_refresh_token = None
    db.commit()

    return {"status": "disconnected", "account_id": account_id}


@router.get("/threads")
def list_email_threads(
    prospect_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns normalized email threads for a prospect or team inbox.
    """
    query = db.query(EmailThread).filter(EmailThread.organization_id == current_user.organization_id)
    if prospect_id:
        query = query.filter(EmailThread.prospect_id == prospect_id)
    threads = query.order_by(EmailThread.last_message_at.desc()).all()

    return [
        {
            "id": t.id,
            "provider": t.provider.value,
            "external_thread_id": t.external_thread_id,
            "prospect_id": t.prospect_id,
            "subject": t.subject,
            "snippet": t.snippet,
            "last_message_at": t.last_message_at.isoformat() if t.last_message_at else None,
            "last_message_direction": t.last_message_direction.value,
            "unanswered": t.unanswered,
            "message_count": t.message_count,
            "messages": [
                {
                    "id": m.id,
                    "sender": m.sender,
                    "subject": m.subject,
                    "snippet": m.snippet,
                    "direction": m.direction.value,
                    "sent_at": m.sent_at.isoformat()
                }
                for m in t.messages
            ]
        }
        for t in threads
    ]


@router.post("/sync")
async def trigger_email_sync(
    account_id: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Executes synchronization of real connected email accounts or returns honest standby status.
    """
    query = db.query(EmailAccount).filter(
        EmailAccount.user_id == current_user.id,
        EmailAccount.organization_id == current_user.organization_id,
        EmailAccount.is_active == True
    )
    if account_id:
        query = query.filter(EmailAccount.id == account_id)
    
    accounts = query.all()
    if not accounts:
        return {
            "status": "ready",
            "connected": False,
            "synced_threads": 0,
            "message": "No live Gmail or Outlook accounts connected yet. Communications are logged locally."
        }

    results = []
    for acc in accounts:
        res = await sync_account_emails(db, acc)
        results.append(res)

    return {
        "status": "success",
        "connected": True,
        "results": results
    }


@router.post("/send", status_code=status.HTTP_200_OK)
def send_email(
    payload: SendEmailRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    result = send_email_to_prospect(
        db=db,
        user_id=current_user.id,
        prospect_id=payload.prospect_id,
        subject=payload.subject,
        body=payload.body,
        recipient_email=payload.recipient_email,
        organization_id=current_user.organization_id
    )
    return result


@router.post("/connect-demo")
async def connect_demo_email_account(
    payload: ConnectDemoEmailRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    provider_type = EmailProviderType.GMAIL if payload.provider.lower() == "gmail" else EmailProviderType.OUTLOOK
    target_email = payload.email_address or ("alex.mercer@apexcloud.io" if provider_type == EmailProviderType.GMAIL else "alex.mercer@outlook.com")

    account = db.query(EmailAccount).filter(
        EmailAccount.user_id == current_user.id,
        EmailAccount.organization_id == current_user.organization_id,
        EmailAccount.provider == provider_type
    ).first()

    now = datetime.utcnow()
    if not account:
        account = EmailAccount(
            organization_id=current_user.organization_id,
            user_id=current_user.id,
            provider=provider_type,
            email_address=target_email,
            is_active=True,
            sync_status="connected",
            last_synced_at=now
        )
        db.add(account)
    else:
        account.is_active = True
        account.sync_status = "connected"
        account.last_synced_at = now
        account.email_address = target_email
        account.error_message = None

    db.commit()
    db.refresh(account)

    # Trigger immediate sync
    sync_res = await sync_account_emails(db, account)
    return {
        "status": "connected",
        "account_id": account.id,
        "provider": account.provider.value,
        "email_address": account.email_address,
        "sync_result": sync_res,
        "message": f"Successfully linked {account.provider.value.title()} ({account.email_address}) and synced emails."
    }


@router.post("/log-draft-opened")
def log_draft_opened(
    payload: LogDraftOpenedRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Logs an activity when the user clicks 'Open & Send in Gmail/Outlook'.
    Updates prospect timeline and last_contacted timestamp.
    """
    from app.models.prospect import Prospect
    from app.models.activity import Activity, ActivityType, ActivityStatus

    prospect = db.query(Prospect).filter(Prospect.id == payload.prospect_id).first()
    target_email = payload.recipient_email or (prospect.email if prospect else "")
    provider_name = payload.provider.lower()

    now = datetime.utcnow()
    activity = Activity(
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        prospect_id=payload.prospect_id,
        type=ActivityType.EMAIL,
        status=ActivityStatus.COMPLETED,
        title=f"Draft Dispatched via {payload.provider.title()}: {payload.subject}",
        description=f"Draft launched in {payload.provider.title()} compose tab for {target_email}.\n\n{payload.body or ''}",
        source=provider_name,
        completed_at=now
    )
    db.add(activity)

    if prospect:
        prospect.last_contacted_at = now
        prospect.response_status = "waiting_for_prospect"
        db.flush()
        from app.ai.priority import recalculate_prospect_score
        recalculate_prospect_score(db, prospect)

    db.commit()
    db.refresh(activity)

    return {
        "status": "logged",
        "activity_id": activity.id,
        "provider": payload.provider,
        "recipient": target_email,
        "message": f"Recorded {payload.provider.title()} compose action on timeline."
    }


class InboundEmailRequest(BaseModel):
    prospect_id: int
    subject: str
    body: str
    sender_email: Optional[str] = None
    sent_at: Optional[datetime] = None


@router.post("/inbound")
async def process_inbound_email_endpoint(
    payload: InboundEmailRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Receives and processes an inbound email from a prospect:
    Extracts explicit commitments, updates conversation memory, sentiment,
    and triggers Follow-Up Agent real-time re-evaluation.
    """
    from app.services.email_service import process_email_interaction
    from app.models.email_sync import MessageDirection

    ai_res, commitments = await process_email_interaction(
        db=db,
        prospect_id=payload.prospect_id,
        organization_id=current_user.organization_id,
        user_id=current_user.id,
        subject=payload.subject,
        body=payload.body,
        direction=MessageDirection.INBOUND,
        source_id=None,
        source_timestamp=payload.sent_at or datetime.utcnow()
    )

    return {
        "status": "processed",
        "prospect_id": payload.prospect_id,
        "commitments_created": len(commitments),
        "commitments": [
            {
                "id": c.id,
                "action": c.action,
                "owner": c.owner,
                "due_date": c.due_date.isoformat() if c.due_date else None,
                "status": c.status,
                "evidence": c.evidence
            }
            for c in commitments
        ],
        "intent": getattr(ai_res, "intent", "neutral") if ai_res else "neutral"
    }

