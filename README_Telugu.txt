HanuBot replacement files for branch Modular-migration

Replace:
- requirements.txt
- bot/client.py
- cogs/slash.py
- cogs/music.py
- cogs/voice_assistant.py

Create new:
- bot/voice_manager.py

Keep main.py, config.py, dashboard/, apt.txt, and other cogs unchanged.

Render:
1. Commit the files to Modular-migration.
2. Deploy latest commit on Render. If dependencies remain cached, use Clear build cache & deploy.
3. Keep existing environment variables: DISCORD_TOKEN, GEMINI_API_KEY, OWNER_ID, DASHBOARD_PASSWORD, DASHBOARD_SECRET. Existing GEMINI_MODEL setting is reused.
4. Keep ffmpeg in apt.txt.

Discord bot needs Connect, Speak, View Channel, Send Messages permissions. Voice receive requires the discord-ext-voice-recv package. TTS requires outbound internet access to Edge TTS.
Voice commands are restricted to OWNER_ID. Transcripts/replies are posted in the text channel used for /vc-join or /play.

Note: Discord live voice, Gemini credentials, external TTS and YouTube/SoundCloud availability cannot be verified offline. YouTube may independently block yt-dlp with anti-bot verification; SoundCloud fallback is attempted but not guaranteed.
