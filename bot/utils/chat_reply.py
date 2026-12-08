"""
Reply in the same Telegram chat where the user wrote
(private → private, group → group, including forum topics).
"""
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, Message

from bot.utils.log import set_up_logger

logger = set_up_logger("utils.chat_reply")


def origin_chat_id(source: Message | CallbackQuery) -> int:
    if isinstance(source, CallbackQuery):
        return source.message.chat.id
    return source.chat.id


def _thread_id(message: Message):
    if getattr(message, "is_topic_message", False):
        return message.message_thread_id
    return None


def _is_private(message: Message) -> bool:
    return getattr(message.chat, "type", None) in (ChatType.PRIVATE, "private")


def _with_private_menu(message: Message, kwargs: dict, user_id: int | None = None) -> dict:
    """If private and no markup given, attach the mode-appropriate reply keyboard.

    Does not override an explicit InlineKeyboardMarkup (add-flow buttons).
    Callers that send inline in private must re-assert the reply menu afterwards
    (see private_menu.restore_private_menu).
    """
    if not _is_private(message):
        return kwargs
    if kwargs.get("reply_markup") is not None:
        return kwargs
    from bot.commands.private_menu import private_keyboard_for_user

    uid = user_id
    if uid is None and message.from_user and not message.from_user.is_bot:
        uid = message.from_user.id
    kwargs = dict(kwargs)
    kwargs["reply_markup"] = private_keyboard_for_user(uid)
    return kwargs


async def reply_text(message: Message, text: str, **kwargs):
    """Send text in the user's chat, quoting their message when possible."""
    kwargs = _with_private_menu(message, kwargs)
    try:
        return await message.reply(text, **kwargs)
    except TelegramBadRequest as e:
        logger.warning("reply() failed (%s); sending to same chat without quote", e)
        return await message.bot.send_message(
            chat_id=message.chat.id,
            text=text,
            message_thread_id=_thread_id(message),
            **kwargs,
        )


async def reply_photo(message: Message, **kwargs):
    """Send a photo in the user's chat, quoting their message when possible."""
    # Photos in the add-flow use InlineKeyboardMarkup; do not replace it.
    # When no markup, keep the private reply menu.
    if not isinstance(kwargs.get("reply_markup"), InlineKeyboardMarkup):
        kwargs = _with_private_menu(message, kwargs)
    try:
        return await message.reply_photo(**kwargs)
    except TelegramBadRequest as e:
        logger.warning(
            "reply_photo() failed (%s); sending to same chat without quote", e
        )
        return await message.bot.send_photo(
            chat_id=message.chat.id,
            message_thread_id=_thread_id(message),
            **kwargs,
        )


async def send_in_origin_chat(
    message: Message, text: str, user_id: int | None = None, **kwargs
):
    """Post text in the same chat/topic without quoting (used before deleting a message)."""
    kwargs = _with_private_menu(message, kwargs, user_id=user_id)
    return await message.bot.send_message(
        chat_id=message.chat.id,
        text=text,
        message_thread_id=_thread_id(message),
        **kwargs,
    )


async def reply_callback_text(callback: CallbackQuery, text: str, **kwargs):
    """Continue the order/search dialogue in the same chat as the inline message."""
    uid = callback.from_user.id if callback.from_user else None
    sent = await send_in_origin_chat(callback.message, text, user_id=uid, **kwargs)
    # Track cancel/added replies so mode switches can wipe them.
    if uid and callback.message and _is_private(callback.message):
        from bot.utils.private_mode import track_msg

        track_msg(uid, getattr(sent, "message_id", None))
        # Result card itself is also search UI.
        track_msg(uid, callback.message.message_id)
    return sent
