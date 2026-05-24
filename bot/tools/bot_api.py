"""HTTP API server for bot-to-bot communication (runs on BOT_API_PORT)."""
import logging

from aiohttp import web

logger = logging.getLogger(__name__)
routes = web.RouteTableDef()


@routes.get("/health")
async def health(_: web.Request) -> web.Response:
    import config
    return web.json_response({"status": "ok", "bot": config.BOT_NAME})


@routes.post("/message")
async def receive_message(request: web.Request) -> web.Response:
    """Receive a message from a peer bot."""
    try:
        data = await request.json()
    except Exception:
        return web.json_response({"error": "Invalid JSON"}, status=400)

    from_bot = data.get("from_bot", "unknown")
    session_id = data.get("session_id", f"bot:{from_bot}")
    text = data.get("text", "").strip()

    if not text:
        return web.json_response({"error": "No text provided"}, status=400)

    try:
        from bot.agent import run_agent
        labeled = f"[Message from {from_bot}]: {text}"
        response = await run_agent(session_id, labeled)
        return web.json_response({"response": response})
    except Exception as exc:
        logger.exception("Agent error for bot message from %s: %s", from_bot, exc)
        return web.json_response({"error": str(exc)}, status=500)


def create_web_app() -> web.Application:
    app = web.Application()
    app.add_routes(routes)
    return app
