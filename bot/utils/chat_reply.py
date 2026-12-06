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
    return await message.bot.send_message(
        chat_id=message.chat.id,
        text=text,
        message_thread_id=_thread_id(message),
        **kwargs,
    )


async def reply_callback_text(callback: CallbackQuery, text: str, **kwargs):
    """Continue the order/search dialogue in the same chat as the inline message."""
    return await send_in_origin_chat(callback.message, text, **kwargs)
