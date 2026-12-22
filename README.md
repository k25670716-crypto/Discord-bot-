# HanuBot Ultimate — Voice + Music Edition

## Implemented in this package

- Discord bot startup, Gemini `/ask`, `/ping`, `/afk`, `/vc-join`, `/vc-leave`.
- Voice receive after `/vc-join`, owner-only speech capture, Gemini audio transcription (Telugu/English prompt), and voice command routing for play, pause, resume, next/skip, stop, and leave.
- Music search/playback/queue using yt-dlp and FFmpeg; slash commands `/play`, `/pause`, `/resume`, `/skip`, `/stop`, `/queue`, `/volume`.
- Dashboard login/session/CSRF, live status, AFK and security toggles, and music playback controls.
- Community commands `/welcome-set`, `/announce`, `/clear`. Welcome channel configuration and leveling XP are in-memory and reset on restart.
- Games commands `/poll` and `/rank`. Polls use two reactions; XP is in-memory and resets on restart.
- Anti-spam removes repeated bursts; anti-raid and anti-nuke are alert-only safeguards. Security toggles reset on restart.

## Important voice requirements

Voice reception uses `discord-ext-voice-recv`, an experimental extension for discord.py. It is required because discord.py's standard voice client can send audio but does not provide incoming voice audio. The bot must have Connect, Speak, and View Channel permissions. The owner must be in the same voice channel. Voice commands are deliberately owner-only.

Gemini receives short audio clips for transcription. This sends the owner's voice audio to Google's Gemini API; make sure this is acceptable for your server and users. It is not continuous streaming transcription: the bot detects a pause between utterances and then transcribes the clip.

Music playback uses yt-dlp to resolve supported public audio/video URLs or search terms, and FFmpeg to stream audio. Provider availability and terms can change; some URLs may not be playable. Install FFmpeg on the host (Render can use the included `apt.txt`).

## Setup

1. Use Python 3.11 or newer.
2. Install dependencies: `python -m pip install -r requirements.txt`.
3. Install FFmpeg on the host. On Render, the included `apt.txt` requests FFmpeg.
4. Copy `.env.example` to `.env` and set `DISCORD_TOKEN`, `GEMINI_API_KEY`, `OWNER_ID`, `DASHBOARD_PASSWORD`, and a random `DASHBOARD_SECRET` (at least 32 characters). Keep secrets out of GitHub.
5. Enable Message Content Intent and Server Members Intent in the Discord Developer Portal.
6. Give the bot View Channel, Send Messages, Connect, Speak, Read Message History, Manage Messages (for `/clear`), and View Audit Log (for security alerts) as needed.
7. Run `python main.py`.

## Render

- Build command: `pip install -r requirements.txt` (Render installs packages listed in `apt.txt`).
- Start command: `python main.py`.
- Set the environment variables above and `COOKIE_SECURE=true`.

## Verification note

Python syntax/import checks can be performed before deployment, but live voice receive, Discord permissions, Gemini audio transcription, FFmpeg playback, and provider availability must be verified in your actual Discord server after deployment. The voice receive extension is experimental, so no responsible developer can guarantee every voice connection/provider will work in every hosting environment.
