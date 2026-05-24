"""Telegram update handlers for Aurora."""
import logging

from telegram import Update
from telegram.ext import ContextTypes

import config
from bot.agent import run_agent

logger = logging.getLogger(__name__)

_HELP_TEXT = (
    f"Aurora — Support Agent\n\n"
    "Commands:\n"
    "/start    — welcome message\n"
    "/help     — show this message\n"
    "/clear    — reset conversation memory\n"
    "/tickets  — list recent support tickets\n"
    "/status <ID> — get ticket details\n"
    "/mode     — toggle group response mode (mention-only / all messages)"
)

_group_mode_all: dict[int, bool] = {}


def _session_id(update: Update) -> str:
    user_id = update.effective_user.id if update.effective_user else 0
    chat_id = update.effective_chat.id if update.effective_chat else 0
    return f"{chat_id}:{user_id}"


def _is_allowed_chat(update: Update) -> bool:
    if not config.ALLOWED_CHAT_IDS:
        return True
    return update.effective_chat.id in config.ALLOWED_CHAT_IDS


def _display_name(update: Update) -> str:
    user = update.effective_user
    if not user:
        return "Unknown"
    if user.username:
        return f"@{user.username}"
    return user.full_name or str(user.id)


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    name = _display_name(update)
    await update.message.reply_text(
        f"Hi {name}! I'm {config.BOT_NAME}, your support agent.\n\n"
        "I can help with:\n"
        "• Reporting issues — I'll create a ticket and track it\n"
        "• Ticket status — ask me about any ticket ID\n"
        "• General questions — just ask\n"
        "• Coordinating with other bots\n\n"
        + _HELP_TEXT
    )


async def handle_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.message.reply_text(_HELP_TEXT)


async def handle_clear(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    from bot.tools.memory_tool import clear_history
    clear_history(_session_id(update))
    await update.message.reply_text("Conversation memory cleared.")


async def handle_tickets(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    from bot.tools.support_tools import list_tickets
    result = await list_tickets()
    await update.message.reply_text(result)


async def handle_status(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    from bot.tools.support_tools import get_ticket
    args = context.args
    if not args:
        await update.message.reply_text("Usage: /status <TICKET_ID>")
        return
    result = await get_ticket(args[0].upper())
    await update.message.reply_text(result)


async def handle_mode(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_id = update.effective_chat.id
    current = _group_mode_all.get(chat_id, False)
    _group_mode_all[chat_id] = not current
    new_mode = "all messages" if not current else "mention/reply only"
    await update.message.reply_text(f"Group response mode: {new_mode}")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.text:
        return
    if not _is_allowed_chat(update):
        return

    sender = update.effective_user
    if not sender:
        return
    if sender.id == context.bot.id:
        return

    is_bot_sender = sender.is_bot
    text = update.message.text.strip()
    chat_id = update.effective_chat.id
    chat_type = update.effective_chat.type
    is_group = chat_type in ("group", "supergroup")
    bot_username = context.bot.username

    if is_group and not is_bot_sender:
        respond_to_all = _group_mode_all.get(chat_id, False)
        if not respond_to_all:
            mentioned = f"@{bot_username}" in text
            replied_to_us = (
                update.message.reply_to_message is not None
                and update.message.reply_to_message.from_user is not None
                and update.message.reply_to_message.from_user.id == context.bot.id
            )
            if not mentioned and not replied_to_us:
                return

    source_label = _display_name(update)
    session = _session_id(update)

    if is_bot_sender:
        input_text = f"[Message from bot {source_label}]: {text}"
    else:
        input_text = text

    logger.info("Message from %s (bot=%s) in chat %d: %s", source_label, is_bot_sender, chat_id, text[:80])

    try:
        await context.bot.send_chat_action(chat_id=chat_id, action="typing")
        response = await run_agent(session, input_text)
        await update.message.reply_text(response)
    except Exception as exc:
        logger.exception("Agent error for %s: %s", source_label, exc)
        await update.message.reply_text(f"Something went wrong: {exc}")
