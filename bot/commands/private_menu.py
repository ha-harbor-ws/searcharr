"""Private-chat reply keyboard: search and AI talk."""
from aiogram import F, Router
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
    MODE_IDLE,
    MODE_TALK,
    awaiting_kind,
    clear_state,
    get_state,
    set_state,
)
from bot.utils.text import translate
from bot.utils.log import set_up_logger
import settings

logger = set_up_logger("commands.private_menu")

CB_SEARCH_SERIES = "ui:search:series"
CB_SEARCH_MOVIE = "ui:search:movie"
CB_TALK_END = "ui:talk:end"
# Telegram left-aligns button text and trims ASCII/braille spaces.
# Ideographic spaces (U+3000) keep width; word joiners stop edge-trimming
# so the title stays visually centered in a stretched button.
_BTN_FILL = "\u3000"
_BTN_JOIN = "\u2060"
# Inline button text max is 64 chars; fill most of it so leftover
# empty space is not left-aligned to one side.
_BTN_WIDTH = 32


def _wide_inline_label(label: str) -> str:
    text = (label or "").strip()
    extra = max(0, _BTN_WIDTH - len(text))
    left = extra // 2
    right = extra - left
    return f"{_BTN_JOIN}{_BTN_FILL * left}{text}{_BTN_FILL * right}{_BTN_JOIN}"


class PrivateChat(Filter):
    async def __call__(self, message: Message) -> bool:
        return message.chat.type == ChatType.PRIVATE


class TranslatedText(Filter):
    def __init__(self, lang_key: str):
        self.lang_key = lang_key

    async def __call__(self, message: Message) -> bool:
        return (message.text or "").strip() == translate(self.lang_key)


class AwaitingTitle(Filter):
    async def __call__(self, message: Message) -> bool:
        if message.chat.type != ChatType.PRIVATE or not message.from_user:
            return False
        if not (message.text or "").strip():
            return False
        if (message.text or "").startswith("/"):
            return False
        return awaiting_kind(message.from_user.id) is not None


def private_main_keyboard() -> ReplyKeyboardMarkup:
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


def search_kind_inline() -> InlineKeyboardMarkup | None:
    buttons = []
    if settings.sonarr_enabled:
        buttons.append(
            InlineKeyboardButton(
                text=_wide_inline_label(translate("private_series")),
                callback_data=CB_SEARCH_SERIES,
            )
        )
    if settings.radarr_enabled:
        buttons.append(
            InlineKeyboardButton(
                text=_wide_inline_label(translate("private_movie")),
                callback_data=CB_SEARCH_MOVIE,
            )
        )
    if not buttons:
        return None
    # One row: both buttons share the full message width.
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def end_talk_inline() -> InlineKeyboardMarkup:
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


async def _delete_msg(bot, chat_id: int, msg_id):
    if not msg_id:
        return
    try:
        await bot.delete_message(chat_id, msg_id)
    except Exception as e:
        logger.debug("Could not delete search UI message %s: %s", msg_id, e)


async def _delete_search_ui(bot, chat_id: int, user_id: int):
    """Remove «Что ищем?», inline buttons and «Введите название:»."""
    state = get_state(user_id)
    await _delete_msg(bot, chat_id, state.get("pick_msg_id"))
    await _delete_msg(bot, chat_id, state.get("prompt_msg_id"))


async def _delete_prompt_only(bot, chat_id: int, user_id: int):
    await _delete_msg(bot, chat_id, get_state(user_id).get("prompt_msg_id"))


async def on_search_button(message: Message, app):
    if not authenticated(message.from_user.id):
        return
    await _delete_search_ui(message.bot, message.chat.id, message.from_user.id)
    clear_state(message.from_user.id)
    markup = search_kind_inline()
    if not markup:
        await send_with_private_keyboard(message, translate("no_features"))
        return
    sent = await message.answer(translate("private_search_pick"), reply_markup=markup)
    set_state(message.from_user.id, pick_msg_id=sent.message_id, prompt_msg_id=None)


async def on_talk_button(message: Message, app):
    if not authenticated(message.from_user.id):
        return
    if not getattr(app, "ai", None) or not app.ai.enabled:
        await send_with_private_keyboard(message, translate("ai_disabled"))
        return
    from bot.utils.ai_prefs import is_private_enabled

    if not is_private_enabled():
        await send_with_private_keyboard(message, translate("ai_private_disabled"))
        return
    set_state(message.from_user.id, mode=MODE_TALK)
    app.ai.clear_context(f"user:{message.from_user.id}")
    await send_with_private_keyboard(message, translate("private_talk_ready"))


async def on_awaited_title(message: Message, app):
    if not authenticated(message.from_user.id):
        return
    kind = awaiting_kind(message.from_user.id)
    if kind not in ("movie", "series"):
        clear_state(message.from_user.id)
        return
    title = (message.text or "").strip()
    await _delete_search_ui(message.bot, message.chat.id, message.from_user.id)
    set_state(message.from_user.id, mode=MODE_IDLE, kind=None, pick_msg_id=None, prompt_msg_id=None)
    await run_media_search(message, app, kind, title)


async def handle_private_ui_callback(callback: CallbackQuery, app) -> bool:
    """Handle ui:* callbacks. Returns True if consumed."""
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
        await _delete_prompt_only(message.bot, message.chat.id, user_id)
        prompt = await message.answer(
            translate("private_enter_title"),
            reply_markup=private_main_keyboard(),
        )
        set_state(
            user_id,
            mode=MODE_AWAIT_TITLE,
            kind="series",
            pick_msg_id=message.message_id,
            prompt_msg_id=prompt.message_id,
        )
        await callback.answer()
        return True

    if data == CB_SEARCH_MOVIE:
        if not settings.radarr_enabled:
            await callback.answer(translate("radarr_disabled"), show_alert=True)
            return True
        await _delete_prompt_only(message.bot, message.chat.id, user_id)
        prompt = await message.answer(
            translate("private_enter_title"),
            reply_markup=private_main_keyboard(),
        )
        set_state(
            user_id,
            mode=MODE_AWAIT_TITLE,
            kind="movie",
            pick_msg_id=message.message_id,
            prompt_msg_id=prompt.message_id,
        )
        await callback.answer()
        return True

    if data == CB_TALK_END:
        clear_state(user_id)
        try:
            await message.edit_reply_markup(reply_markup=None)
        except Exception:
            pass
        await message.answer(
            translate("private_talk_ended"),
            reply_markup=private_main_keyboard(),
        )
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
        on_awaited_title,
        AwaitingTitle(),
    )
