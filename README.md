# Searcharr (HarborTVbot fork)
[![Docker Pulls](https://img.shields.io/docker/pulls/toddrob/searcharr?style=plastic)](https://hub.docker.com/r/toddrob/searcharr) [![release](https://github.com/toddrob99/searcharr/actions/workflows/release.yml/badge.svg)](https://github.com/toddrob99/searcharr/actions/workflows/release.yml) [![beta](https://github.com/toddrob99/searcharr/actions/workflows/beta.yml/badge.svg?branch=beta)](https://github.com/toddrob99/searcharr/actions/workflows/beta.yml)
### Sonarr & Radarr Telegram Bot
### By Todd Roberts
https://github.com/toddrob99/searcharr

This bot allows users to add movies to Radarr and series to Sonarr via Telegram messaging app.

> **HarborTVbot fork** (`feature/aiogram-rewrite`): Telegram is **[Aiogram 3](https://docs.aiogram.dev/)**. Image: [`harborws/harbortvbot:latest`](https://hub.docker.com/r/harborws/harbortvbot). Sonarr/Radarr clients stay compatible with modern `/api/v3`. Optional Local Bot API: `tg_local_api_url` / `tg_local_mode`. Optional OpenRouter (or other OpenAI-compatible) AI chat.

## HarborTVbot — what changed (Dec 6–8, 2026)

### Auth
- Register in a **private chat** with `/start <password>` **or** `/pass <password>` (`searcharr_password`).
- Admin: `/start` or `/pass` with `searcharr_admin_password`. A regular user can be promoted by sending the admin password again.
- Do **not** type passwords in a group.

### Private-chat keyboard (not in groups)
After `/pass`, `/start`, or `/help` in DM, a reply keyboard appears: **Искать** / **Поговорить**. These two stay on every private reply-keyboard variant (Telegram cannot combine reply + inline on one message).
- **Искать** → reply-row **Сериал** / **Фильм** → `Введите название:` → same Sonarr/Radarr add flow as `/series` / `/movie`. After the result card (inline only), the menu is re-asserted.
- **Поговорить** → `Я готов поговорить` + reply-row **Закончить разговор**. DM text goes to AI without mentioning the bot; each AI reply refreshes the talk keyboard (menu + end).
- Switching **Искать ↔ Поговорить** clears prior mode UI and always restores the menu.
- `/movie` and `/series` still work in DM and in groups.

### Replies stay in the origin chat
Movie/series search, add-flow messages, and AI answers go to the chat where the user wrote: **DM → DM**, **group (or forum topic) → that group/topic**. The bot does not move the dialogue to another chat.

### Tags
With `sonarr_tag_with_username` / `radarr_tag_with_username` and `sonarr_tag_with_chat_id` / `radarr_tag_with_chat_id` (default `True`):

- DM: `searcharr-katysoln-4533453`
- Group (negative id): `searcharr-katysoln--100123…`

### Local Bot API (Dec 8)
Requires **Bot API 10.5+** (e.g. `aiogram/telegram-bot-api` 10.5). Dependency pin raised to `aiogram>=3.34,<4.0` (`getMe` → `BotFullInfo`, `active_usernames`). Set `tg_local_api_url` / `tg_local_mode` in `settings.py`.

### AI (optional)
Enable with `ai_enabled`, `ai_api_key`, `ai_base_url`. Default pools use `openrouter/free`. `ai_router_enabled = False` skips the extra classifier call. In **groups**, the bot answers when mentioned (`mention_only`) unless an admin (addressing the bot) says «поговори с нами». Other admin phrases: «не влезай в разговор», «хватит общаться лично», «общайся лично».

## Setup & Run

### Configure

Copy `settings-sample.py` to `data/settings.py`, and edit the settings within the file as necessary.

> **Upgrading from an earlier version?** Searcharr will automatically copy your existing root `settings.py` into `data/` on first run. After confirming everything works, you can remove the old root `settings.py` volume mapping from your `docker-compose.yml`.

Required at minimum:

* Searcharr Bot > Password (and admin password)
* Telegram Bot > Token (see [Telegram Bot Setup Instructions](https://core.telegram.org/bots#6-botfather))
* Sonarr > URL, API Key, Quality Profile ID
* Radarr > URL, API Key, Quality Profile ID

Useful extra keys (see `settings-sample.py`):

```python
searcharr_pass_command_aliases = ["pass"]
sonarr_tag_with_chat_id = True
radarr_tag_with_chat_id = True
tg_local_api_url = ""          # e.g. http://127.0.0.1:8081
tg_local_mode = False
ai_enabled = False
ai_router_enabled = True
```

Detailed descriptions of the original settings are on the [upstream wiki](https://github.com/toddrob99/searcharr/wiki/Configuration-::-settings.py).

### Docker & Docker-Compose

Suggested image: **`harborws/harbortvbot:latest`** (built from `feature/aiogram-rewrite` via GitHub Actions).

Map:

* Data folder (settings + database) to `/app/data`
* Log folder to `/app/logs`

Update volumes in `docker-compose.yml`, then:

```bash
docker compose pull
docker compose up -d
```

### Run from Source

Python 3.11+ (image uses 3.13). `python -m pip install -r requirements.txt`, then `searcharr.py`.

## Use

### Authenticate

Private message:

```
/pass <password>
```

or `/start <password>`. Admin: the same commands with `searcharr_admin_password`.

**Caution**: `/start` / `/pass` work in a group, but everyone will see the password. **Never** authenticate as admin in a group.

### Search & add (commands or keyboard)

- Commands (DM or group): `/series <title>` or `/movie <title>` (aliases in `settings.py`).
- DM keyboard **Искать** → **Сериал** / **Фильм** → type the title.

The bot shows the first result, prev/next, tvdb/TMDB/IMDb, add, or cancel. Add asks for root folder and quality profile unless only one of each is enabled.

### AI chat

- Groups: mention the bot (or listen-all after an admin command).
- DM: **Поговорить**, then free text; **Закончить разговор** to stop. `/ai` also starts a DM talk session.

### Manage users

Admins: `/users` to list users and grant/revoke admin or remove access.

## Screenshots

Authenticate by saying `/start <password>` (or `/start@bot_username <password>` in a group with multiple bots)

![Authenticate](https://github.com/toddrob99/searcharr/blob/main/screenshots/authenticate.png?raw=true)

Search for movie using `/movie <title>` or series using `/series <title>` (behavior is the same for series and movies) (use custom commands configured in `settings.py` if applicable). Buttons will appear to open the series/movie info in tvdb, IMDb, or TVDB when those ids are available.

![Search Result](https://github.com/toddrob99/searcharr/blob/main/screenshots/add.png?raw=true)

If series/movie already exists in Sonarr/Radarr, the Add button will instead say "Already Added!":

![Already Exists](https://github.com/toddrob99/searcharr/blob/main/screenshots/already-exists.png?raw=true)

If Searcharr has multiple root folders configured, you will be prompted to select a root folder:

![Choose Root Folder](https://github.com/toddrob99/searcharr/blob/main/screenshots/choose-root-folder.png?raw=true)

If Searcharr has multiple quality profiles configured, you will be prompted to select a root folder after selecting a quality profile:

![Choose Quality Profile](https://github.com/toddrob99/searcharr/blob/main/screenshots/choose-quality-profile.png?raw=true)

When the series/movie has been added, or you click Cancel, the search results will be removed:

![Added](https://github.com/toddrob99/searcharr/blob/main/screenshots/added.png?raw=true)
