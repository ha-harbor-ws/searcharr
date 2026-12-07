"""
Searcharr
Sonarr & Radarr Telegram Bot
Series Command Handler
By Todd Roberts
https://github.com/toddrob99/searcharr
"""
from aiogram.types import Message

from bot.commands.media_search import run_media_search
from bot.utils.auth import authenticated, password_command_aliases
from bot.utils.private_mode import clear_state
from bot.utils.text import strip_entities, translate
from bot.utils.chat_reply import reply_text
import settings


async def series_command(message: Message, app):
    """Handle the /series command to search for and add TV series."""
    logger = app.logger
    username = message.from_user.username if message.from_user else None
    logger.debug(f"Received series cmd from [{username}]")

    if message.from_user:
        clear_state(message.from_user.id)

    if not authenticated(message.from_user.id):
        await reply_text(
            message,
            translate(
                "auth_required",
                commands=" OR ".join(
                    [
                        f"`/{c} <{translate('password')}>`"
                        for c in password_command_aliases()
                    ]
                ),
            ),
        )
        return

    if not settings.sonarr_enabled:
        await reply_text(message, translate("sonarr_disabled"))
        return

    title = strip_entities(message)
    if not title:
        x_title = translate("title").title()
        await reply_text(
            message,
            translate(
                "include_series_title_in_cmd",
                commands=" OR ".join(
                    [
                        f"`/{c} {x_title}`"
                        for c in settings.sonarr_series_command_aliases
                    ]
                ),
            ),
        )
        return

    await run_media_search(message, app, "series", title)
