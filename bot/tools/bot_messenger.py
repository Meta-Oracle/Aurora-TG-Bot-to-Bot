"""Tools for sending messages to peer bots and Telegram chats."""
import logging

import aiohttp

import config

logger = logging.getLogger(__name__)

_telegram_app = None


def set_app(app) -> None:
    global _telegram_app
    _telegram_app = app


async def send_message_to_chat(chat_id: str, message: str) -> str:
    """Send a Telegram message to a chat ID or @username."""
    if _telegram_app is None:
        return "Bot application not initialized."
    try:
        await _telegram_app.bot.send_message(chat_id=chat_id, text=message)
        return f"Message sent to {chat_id}."
    except Exception as exc:
        return f"Failed to send to {chat_id}: {exc}"


async def forward_to_sephira(message: str, session_id: str = "aurora") -> str:
    """Forward a message to Sephira via her HTTP API."""
    url = config.SEPHIRA_API_URL
    payload = {
        "from_bot": config.BOT_NAME.lower(),
        "session_id": session_id,
        "text": message,
    }
    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(
                url, json=payload, timeout=aiohttp.ClientTimeout(total=30)
            ) as resp:
                data = await resp.json()
                return data.get("response", "No response from Sephira.")
    except Exception as exc:
        logger.warning("Could not reach Sephira at %s: %s", url, exc)
        return f"Could not reach Sephira: {exc}"
