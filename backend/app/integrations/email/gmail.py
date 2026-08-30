import os
import base64
import email
from email.mime.text import MIMEText
import logging
from typing import Dict, Any, List, Optional
import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("nexus.gmail")

GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REDIRECT_URI = os.getenv("GOOGLE_REDIRECT_URI", "http://localhost:8000/api/email/oauth/gmail/callback")

GMAIL_SCOPES = [
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.compose"
]


class GmailIntegration:
    """
    Production Google Gmail Integration supporting:
    1. OAuth 2.0 Auth flow
    2. Message and thread ingestion via Gmail REST API
    3. Draft creation API (users.drafts.create)
    """

    def __init__(self):
        self.client_id = GOOGLE_CLIENT_ID
        self.client_secret = GOOGLE_CLIENT_SECRET
        self.redirect_uri = GOOGLE_REDIRECT_URI

    @property
    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    def get_auth_url(self, state: str) -> str:
        """Constructs Google OAuth 2.0 authorization URL."""
        scope_str = "%20".join(GMAIL_SCOPES)
        return (
            f"https://accounts.google.com/o/oauth2/v2/auth?"
            f"client_id={self.client_id}&"
            f"redirect_uri={self.redirect_uri}&"
            f"response_type=code&"
            f"scope={scope_str}&"
            f"access_type=offline&"
            f"prompt=consent&"
            f"state={state}"
        )

    async def exchange_code_for_tokens(self, code: str) -> Dict[str, Any]:
        """Exchanges OAuth authorization code for access and refresh tokens."""
        url = "https://oauth2.googleapis.com/token"
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": self.redirect_uri,
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, data=data)
            if response.status_code == 200:
                return response.json()
            logger.error(f"[Gmail] Token exchange failed: {response.text}")
            raise Exception(f"Failed to exchange Google OAuth code: {response.text}")

    async def refresh_access_token(self, refresh_token: str) -> Dict[str, Any]:
        """Refreshes expired access token."""
        url = "https://oauth2.googleapis.com/token"
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, data=data)
            if response.status_code == 200:
                return response.json()
            raise Exception(f"Failed to refresh Google token: {response.text}")

    async def fetch_user_profile(self, access_token: str) -> Dict[str, Any]:
        """Fetches connected user email profile."""
        url = "https://gmail.googleapis.com/gmail/v1/users/me/profile"
        headers = {"Authorization": f"Bearer {access_token}"}
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.get(url, headers=headers)
            if res.status_code == 200:
                return res.json()
            return {"emailAddress": "user@gmail.com"}

    async def fetch_threads(
        self,
        access_token: str,
        query: str = "",
        max_results: int = 20,
        page_token: Optional[str] = None
    ) -> Dict[str, Any]:
        """Fetches thread list from Gmail API."""
        url = "https://gmail.googleapis.com/gmail/v1/users/me/threads"
        headers = {"Authorization": f"Bearer {access_token}"}
        params: Dict[str, Any] = {"maxResults": max_results}
        if query:
            params["q"] = query
        if page_token:
            params["pageToken"] = page_token

        async with httpx.AsyncClient(timeout=20.0) as client:
            res = await client.get(url, headers=headers, params=params)
            if res.status_code == 200:
                return res.json()
            logger.error(f"[Gmail] fetch_threads failed: {res.text}")
            return {"threads": []}

    async def get_thread_detail(self, access_token: str, thread_id: str) -> Optional[Dict[str, Any]]:
        """Fetches full thread detail with all messages."""
        url = f"https://gmail.googleapis.com/gmail/v1/users/me/threads/{thread_id}"
        headers = {"Authorization": f"Bearer {access_token}"}
        async with httpx.AsyncClient(timeout=20.0) as client:
            res = await client.get(url, headers=headers, params={"format": "full"})
            if res.status_code == 200:
                return res.json()
            return None

    async def create_draft(
        self,
        access_token: str,
        to_email: str,
        subject: str,
        body: str,
        thread_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Creates an email draft in Gmail using users.drafts.create API.
        NOTE: Drafts are NEVER automatically sent.
        """
        message = MIMEText(body, "plain", "utf-8")
        message["to"] = to_email
        message["subject"] = subject

        raw_message = base64.urlsafe_b64encode(message.as_bytes()).decode("utf-8")
        payload: Dict[str, Any] = {
            "message": {
                "raw": raw_message
            }
        }
        if thread_id:
            payload["message"]["threadId"] = thread_id

        url = "https://gmail.googleapis.com/gmail/v1/users/me/drafts"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(url, headers=headers, json=payload)
            if res.status_code in [200, 201]:
                data = res.json()
                logger.info(f"[Gmail] Draft created successfully with ID {data.get('id')}")
                return {
                    "status": "draft_created",
                    "provider": "gmail",
                    "draft_id": data.get("id"),
                    "message_id": data.get("message", {}).get("id"),
                    "thread_id": data.get("message", {}).get("threadId"),
                    "to": to_email,
                    "subject": subject
                }
            logger.error(f"[Gmail] create_draft error: {res.text}")
            raise Exception(f"Failed to create Gmail draft: {res.text}")


gmail_client = GmailIntegration()
