"""Telegram alert sender for FlipRadar."""

import os
import logging
import httpx

logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

VERDICT_EMOJI = {"GO": "\U0001f7e2", "MAYBE": "\U0001f7e1", "PASS": "\U0001f534", "DEAD": "\U0001f534"}


def format_alert(deal: dict) -> str:
    emoji = VERDICT_EMOJI.get(deal.get("verdict", ""), "\U0001f7e1")
    score = deal.get("deal_score", 0)
    title = deal.get("title", "Unknown")
    location = deal.get("location", "")
    travel = deal.get("travel_minutes", "?")
    listing_date = deal.get("listing_date", "unknown")
    asking = deal.get("asking_price")
    fair_low = deal.get("fair_value_low", 0)
    fair_high = deal.get("fair_value_high", 0)
    lazy = deal.get("lazy_seller_index", 0)
    buy_target = deal.get("buy_target", 0)
    profit_low = deal.get("estimated_profit_low", 0)
    profit_high = deal.get("estimated_profit_high", 0)
    red_flags = deal.get("red_flags", [])
    url = deal.get("url", "")

    ask_str = f"\u20ac{asking}" if asking else "Bieden"
    lines = [
        f"{emoji} <b>NEW DEAL \u2014 Score {score}/10</b>",
        "",
        f"{title}",
        f"\U0001f4cd {location} ({travel} min)",
        f"\u23f0 Listed {listing_date}",
        f"\U0001f4b0 Ask: {ask_str} | Value: \u20ac{fair_low}-\u20ac{fair_high}",
        f"\U0001f4ca Lazy Index: {lazy}/100",
        f"\U0001f3af Buy target: \u20ac{buy_target} | Profit: \u20ac{profit_low}-\u20ac{profit_high}",
    ]

    if red_flags:
        lines.append("")
        lines.append("\u26a0\ufe0f " + ", ".join(f.replace("_", " ") for f in red_flags))

    lines.append("")
    lines.append(f"\U0001f517 {url}")

    return "\n".join(lines)


async def send_deal_alert(deal: dict) -> bool:
    """Send a formatted deal alert to Telegram."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.warning("Telegram not configured (missing TELEGRAM_BOT_TOKEN or TELEGRAM_CHAT_ID)")
        return False

    text = format_alert(deal)
    api_url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(api_url, json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": text,
                "parse_mode": "HTML",
                "disable_web_page_preview": False,
            })
            if resp.status_code == 200:
                logger.info(f"Telegram alert sent for: {deal.get('title', '')}")
                return True
            else:
                logger.error(f"Telegram API error {resp.status_code}: {resp.text}")
                return False
    except Exception as e:
        logger.error(f"Failed to send Telegram alert: {e}")
        return False
