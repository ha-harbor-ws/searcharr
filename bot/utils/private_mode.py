"""In-memory private-chat UI modes (search title / AI talk)."""
from threading import Lock

MODE_IDLE = "idle"
MODE_AWAIT_TITLE = "await_title"
MODE_TALK = "talk"

_lock = Lock()
_states = {}


def get_state(user_id: int) -> dict:
    with _lock:
        return dict(_states.get(user_id) or {"mode": MODE_IDLE})


def set_state(user_id: int, **fields):
    with _lock:
        current = dict(_states.get(user_id) or {"mode": MODE_IDLE})
        current.update(fields)
        _states[user_id] = current


def clear_state(user_id: int):
    with _lock:
        _states.pop(user_id, None)


def is_talking(user_id: int) -> bool:
    return get_state(user_id).get("mode") == MODE_TALK


def awaiting_kind(user_id: int):
    state = get_state(user_id)
    if state.get("mode") == MODE_AWAIT_TITLE:
        return state.get("kind")
    return None
