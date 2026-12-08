"""
Reply in the same Telegram chat where the user wrote
(private → private, group → group, including forum topics).
"""
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, Message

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


async def reply_text(message: Message, text: str, **kwargs):
    """Send text in the user's chat, quoting their message when possible."""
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


async def send_in_origin_chat(message: Message, text: str, **kwargs):
    """Post text in the same chat/topic without quoting (used before deleting a message)."""
    # Keep the private Искать/Поговорить keyboard after cancel/add replies.
    if (
        kwargs.get("reply_markup") is None
        and getattr(message.chat, "type", None) == "private"
    ):
        from bot.commands.private_menu import private_main_keyboard

        kwargs["reply_markup"] = private_main_keyboard()
    return await message.bot.send_message(
        chat_id=message.chat.id,
        text=text,
        message_thread_id=_thread_id(message),
        **kwargs,
    )


async def reply_callback_text(callback: CallbackQuery, text: str, **kwargs):
    """Continue the order/search dialogue in the same chat as the inline message."""
    sent = await send_in_origin_chat(callback.message, text, **kwargs)
    # Track cancel/added replies so switching Искать↔Поговорить can wipe them.
    if (
        callback.from_user
        and callback.message
        and getattr(callback.message.chat, "type", None) == "private"
    ):
        from bot.utils.private_mode import track_msg

        track_msg(callback.from_user.id, getattr(sent, "message_id", None))
        # Result card itself is also search UI.
        track_msg(callback.from_user.id, callback.message.message_id)
    return sent
