# HanuBot Ultimate — Modular Python Edition

This migration keeps the original bot's core behavior while separating responsibilities into modules.

## Included in this migration

- Discord bot startup and intents
- Gemini-powered mention replies and `/ask` slash command\n- `/ping`, `/afk`, `/vc-join`, and `/vc-leave` slash commands\n- Global Discord application-command sync on startup
- Creator-question responses
- Owner-only AFK ON/OFF behavior
- aiohttp dashboard with password login
- Signed, expiring dashboard sessions
- Authenticated status and AFK APIs
- Basic login throttling and CSRF protection for dashboard form/API actions
- Modular extension loading (`cogs/`)

The Security, Music, Community, and Games modules are **safe scaffolds**, not fully implemented features yet. Each needs its own configuration, permissions, storage, and testing before production use.

## Setup

1. Use Python 3.11+.
2. Install dependencies:

   ```bash
   python -m pip install -r requirements.txt
   ```
3. Copy `.env.example` to `.env` and fill in the values. Never commit `.env`.
4. In the Discord Developer Portal, enable **Message Content Intent** and **Server Members Intent** if you need those features.
5. Start:

   ```bash
   python main.py
   ```

The dashboard listens on `0.0.0.0:$PORT` (default `10000`).

## Render

- Build command: `pip install -r requirements.txt`
- Start command: `python main.py`
- Add the variables from `.env.example` in Render Environment settings.
- Set `COOKIE_SECURE=true` when the dashboard is served over HTTPS. For local HTTP development, set it to `false`.

## Security notes

- Use a long, random `DASHBOARD_SECRET` (at least 32 random bytes).
- Use a strong `DASHBOARD_PASSWORD`.
- Keep `DISCORD_TOKEN`, `GEMINI_API_KEY`, and dashboard secrets in environment variables only.
- The dashboard is currently owner-password based. Discord OAuth2 and per-guild authorization are not included yet.
- Use HTTPS in production. The session cookie is HttpOnly and SameSite=Strict.
- Login throttling is in-memory and resets on restart; use a persistent/shared store if deploying multiple instances.
- CSRF tokens are tied to the signed session and checked on state-changing dashboard requests.

## Project layout

```text
HanuBot_Ultimate/
├── main.py
├── config.py
├── bot/
│   ├── __init__.py
│   ├── client.py
│   └── events.py
├── cogs/
│   ├── __init__.py
│   ├── ai.py
│   ├── afk.py
│   ├── security.py
│   ├── music.py
│   ├── community.py
│   └── games.py
├── dashboard/
│   ├── __init__.py
│   ├── app.py
│   ├── auth.py
│   └── pages.py
├── services/
│   ├── __init__.py
│   └── gemini.py
├── requirements.txt
└── .env.example
```

## Next implementation stages

1. Add a database (SQLite first, PostgreSQL for production).
2. Implement Anti-Nuke/Anti-Raid/Anti-Spam with per-server settings and audit-log safeguards.
3. Add Telugu music playback using a maintained audio backend; verify source/provider terms and deployment support first.
4. Add Welcome, Auto Roles, Tickets, moderation logs, giveaways, polls, and leveling.
5. Add Discord OAuth2 and per-guild dashboard permissions.


## Slash commands added in the Python version

After the next successful Render deploy and Discord command sync, the Python bot
registers `/ping`, `/ask`, `/afk`, `/vc-join`, and `/vc-leave`. Global command
updates can take a little time to appear in every Discord client.

`/vc-join` only tests voice connection; it does not play music. Music playback,
community tools, and games are still scaffolds and are not implemented in this
project. The bot needs Connect and Speak permissions for voice connection.
