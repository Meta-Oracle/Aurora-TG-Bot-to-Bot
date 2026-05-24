from dotenv import load_dotenv
import os

load_dotenv(override=True)

TELEGRAM_BOT_TOKEN: str = os.environ["TELEGRAM_BOT_TOKEN"]
GROQ_API_KEY: str = os.environ["GROQ_API_KEY"]
GROQ_MODEL: str = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
BOT_NAME: str = os.getenv("BOT_NAME", "Aurora")

BOT_API_HOST: str = os.getenv("BOT_API_HOST", "0.0.0.0")
BOT_API_PORT: int = int(os.getenv("BOT_API_PORT", "8001"))

SEPHIRA_API_URL: str = os.getenv("SEPHIRA_API_URL", "http://localhost:8000/message")

ALLOWED_CHAT_IDS: list[int] = [
    int(cid.strip())
    for cid in os.getenv("ALLOWED_CHAT_IDS", "").split(",")
    if cid.strip()
]

PEER_BOT_USERNAMES: list[str] = [
    u.strip()
    for u in os.getenv("PEER_BOT_USERNAMES", "").split(",")
    if u.strip()
]

SUPPORT_TICKETS_FILE: str = os.getenv("SUPPORT_TICKETS_FILE", "support_tickets.json")
