import os
import logging
from typing import Dict, Any, List, Optional
import httpx
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger("nexus.outlook")

OUTLOOK_CLIENT_ID = os.getenv("OUTLOOK_CLIENT_ID", "")
OUTLOOK_CLIENT_SECRET = os.getenv("OUTLOOK_CLIENT_SECRET", "")
OUTLOOK_TENANT_ID = os.getenv("OUTLOOK_TENANT_ID", "common")
OUTLOOK_REDIRECT_URI = os.getenv("OUTLOOK_REDIRECT_URI", "http://localhost:8000/api/email/oauth/outlook/callback")

OUTLOOK_SCOPES = [
    "offline_access",
    "User.Read",
    "Mail.Read",
    "Mail.ReadWrite"
]


class OutlookEmailIntegration:
    """
    Production Microsoft 365 / Outlook Integration supporting:
    1. OAuth 2.0 Auth code flow (Azure AD / Entra ID)
    2. Message and thread ingestion via Microsoft Graph API
    3. Draft creation API (/me/messages draft)
    """

    def __init__(self):
        self.client_id = OUTLOOK_CLIENT_ID
        self.client_secret = OUTLOOK_CLIENT_SECRET
        self.tenant_id = OUTLOOK_TENANT_ID
        self.redirect_uri = OUTLOOK_REDIRECT_URI

    @property
    def is_configured(self) -> bool:
        return bool(self.client_id and self.client_secret)

    def get_auth_url(self, state: str) -> str:
        """Constructs Microsoft OAuth 2.0 authorization URL."""
        scope_str = "%20".join(OUTLOOK_SCOPES)
        return (
            f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/authorize?"
            f"client_id={self.client_id}&"
            f"response_type=code&"
            f"redirect_uri={self.redirect_uri}&"
            f"response_mode=query&"
            f"scope={scope_str}&"
            f"state={state}"
        )

    async def exchange_code_for_tokens(self, code: str) -> Dict[str, Any]:
        """Exchanges OAuth code for tokens with Azure AD."""
        url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": self.redirect_uri,
            "scope": " ".join(OUTLOOK_SCOPES)
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, data=data)
            if response.status_code == 200:
                return response.json()
            logger.error(f"[Outlook] Token exchange failed: {response.text}")
            raise Exception(f"Failed to exchange Microsoft OAuth code: {response.text}")

    async def refresh_access_token(self, refresh_token: str) -> Dict[str, Any]:
        """Refreshes Microsoft Graph access token."""
        url = f"https://login.microsoftonline.com/{self.tenant_id}/oauth2/v2.0/token"
        data = {
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
            "scope": " ".join(OUTLOOK_SCOPES)
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            response = await client.post(url, data=data)
            if response.status_code == 200:
                return response.json()
            raise Exception(f"Failed to refresh Microsoft token: {response.text}")

    async def fetch_user_profile(self, access_token: str) -> Dict[str, Any]:
        """Fetches connected user profile from Graph API."""
        url = "https://graph.microsoft.com/v1.0/me"
        headers = {"Authorization": f"Bearer {access_token}"}
        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.get(url, headers=headers)
            if res.status_code == 200:
                data = res.json()
                return {"emailAddress": data.get("mail") or data.get("userPrincipalName")}
            return {"emailAddress": "user@outlook.com"}

    async def fetch_messages(
        self,
        access_token: str,
        top: int = 25,
        delta_link: Optional[str] = None
    ) -> Dict[str, Any]:
        """Fetches messages and thread metadata from Microsoft Graph."""
        url = delta_link or f"https://graph.microsoft.com/v1.0/me/messages?$top={top}&$select=id,conversationId,subject,bodyPreview,body,from,toRecipients,receivedDateTime,isDraft&$orderby=receivedDateTime desc"
        headers = {"Authorization": f"Bearer {access_token}"}
        async with httpx.AsyncClient(timeout=20.0) as client:
            res = await client.get(url, headers=headers)
            if res.status_code == 200:
                return res.json()
            logger.error(f"[Outlook] fetch_messages failed: {res.text}")
            return {"value": []}

    async def create_draft(
        self,
        access_token: str,
        to_email: str,
        subject: str,
        body: str,
        conversation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Creates an email draft in Outlook via Microsoft Graph API.
        NOTE: Drafts are NEVER automatically sent.
        """
        payload = {
            "subject": subject,
            "importance": "Normal",
            "body": {
                "contentType": "Text",
                "content": body
            },
            "toRecipients": [
                {
                    "emailAddress": {
                        "address": to_email
                    }
                }
            ]
        }

        url = "https://graph.microsoft.com/v1.0/me/messages"
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        }

        async with httpx.AsyncClient(timeout=15.0) as client:
            res = await client.post(url, headers=headers, json=payload)
            if res.status_code in [200, 201]:
                data = res.json()
                logger.info(f"[Outlook] Draft created successfully with ID {data.get('id')}")
                return {
                    "status": "draft_created",
                    "provider": "outlook",
                    "draft_id": data.get("id"),
                    "conversation_id": data.get("conversationId"),
                    "to": to_email,
                    "subject": subject
                }
            logger.error(f"[Outlook] create_draft error: {res.text}")
            raise Exception(f"Failed to create Outlook draft: {res.text}")


outlook_email_client = OutlookEmailIntegration()
