"""
Searcharr
Sonarr & Radarr Telegram Bot
Command Handlers Registration (Aiogram)
By Todd Roberts
https://github.com/toddrob99/searcharr
"""
from aiogram import Router
from aiogram.filters import Command

import settings
from bot.utils.auth import password_command_aliases
from bot.commands.start import start_command
from bot.commands.help import help_command
from bot.commands.series import series_command
from bot.commands.movie import movie_command
from bot.commands.users import users_command
from bot.commands.private_menu import register_private_menu
from bot.commands.ai_chat import register_ai_handlers


def create_commands_router(app) -> Router:
    """Create and configure the commands router."""
    router = Router(name="commands")
    logger = app.logger

    aliases = settings.searcharr_help_command_aliases
    logger.debug(f"Registering help commands: {aliases}")
    router.message.register(help_command, Command(*aliases))

    aliases = password_command_aliases()
    logger.debug(f"Registering auth commands: {aliases}")
    router.message.register(start_command, Command(*aliases))

    if app.sonarr:
        aliases = settings.sonarr_series_command_aliases
        logger.debug(f"Registering series commands: {aliases}")
        router.message.register(series_command, Command(*aliases))

    if app.radarr:
        aliases = settings.radarr_movie_command_aliases
        logger.debug(f"Registering movie commands: {aliases}")
        router.message.register(movie_command, Command(*aliases))

    aliases = settings.searcharr_users_command_aliases
    logger.debug(f"Registering users commands: {aliases}")
    router.message.register(users_command, Command(*aliases))

    # Private reply-keyboard UI before AI free-text
    register_private_menu(router, app)

    # AI last so /series /movie /help keep priority over free-text chat
    if getattr(app, "ai", None) and app.ai.enabled:
        register_ai_handlers(router, app)

    return router
