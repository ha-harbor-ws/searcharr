"""Private-chat reply keyboard: search and AI talk.

Telegram allows only one reply_markup per message (reply XOR inline).
Idle menu is Искать/Поговорить. Inside a mode those two are hidden:
search → Сериал/Фильм + Закончить поиск; talk → Закончить разговор.
"""
from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Filter
from aiogram.types import (
    CallbackQuery,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    Message,
    ReplyKeyboardMarkup,
)

from bot.commands.media_search import run_media_search
from bot.utils.auth import authenticated
from bot.utils.private_mode import (
    MODE_AWAIT_TITLE,
    MODE_PICK,
    MODE_TALK,
    awaiting_kind,
    clear_state,
    get_state,
    is_searching,
    set_state,
    take_tracked_msgs,
    track_msg,
)
from bot.utils.text import translate
from bot.utils.log import set_up_logger
import settings

logger = set_up_logger("commands.private_menu")

CB_SEARCH_SERIES = "ui:search:series"
CB_SEARCH_MOVIE = "ui:search:movie"
CB_TALK_END = "ui:talk:end"


class PrivateChat(Filter):
    async def __call__(self, message: Message) -> bool:
        return message.chat.type == ChatType.PRIVATE


class TranslatedText(Filter):
    def __init__(self, lang_key: str):
        self.lang_key = lang_key

    async def __call__(self, message: Message) -> bool:
        return (message.text or "").strip() == translate(self.lang_key)


def _reserved_search_texts() -> set[str]:
    return {
        translate("private_end_search"),
        translate("private_series"),
        translate("private_movie"),
        translate("private_search"),
        translate("private_talk"),
        translate("private_end_talk"),
    }


class AwaitingTitle(Filter):
    async def __call__(self, message: Message) -> bool:
        if message.chat.type != ChatType.PRIVATE or not message.from_user:
            return False
        text = (message.text or "").strip()
        if not text or text.startswith("/"):
            return False
        if text in _reserved_search_texts():
            return False
        return awaiting_kind(message.from_user.id) is not None


class SearchingNow(Filter):
    async def __call__(self, message: Message) -> bool:
        if message.chat.type != ChatType.PRIVATE or not message.from_user:
            return False
        return is_searching(message.from_user.id)


class TalkingNow(Filter):
    async def __call__(self, message: Message) -> bool:
        if message.chat.type != ChatType.PRIVATE or not message.from_user:
            return False
        return get_state(message.from_user.id).get("mode") == MODE_TALK


def private_main_keyboard() -> ReplyKeyboardMarkup:
    """Idle private menu: Искать | Поговорить."""
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text=translate("private_search")),
                KeyboardButton(text=translate("private_talk")),
            ]
        ],
        resize_keyboard=True,
        is_persistent=True,
    )


def private_search_pick_keyboard() -> ReplyKeyboardMarkup:
    """Search mode only: Сериал/Фильм + Закончить поиск (no Искать/Поговорить)."""
    kind_row = []
    if settings.sonarr_enabled:
        kind_row.append(KeyboardButton(text=translate("private_series")))
    if settings.radarr_enabled:
        kind_row.append(KeyboardButton(text=translate("private_movie")))
    rows = []
    if kind_row:
        rows.append(kind_row)
    rows.append([KeyboardButton(text=translate("private_end_search"))])
    return ReplyKeyboardMarkup(
        keyboard=rows,
        resize_keyboard=True,
        is_persistent=True,
    )


def private_talk_keyboard() -> ReplyKeyboardMarkup:
    """Talk mode only: Закончить разговор (no Искать/Поговорить)."""
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=translate("private_end_talk"))]],
        resize_keyboard=True,
        is_persistent=True,
    )


def private_keyboard_for_user(user_id: int | None) -> ReplyKeyboardMarkup:
    """Reply keyboard matching the user's current private mode."""
    if not user_id:
        return private_main_keyboard()
    mode = get_state(user_id).get("mode")
    if mode == MODE_TALK:
        return private_talk_keyboard()
    if mode in (MODE_PICK, MODE_AWAIT_TITLE):
        return private_search_pick_keyboard()
    return private_main_keyboard()


def search_kind_inline() -> InlineKeyboardMarkup | None:
    """Legacy inline pick (kept for old messages still in chat)."""
    buttons = []
    if settings.sonarr_enabled:
        buttons.append(
            InlineKeyboardButton(
                text=translate("private_series"),
                callback_data=CB_SEARCH_SERIES,
            )
        )
    if settings.radarr_enabled:
        buttons.append(
            InlineKeyboardButton(
                text=translate("private_movie"),
                callback_data=CB_SEARCH_MOVIE,
            )
        )
    if not buttons:
        return None
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def end_talk_inline() -> InlineKeyboardMarkup:
    """Legacy end-talk inline (kept for old AI replies still in chat)."""
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=translate("private_end_talk"),
                    callback_data=CB_TALK_END,
                )
            ]
        ]
    )


def is_private_message(message: Message) -> bool:
    return message.chat.type == ChatType.PRIVATE


async def send_with_private_keyboard(message: Message, text: str, **kwargs):
    """Answer in private with the persistent Искать / Поговорить keyboard."""
    if is_private_message(message):
        kwargs.setdefault("reply_markup", private_main_keyboard())
    return await message.answer(text, **kwargs)


def _restore_menu_text(user_id: int | None, text: str | None = None) -> str:
    """Telegram/local Bot API reject empty and whitespace-only message text."""
    body = (text or "").strip()
    if body:
        return body
    if user_id:
        mode = get_state(user_id).get("mode")
        if mode in (MODE_PICK, MODE_AWAIT_TITLE):
            body = (translate("private_search_pick") or "").strip()
        elif mode == MODE_TALK:
            body = (translate("private_talk_ready") or "").strip()
    # ASCII fallback only — thin/zero-width spaces are treated as empty by local API.
    return body or "."


async def restore_private_menu(
    message: Message,
    text: str | None = None,
    user_id: int | None = None,
):
    """Re-assert the mode-appropriate reply keyboard after inline-only messages."""
    if not is_private_message(message):
        return None
    uid = user_id or (message.from_user.id if message.from_user else None)
    body = _restore_menu_text(uid, text)
    return await message.answer(body, reply_markup=private_keyboard_for_user(uid))


async def _delete_msg(bot, chat_id: int, msg_id):
    if not msg_id:
        return
    try:
        await bot.delete_message(chat_id, msg_id)
    except Exception as e:
        logger.debug("Could not delete UI message %s: %s", msg_id, e)


async def clear_private_ui(bot, chat_id: int, user_id: int):
    """Delete all tracked bot messages for this private-mode session."""
    for msg_id in take_tracked_msgs(user_id):
        await _delete_msg(bot, chat_id, msg_id)


async def _delete_user_button_message(message: Message):
    """Hide reply-keyboard press text (e.g. «Искать») from the private chat."""
    try:
        await message.delete()
    except Exception as e:
        logger.debug("Could not delete user button message: %s", e)


async def _begin_await_title(message: Message, user_id: int, kind: str):
    """Ask for a title; stay on the search-mode reply keyboard."""
    state = get_state(user_id)
    await _delete_msg(message.bot, message.chat.id, state.get("prompt_msg_id"))
    prompt = await message.answer(
        translate("private_enter_title"),
        reply_markup=private_search_pick_keyboard(),
    )
    if state.get("pick_msg_id"):
        track_msg(user_id, state["pick_msg_id"])
    track_msg(user_id, prompt.message_id)
    set_state(
        user_id,
        mode=MODE_AWAIT_TITLE,
        kind=kind,
        pick_msg_id=state.get("pick_msg_id"),
        prompt_msg_id=prompt.message_id,
    )


async def on_search_button(message: Message, app):
    if not authenticated(message.from_user.id):
        return
    user_id = message.from_user.id
    await _delete_user_button_message(message)
    await clear_private_ui(message.bot, message.chat.id, user_id)
    clear_state(user_id)

    if not settings.sonarr_enabled and not settings.radarr_enabled:
        sent = await send_with_private_keyboard(message, translate("no_features"))
        track_msg(user_id, getattr(sent, "message_id", None))
        return

    # Reply keyboard carries both menu and Сериал/Фильм — no inline needed.
    sent = await message.answer(
        translate("private_search_pick"),
        reply_markup=private_search_pick_keyboard(),
    )
    set_state(user_id, mode=MODE_PICK, kind=None, pick_msg_id=sent.message_id)
    track_msg(user_id, sent.message_id)


async def on_talk_button(message: Message, app):
    if not authenticated(message.from_user.id):
        return
    user_id = message.from_user.id
    await _delete_user_button_message(message)
    await clear_private_ui(message.bot, message.chat.id, user_id)
    clear_state(user_id)
    if not getattr(app, "ai", None) or not app.ai.enabled:
        sent = await send_with_private_keyboard(message, translate("ai_disabled"))
        track_msg(user_id, getattr(sent, "message_id", None))
        return
    from bot.utils.ai_prefs import is_private_enabled

    if not is_private_enabled():
        sent = await send_with_private_keyboard(
            message, translate("ai_private_disabled")
        )
        track_msg(user_id, getattr(sent, "message_id", None))
        return
    set_state(user_id, mode=MODE_TALK)
    app.ai.clear_context(f"user:{user_id}")
    sent = await message.answer(
        translate("private_talk_ready"),
        reply_markup=private_talk_keyboard(),
    )
    track_msg(user_id, getattr(sent, "message_id", None))
    set_state(user_id, talk_msg_id=getattr(sent, "message_id", None))


async def on_series_pick_button(message: Message, app):
    if not authenticated(message.from_user.id):
        return
    if not settings.sonarr_enabled:
        await send_with_private_keyboard(message, translate("sonarr_disabled"))
        return
    user_id = message.from_user.id
    await _delete_user_button_message(message)
    await _begin_await_title(message, user_id, "series")


async def on_movie_pick_button(message: Message, app):
    if not authenticated(message.from_user.id):
        return
    if not settings.radarr_enabled:
        await send_with_private_keyboard(message, translate("radarr_disabled"))
        return
    user_id = message.from_user.id
    await _delete_user_button_message(message)
    await _begin_await_title(message, user_id, "movie")


async def on_end_search_button(message: Message, app):
    if not authenticated(message.from_user.id):
        return
    user_id = message.from_user.id
    await _delete_user_button_message(message)
    await clear_private_ui(message.bot, message.chat.id, user_id)
    clear_state(user_id)
    sent = await message.answer(
        translate("private_search_ended"),
        reply_markup=private_main_keyboard(),
    )
    track_msg(user_id, getattr(sent, "message_id", None))


async def on_end_talk_button(message: Message, app):
    if not authenticated(message.from_user.id):
        return
    user_id = message.from_user.id
    await _delete_user_button_message(message)
    await clear_private_ui(message.bot, message.chat.id, user_id)
    clear_state(user_id)
    sent = await message.answer(
        translate("private_talk_ended"),
        reply_markup=private_main_keyboard(),
    )
    track_msg(user_id, getattr(sent, "message_id", None))


async def on_awaited_title(message: Message, app):
    if not authenticated(message.from_user.id):
        return
    user_id = message.from_user.id
    kind = awaiting_kind(user_id)
    if kind not in ("movie", "series"):
        clear_state(user_id)
        return
    title = (message.text or "").strip()
    # Remove «Что ищем?» + «Введите название:», keep room for the result card.
    state = get_state(user_id)
    await _delete_msg(message.bot, message.chat.id, state.get("pick_msg_id"))
    await _delete_msg(message.bot, message.chat.id, state.get("prompt_msg_id"))
    remaining = [
        mid
        for mid in (get_state(user_id).get("ui_msg_ids") or [])
        if mid not in (state.get("pick_msg_id"), state.get("prompt_msg_id"))
    ]
    # Stay in search mode until «Закончить поиск».
    set_state(
        user_id,
        mode=MODE_PICK,
        kind=None,
        pick_msg_id=None,
        prompt_msg_id=None,
        ui_msg_ids=remaining,
    )
    sent = await run_media_search(message, app, kind, title)
    if sent is not None:
        track_msg(user_id, getattr(sent, "message_id", None))


async def handle_private_ui_callback(callback: CallbackQuery, app) -> bool:
    """Handle legacy ui:* callbacks. Returns True if consumed."""
    data = callback.data or ""
    if not data.startswith("ui:"):
        return False

    message = callback.message
    if not message or message.chat.type != ChatType.PRIVATE:
        await callback.answer()
        return True
    if not callback.from_user or not authenticated(callback.from_user.id):
        await callback.answer()
        return True

    user_id = callback.from_user.id

    if data == CB_SEARCH_SERIES:
        if not settings.sonarr_enabled:
            await callback.answer(translate("sonarr_disabled"), show_alert=True)
            return True
        set_state(user_id, pick_msg_id=message.message_id)
        await _begin_await_title(message, user_id, "series")
        await callback.answer()
        return True

    if data == CB_SEARCH_MOVIE:
        if not settings.radarr_enabled:
            await callback.answer(translate("radarr_disabled"), show_alert=True)
            return True
        set_state(user_id, pick_msg_id=message.message_id)
        await _begin_await_title(message, user_id, "movie")
        await callback.answer()
        return True

    if data == CB_TALK_END:
        await clear_private_ui(message.bot, message.chat.id, user_id)
        clear_state(user_id)
        try:
            await message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        sent = await message.answer(
            translate("private_talk_ended"),
            reply_markup=private_main_keyboard(),
        )
        track_msg(user_id, getattr(sent, "message_id", None))
        await callback.answer()
        return True

    await callback.answer()
    return True


def register_private_menu(router: Router, app):
    router.message.register(
        on_search_button,
        PrivateChat(),
        TranslatedText("private_search"),
    )
    router.message.register(
        on_talk_button,
        PrivateChat(),
        TranslatedText("private_talk"),
    )
    router.message.register(
        on_series_pick_button,
        PrivateChat(),
        SearchingNow(),
        TranslatedText("private_series"),
    )
    router.message.register(
        on_movie_pick_button,
        PrivateChat(),
        SearchingNow(),
        TranslatedText("private_movie"),
    )
    router.message.register(
        on_end_search_button,
        PrivateChat(),
        SearchingNow(),
        TranslatedText("private_end_search"),
    )
    router.message.register(
        on_end_talk_button,
        PrivateChat(),
        TalkingNow(),
        TranslatedText("private_end_talk"),
    )
    router.message.register(
        on_awaited_title,
        AwaitingTitle(),
    )
