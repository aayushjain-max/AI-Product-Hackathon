import logging
from typing import Dict, Any, List
import httpx

logger = logging.getLogger("nexus.teams_digest")


class TeamsDigestDispatcher:
    """
    Dispatches formatted daily CRM follow-up digests to Microsoft Teams channels via Webhooks.
    """

    async def send_digest(
        self,
        webhook_url: str,
        rep_name: str,
        prospects: List[Dict[str, Any]],
        crm_base_url: str = "http://localhost:5173"
    ) -> Dict[str, Any]:
        if not webhook_url:
            return {"status": "error", "message": "No Microsoft Teams webhook URL configured."}

        facts = []
        for idx, p in enumerate(prospects, 1):
            severity_icon = "🔴" if p.get("priority") == "critical" or p.get("stale_severity") == "critical" else ("🟠" if p.get("priority") == "high" else "🟡")
            reason_text = p.get("stale_reason") or f"Score {p.get('score', 50)}/100"
            action_text = p.get("next_action") or p.get("recommended_action") or "Follow up"
            facts.append({
                "name": f"{idx}. {p.get('company')} ({severity_icon})",
                "value": f"{reason_text}\n**→ Action:** {action_text} [Open in CRM]({crm_base_url}/?prospect={p.get('id')})"
            })

        card_payload = {
            "@type": "MessageCard",
            "@context": "https://schema.org/extensions",
            "summary": f"Today's Top CRM Follow-ups — {rep_name}",
            "themeColor": "4f46e5",
            "title": f"📊 Today's CRM Follow-ups — {rep_name}",
            "sections": [
                {
                    "activityTitle": "Nexus AI CRM Morning Sales Intelligence",
                    "activitySubtitle": f"{len(prospects)} top priority accounts needing action today",
                    "facts": facts,
                    "markdown": True
                }
            ],
            "potentialAction": [
                {
                    "@type": "OpenUri",
                    "name": "Open Nexus CRM",
                    "targets": [
                        {"os": "default", "uri": crm_base_url}
                    ]
                }
            ]
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(webhook_url, json=card_payload)
                if res.status_code in [200, 201]:
                    return {"status": "delivered", "platform": "teams", "prospects_count": len(prospects)}
                logger.error(f"[TeamsDigest] Failed to dispatch: {res.text}")
                return {"status": "error", "message": f"Teams returned {res.status_code}: {res.text}"}
        except Exception as e:
            logger.error(f"[TeamsDigest] Exception: {e}")
            return {"status": "error", "message": str(e)}


teams_digest_dispatcher = TeamsDigestDispatcher()
