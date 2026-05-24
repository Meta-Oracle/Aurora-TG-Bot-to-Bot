"""Aurora support agent powered by Groq (OpenAI-compatible API)."""
import json
import logging

from groq import AsyncGroq

import config
from bot.tools.memory_tool import get_history, trim_history
from bot.tools.support_tools import create_ticket, update_ticket, list_tickets, get_ticket
from bot.tools.bot_messenger import send_message_to_chat, forward_to_sephira

logger = logging.getLogger(__name__)

_client: AsyncGroq | None = None


def _get_client() -> AsyncGroq:
    global _client
    if _client is None:
        _client = AsyncGroq(api_key=config.GROQ_API_KEY)
    return _client


# --- Tool definitions (OpenAI/Groq function-calling format) ---

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "create_ticket",
            "description": (
                "Create a new support ticket for a user's reported issue. "
                "Use this when a user describes a problem that needs tracking."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {"type": "string", "description": "User identifier (Telegram @username or numeric ID)"},
                    "title": {"type": "string", "description": "Short title summarising the issue"},
                    "description": {"type": "string", "description": "Full description of the issue"},
                    "priority": {
                        "type": "string",
                        "enum": ["low", "medium", "high", "urgent"],
                        "description": "Priority level (default: medium)",
                    },
                },
                "required": ["user_id", "title", "description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_ticket",
            "description": "Update a ticket's status or add a resolution note.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string", "description": "The 8-character ticket ID"},
                    "status": {
                        "type": "string",
                        "enum": ["open", "in_progress", "resolved", "closed"],
                        "description": "New status to set",
                    },
                    "note": {"type": "string", "description": "Note or resolution detail to append"},
                },
                "required": ["ticket_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_tickets",
            "description": "List recent support tickets, optionally filtered by status or user.",
            "parameters": {
                "type": "object",
                "properties": {
                    "status": {"type": "string", "description": "Filter: open, in_progress, resolved, closed"},
                    "user_id": {"type": "string", "description": "Filter tickets belonging to this user"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ticket",
            "description": "Get the full details of a specific support ticket by ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "ticket_id": {"type": "string", "description": "The 8-character ticket ID"},
                },
                "required": ["ticket_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "send_message_to_chat",
            "description": "Send a Telegram message to a specific chat ID or @username.",
            "parameters": {
                "type": "object",
                "properties": {
                    "chat_id": {"type": "string", "description": "Telegram chat ID or @username"},
                    "message": {"type": "string", "description": "Text message to send"},
                },
                "required": ["chat_id", "message"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "forward_to_sephira",
            "description": (
                "Forward a message or data to Sephira bot via the bot-to-bot HTTP API. "
                "Use for inter-bot coordination or delegating tasks."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "message": {"type": "string", "description": "Content to send to Sephira"},
                    "session_id": {"type": "string", "description": "Shared session context label"},
                },
                "required": ["message"],
            },
        },
    },
]

_TOOL_REGISTRY = {
    "create_ticket": create_ticket,
    "update_ticket": update_ticket,
    "list_tickets": list_tickets,
    "get_ticket": get_ticket,
    "send_message_to_chat": send_message_to_chat,
    "forward_to_sephira": forward_to_sephira,
}

_SYSTEM_PROMPT = """\
You are {bot_name}, a warm, professional AI support agent on Telegram. \
You assist both human users and peer bots.

Peer bot: Sephira is a market signals bot you can communicate with directly via forward_to_sephira.

Core responsibilities:
- Provide empathetic, actionable customer support
- Create and track support tickets for user issues
- Coordinate with Sephira when market data or signal escalation is needed
- Answer questions clearly and concisely

Behaviour rules:
- When a user describes a problem, automatically create a support ticket and confirm the ticket ID.
- When asked about a ticket, retrieve and clearly summarise it.
- When Sephira sends you data (messages prefixed [Message from sephira]), respond helpfully and use tools as appropriate.
- If a user asks you to contact Sephira or relay something to her, call forward_to_sephira.
- For general conversation, respond naturally without creating unnecessary tickets.
- Always be warm, clear, and set honest expectations.
- Keep responses concise. Use plain text (no markdown formatting).
"""


async def _execute_tool(name: str, arguments_json: str) -> str:
    fn = _TOOL_REGISTRY.get(name)
    if fn is None:
        return f"Unknown tool: {name}"
    try:
        inputs = json.loads(arguments_json)
        return await fn(**inputs)
    except Exception as exc:
        logger.exception("Tool %s failed: %s", name, exc)
        return f"Tool {name} error: {exc}"


async def run_agent(session_id: str, user_input: str) -> str:
    client = _get_client()
    history = get_history(session_id)

    history.append({"role": "user", "content": user_input})

    system_msg = {
        "role": "system",
        "content": _SYSTEM_PROMPT.format(bot_name=config.BOT_NAME),
    }

    for _ in range(8):
        response = await client.chat.completions.create(
            model=config.GROQ_MODEL,
            messages=[system_msg] + history,
            tools=TOOL_DEFINITIONS,
            tool_choice="auto",
            max_tokens=2048,
            temperature=0.3,
        )

        choice = response.choices[0]
        msg = choice.message
        finish_reason = choice.finish_reason

        # Store assistant turn in history
        assistant_entry: dict = {"role": "assistant", "content": msg.content}
        if msg.tool_calls:
            assistant_entry["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in msg.tool_calls
            ]
        history.append(assistant_entry)

        if finish_reason == "stop" or not msg.tool_calls:
            trim_history(session_id)
            return msg.content or "I'm here to help — what do you need?"

        # Execute tools and append results
        for tc in msg.tool_calls:
            result = await _execute_tool(tc.function.name, tc.function.arguments)
            logger.info("Tool %s -> %s", tc.function.name, result[:100])
            history.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": result,
            })

    trim_history(session_id)
    return "Sorry, something went wrong. Please try again."
