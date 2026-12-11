"""Shared Sonarr/Radarr lookup used by /movie, /series and private search UI."""
from aiogram.enums import ChatType
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import Message
from requests.exceptions import RequestException

from bot.utils.conversation import generate_cid, create_conversation
from bot.utils.formatting import prepare_response
from bot.utils.chat_reply import reply_photo, reply_text
from bot.utils.text import translate
from bot.utils.log import set_up_logger
import settings

logger = set_up_logger("commands.media_search")

FALLBACK_POSTER = (
    "https://artworks.thetvdb.com/banners/images/missing/movie.jpg"
)


async def _restore_menu_after_inline(message: Message):
    """Result cards use inline keyboards; re-assert private reply menu."""
    if getattr(message.chat, "type", None) not in (ChatType.PRIVATE, "private"):
        return None
    from bot.commands.private_menu import restore_private_menu
    from bot.utils.private_mode import track_msg

    try:
        # Explicit non-empty text — never rely on whitespace-only anchors.
        menu = await restore_private_menu(
            message,
            text=translate("private_search_pick"),
            user_id=message.from_user.id if message.from_user else None,
        )
    except Exception as e:
        logger.warning("Could not restore private menu after search: %s", e)
        return None
    if message.from_user and menu is not None:
        track_msg(message.from_user.id, getattr(menu, "message_id", None))
    return menu


async def run_media_search(message: Message, app, kind: str, title: str):
    """Look up a movie/series and show the existing add-flow poster.

    Returns the sent Message, or None if nothing was shown.
    """
    title = (title or "").strip()
    username = message.from_user.username if message.from_user else None

    if kind == "movie":
        if not settings.radarr_enabled or not app.radarr:
            return await reply_text(message, translate("radarr_disabled"))
        if not title:
            return await reply_text(message, translate("private_enter_title"))
        try:
            results = app.radarr.lookup_movie(title)
        except RequestException as e:
            logger.error("Radarr lookup failed for %r: %s", title, e)
            return await reply_text(message, translate("arr_unavailable"))
        empty_key = "no_matching_movies"
    else:
        if not settings.sonarr_enabled or not app.sonarr:
            return await reply_text(message, translate("sonarr_disabled"))
        if not title:
            return await reply_text(message, translate("private_enter_title"))
        try:
            results = app.sonarr.lookup_series(title)
        except RequestException as e:
            logger.error("Sonarr lookup failed for %r: %s", title, e)
            return await reply_text(message, translate("arr_unavailable"))
        empty_key = "no_matching_series"

    if not results:
        return await reply_text(message, translate(empty_key))

    cid = generate_cid()
    if not cid:
        return await reply_text(message, translate("unexpected_error"))

    create_conversation(
        id=cid,
        username=str(username),
        kind=kind,
        results=results,
    )

    item = results[0]
    reply_message, reply_markup = prepare_response(
        kind, item, cid, 0, len(results)
    )
    poster = item.get("remotePoster") or FALLBACK_POSTER

    try:
        sent = await reply_photo(
            message,
            photo=poster,
            caption=reply_message,
            reply_markup=reply_markup,
        )
    except TelegramBadRequest as e:
        err = str(e)
        if any(
            x in err
            for x in (
                "Wrong type of the web page content",
                "Wrong file identifier/http url specified",
                "Media_empty",
            )
        ):
            logger.error(
                "Error sending photo [%s]: %s. Using default poster.",
                poster,
                e,
            )
            sent = await reply_photo(
                message,
                photo=FALLBACK_POSTER,
                caption=reply_message,
                reply_markup=reply_markup,
            )
        else:
            raise

    await _restore_menu_after_inline(message)
    return sent

