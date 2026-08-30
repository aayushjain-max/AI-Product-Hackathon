import logging
from typing import Dict, Any, List
import httpx

logger = logging.getLogger("nexus.slack_digest")


class SlackDigestDispatcher:
    """
    Dispatches formatted daily CRM follow-up digests to Slack channels via incoming Webhooks.
    """

    async def send_digest(
        self,
        webhook_url: str,
        rep_name: str,
        prospects: List[Dict[str, Any]],
        crm_base_url: str = "http://localhost:5173"
    ) -> Dict[str, Any]:
        if not webhook_url:
            return {"status": "error", "message": "No Slack webhook URL configured."}

        blocks = [
            {
                "type": "header",
                "text": {
                    "type": "plain_text",
                    "text": f"📊 Today's Top CRM Follow-ups — {rep_name}",
                    "emoji": True
                }
            },
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": f"Here are your highest-priority deal actions for today based on AI sales intelligence."
                }
            },
            {"type": "divider"}
        ]

        for idx, p in enumerate(prospects, 1):
            severity_icon = "🔴" if p.get("priority") == "critical" or p.get("stale_severity") == "critical" else ("🟠" if p.get("priority") == "high" else "🟡")
            reason_text = p.get("stale_reason") or f"Score: {p.get('score', 50)}/100 · Stage: {p.get('stage', 'Lead').replace('_', ' ').title()}"
            action_text = p.get("next_action") or p.get("recommended_action") or "Follow up with prospect"
            prospect_id = p.get("id")
            deal_val = f"${p.get('deal_value', 0):,.0f}"

            block = {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"*{idx}. <{crm_base_url}/?prospect={prospect_id}|{p.get('company')}>* ({p.get('first_name')} {p.get('last_name')} · {deal_val})\n"
                        f"{severity_icon} {reason_text}\n"
                        f"→ *Recommended Action:* {action_text}"
                    )
                },
                "accessory": {
                    "type": "button",
                    "text": {
                        "type": "plain_text",
                        "text": "Open in CRM",
                        "emoji": True
                    },
                    "url": f"{crm_base_url}/?prospect={prospect_id}",
                    "action_id": f"open_crm_{prospect_id}"
                }
            }
            blocks.append(block)

        blocks.append({"type": "divider"})
        blocks.append({
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"Nexus AI CRM · Multi-channel Daily Intelligence · {len(prospects)} priorities active"
                }
            ]
        })

        payload = {"blocks": blocks}

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                res = await client.post(webhook_url, json=payload)
                if res.status_code == 200:
                    return {"status": "delivered", "platform": "slack", "prospects_count": len(prospects)}
                logger.error(f"[SlackDigest] Failed to dispatch: {res.text}")
                return {"status": "error", "message": f"Slack returned {res.status_code}: {res.text}"}
        except Exception as e:
            logger.error(f"[SlackDigest] Exception: {e}")
            return {"status": "error", "message": str(e)}


slack_digest_dispatcher = SlackDigestDispatcher()
