"""
Searcharr
Sonarr & Radarr Telegram Bot
Movie Command Handler
By Todd Roberts
https://github.com/toddrob99/searcharr
"""
from aiogram.types import Message

from bot.commands.media_search import run_media_search
from bot.utils.auth import authenticated, password_command_aliases
from bot.utils.private_mode import clear_state
from bot.utils.text import strip_entities, translate
from bot.utils.chat_reply import reply_text
from bot.utils.log import set_up_logger
import settings

logger = set_up_logger("commands.movie")


async def movie_command(message: Message, app):
    """Handle the /movie command to search for and add movies."""
    username = message.from_user.username if message.from_user else None
    logger.debug(f"Received movie cmd from [{username}]")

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

    if not settings.radarr_enabled:
        await reply_text(message, translate("radarr_disabled"))
        return

    title = strip_entities(message)
    if not title:
        x_title = translate("title").title()
        await reply_text(
            message,
            translate(
                "include_movie_title_in_cmd",
                commands=" OR ".join(
                    [
                        f"`/{c} {x_title}`"
                        for c in settings.radarr_movie_command_aliases
                    ]
                ),
            ),
        )
        return

    await run_media_search(message, app, "movie", title)
