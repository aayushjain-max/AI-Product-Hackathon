import os
from typing import Dict, Any, List
from datetime import datetime, timedelta


class OutlookCalendarIntegration:
    def __init__(self):
        self.client_id = os.getenv("OUTLOOK_CLIENT_ID", "")
        self.client_secret = os.getenv("OUTLOOK_CLIENT_SECRET", "")
        self.is_configured = bool(self.client_id and self.client_secret)

    def get_auth_url(self) -> str:
        return "https://login.microsoftonline.com/common/oauth2/v2.0/authorize?mock=true"

    async def sync_events(self, user_email: str) -> List[Dict[str, Any]]:
        return [
            {
                "id": "outlook_sync_001",
                "summary": "Executive Strategy Sync",
                "start": (datetime.utcnow() + timedelta(days=2)).isoformat(),
                "end": (datetime.utcnow() + timedelta(days=2, minutes=45)).isoformat(),
                "status": "confirmed"
            }
        ]


outlook_calendar = OutlookCalendarIntegration()
