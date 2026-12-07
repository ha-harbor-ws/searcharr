"""
Searcharr
Sonarr & Radarr Telegram Bot
Start Command Handler
By Todd Roberts
https://github.com/toddrob99/searcharr
"""
from aiogram.filters import CommandObject
from aiogram.types import Message

from bot.utils.auth import add_user, authenticated, password_command_aliases
from bot.utils.text import strip_entities, translate
from bot.commands.private_menu import send_with_private_keyboard
from bot.utils.log import set_up_logger
import settings

logger = set_up_logger("commands.start")


def _help_commands():
    return " OR ".join(
        [f"`/{c}`" for c in settings.searcharr_help_command_aliases]
    )


def _password_hints(kind="password"):
    return " OR ".join(
        [f"`/{c} <{translate(kind)}>`" for c in password_command_aliases()]
    )


async def start_command(message: Message, command: CommandObject, app):
    """Handle /start and /pass for user and admin authentication."""
    username = message.from_user.username if message.from_user else None
    logger.debug(f"Received auth cmd from [{username}] cmd=[{command.command}]")

    password = (command.args or "").strip() or strip_entities(message)
    admin_password = (getattr(settings, "searcharr_admin_password", "") or "").strip()
    user_password = (getattr(settings, "searcharr_password", "") or "")

    if not password:
        await message.answer(
            translate("auth_required", commands=_password_hints("password"))
        )
        return

    if admin_password and password == admin_password:
        add_user(
            id=message.from_user.id,
            username=str(username),
            admin=1,
        )
        logger.info(
            "Admin registered via /%s user_id=%s username=%s",
            command.command,
            message.from_user.id,
            username,
        )
        await send_with_private_keyboard(
            message,
            translate("admin_auth_success", commands=_help_commands()),
        )
        return

    if authenticated(message.from_user.id):
        await send_with_private_keyboard(
            message,
            translate("already_authenticated", commands=_help_commands()),
        )
        return

    if password == user_password:
        add_user(
            id=message.from_user.id,
            username=str(username),
        )
        logger.info(
            "User registered via /%s user_id=%s username=%s",
            command.command,
            message.from_user.id,
            username,
        )
        await send_with_private_keyboard(
            message,
            translate("auth_successful", commands=_help_commands()),
        )
        return

    await message.answer(translate("incorrect_pw"))
