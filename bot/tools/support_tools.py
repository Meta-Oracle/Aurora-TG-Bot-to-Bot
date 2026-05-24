"""Support ticket management tools."""
import json
import os
import uuid
from datetime import datetime, timezone

import config

_tickets: dict[str, dict] = {}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _save() -> None:
    with open(config.SUPPORT_TICKETS_FILE, "w", encoding="utf-8") as f:
        json.dump(_tickets, f, indent=2)


def _load() -> None:
    global _tickets
    if os.path.exists(config.SUPPORT_TICKETS_FILE):
        with open(config.SUPPORT_TICKETS_FILE, encoding="utf-8") as f:
            _tickets = json.load(f)


async def create_ticket(user_id: str, title: str, description: str, priority: str = "medium") -> str:
    """Create a new support ticket."""
    ticket_id = uuid.uuid4().hex[:8].upper()
    _tickets[ticket_id] = {
        "id": ticket_id,
        "user_id": user_id,
        "title": title,
        "description": description,
        "priority": priority,
        "status": "open",
        "created_at": _now(),
        "updated_at": _now(),
        "notes": [],
    }
    _save()
    return f"Ticket #{ticket_id} created: '{title}' (Priority: {priority.upper()})"


async def update_ticket(ticket_id: str, status: str = None, note: str = None) -> str:
    """Update a ticket's status or add a note."""
    ticket_id = ticket_id.upper()
    ticket = _tickets.get(ticket_id)
    if not ticket:
        return f"Ticket #{ticket_id} not found."
    if status:
        ticket["status"] = status
    if note:
        ticket["notes"].append({"text": note, "timestamp": _now()})
    ticket["updated_at"] = _now()
    _save()
    return f"Ticket #{ticket_id} updated. Status: {ticket['status'].upper()}"


async def list_tickets(status: str = None, user_id: str = None) -> str:
    """List tickets, optionally filtered."""
    tickets = list(_tickets.values())
    if status:
        tickets = [t for t in tickets if t["status"] == status]
    if user_id:
        tickets = [t for t in tickets if t["user_id"] == user_id]
    if not tickets:
        return "No tickets found."
    lines = [
        f"#{t['id']} [{t['status'].upper()}] {t['priority'].upper()} — {t['title']}"
        for t in tickets[-10:]
    ]
    return "\n".join(lines)


async def get_ticket(ticket_id: str) -> str:
    """Get full details of a ticket."""
    ticket_id = ticket_id.upper()
    t = _tickets.get(ticket_id)
    if not t:
        return f"Ticket #{ticket_id} not found."
    notes = "\n".join(f"  • {n['text']}" for n in t["notes"]) or "  (none)"
    return (
        f"Ticket #{t['id']}\n"
        f"Title:       {t['title']}\n"
        f"Status:      {t['status'].upper()}\n"
        f"Priority:    {t['priority'].upper()}\n"
        f"User:        {t['user_id']}\n"
        f"Created:     {t['created_at']}\n"
        f"Description: {t['description']}\n"
        f"Notes:\n{notes}"
    )


_load()
