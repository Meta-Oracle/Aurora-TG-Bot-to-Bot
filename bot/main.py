"""Entry point — runs Aurora's Telegram bot and HTTP API server concurrently."""
import asyncio
import logging

from aiohttp import web
from telegram.ext import Application, CommandHandler, MessageHandler, filters

import config
from bot.handlers import (
    handle_clear,
    handle_help,
    handle_message,
    handle_mode,
    handle_start,
    handle_status,
    handle_tickets,
)
from bot.tools.bot_api import create_web_app
from bot.tools.bot_messenger import set_app

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def _start_http_server() -> web.AppRunner:
    web_app = create_web_app()
    runner = web.AppRunner(web_app)
    await runner.setup()
    # reuse_address prevents "address already in use" on quick restarts
    site = web.TCPSite(runner, config.BOT_API_HOST, config.BOT_API_PORT, reuse_address=True)
    await site.start()
    logger.info("HTTP API on http://%s:%d", config.BOT_API_HOST, config.BOT_API_PORT)
    return runner


async def main() -> None:
    tg_app = Application.builder().token(config.TELEGRAM_BOT_TOKEN).build()
    set_app(tg_app)

    tg_app.add_handler(CommandHandler("start", handle_start))
    tg_app.add_handler(CommandHandler("help", handle_help))
    tg_app.add_handler(CommandHandler("clear", handle_clear))
    tg_app.add_handler(CommandHandler("tickets", handle_tickets))
    tg_app.add_handler(CommandHandler("status", handle_status))
    tg_app.add_handler(CommandHandler("mode", handle_mode))
    tg_app.add_handler(
        MessageHandler(filters.TEXT & (~filters.COMMAND), handle_message)
    )

    http_runner = await _start_http_server()

    logger.info("Starting %s | model: %s | API port: %d", config.BOT_NAME, config.GROQ_MODEL, config.BOT_API_PORT)

    async with tg_app:
        await tg_app.start()
        await tg_app.updater.start_polling(
            allowed_updates=["message", "edited_message"],
            drop_pending_updates=True,
        )
        logger.info("%s is online and polling Telegram.", config.BOT_NAME)
        try:
            # asyncio.sleep(inf) is more reliable than Event().wait() on Windows
            await asyncio.sleep(float("inf"))
        except (asyncio.CancelledError, KeyboardInterrupt):
            pass
        finally:
            logger.info("Shutting down %s...", config.BOT_NAME)
            await tg_app.updater.stop()
            await tg_app.stop()
            await http_runner.cleanup()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
