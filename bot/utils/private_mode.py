"""In-memory private-chat UI modes (search title / AI talk)."""
from threading import Lock

MODE_IDLE = "idle"
MODE_PICK = "pick"
MODE_AWAIT_TITLE = "await_title"
MODE_TALK = "talk"

_lock = Lock()
_states = {}


def get_state(user_id: int) -> dict:
    with _lock:
        return dict(_states.get(user_id) or {"mode": MODE_IDLE, "ui_msg_ids": []})


def set_state(user_id: int, **fields):
    with _lock:
        current = dict(_states.get(user_id) or {"mode": MODE_IDLE, "ui_msg_ids": []})
        if "ui_msg_ids" not in current or not isinstance(current.get("ui_msg_ids"), list):
            current["ui_msg_ids"] = list(current.get("ui_msg_ids") or [])
        current.update(fields)
        _states[user_id] = current


def clear_state(user_id: int):
    with _lock:
        _states.pop(user_id, None)


def is_talking(user_id: int) -> bool:
    return get_state(user_id).get("mode") == MODE_TALK


def is_searching(user_id: int) -> bool:
    return get_state(user_id).get("mode") in (MODE_PICK, MODE_AWAIT_TITLE)


def awaiting_kind(user_id: int):
    state = get_state(user_id)
    if state.get("mode") == MODE_AWAIT_TITLE:
        return state.get("kind")
    return None


def track_msg(user_id: int, msg_id):
    """Remember a bot UI message so it can be cleaned when switching modes."""
    if not user_id or not msg_id:
        return
    with _lock:
        current = dict(_states.get(user_id) or {"mode": MODE_IDLE, "ui_msg_ids": []})
        ids = list(current.get("ui_msg_ids") or [])
        if msg_id not in ids:
            ids.append(msg_id)
        current["ui_msg_ids"] = ids
        _states[user_id] = current


def take_tracked_msgs(user_id: int) -> list:
    """Return and clear tracked UI message ids for a user."""
    with _lock:
        current = dict(_states.get(user_id) or {})
        ids = list(current.get("ui_msg_ids") or [])
        # Also include legacy single-id fields from older state shapes.
        for key in ("pick_msg_id", "prompt_msg_id", "talk_msg_id"):
            mid = current.get(key)
            if mid and mid not in ids:
                ids.append(mid)
        if user_id in _states:
            _states[user_id]["ui_msg_ids"] = []
            _states[user_id]["pick_msg_id"] = None
            _states[user_id]["prompt_msg_id"] = None
            _states[user_id]["talk_msg_id"] = None
        return ids
