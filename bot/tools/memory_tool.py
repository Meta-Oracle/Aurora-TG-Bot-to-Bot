"""Per-session conversation history (in-memory, keyed by session ID)."""

_histories: dict[str, list] = {}
_MAX_MESSAGES = 40


def get_history(session_id: str) -> list:
    if session_id not in _histories:
        _histories[session_id] = []
    return _histories[session_id]


def clear_history(session_id: str) -> None:
    _histories.pop(session_id, None)


def trim_history(session_id: str) -> None:
    history = _histories.get(session_id)
    if history and len(history) > _MAX_MESSAGES:
        _histories[session_id] = history[-_MAX_MESSAGES:]
