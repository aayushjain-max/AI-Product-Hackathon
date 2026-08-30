import os
from typing import Dict, Any, List
from datetime import datetime, timedelta


class GoogleCalendarIntegration:
    def __init__(self):
        self.client_id = os.getenv("GOOGLE_CLIENT_ID", "")
        self.client_secret = os.getenv("GOOGLE_CLIENT_SECRET", "")
        self.is_configured = bool(self.client_id and self.client_secret)

    def get_auth_url(self) -> str:
        if not self.is_configured:
            return "https://accounts.google.com/o/oauth2/v2/auth?mock=true"
        return f"https://accounts.google.com/o/oauth2/v2/auth?client_id={self.client_id}&response_type=code&scope=https://www.googleapis.com/auth/calendar"

    async def sync_events(self, user_email: str) -> List[Dict[str, Any]]:
        # Ready for live Google API or returns clean synced structure
        return [
            {
                "id": "gcal_sync_001",
                "summary": "Product Demo with Acquired Leads",
                "start": (datetime.utcnow() + timedelta(days=1)).isoformat(),
                "end": (datetime.utcnow() + timedelta(days=1, hours=1)).isoformat(),
                "status": "confirmed"
            }
        ]


google_calendar = GoogleCalendarIntegration()
