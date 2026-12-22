import asyncio
import logging
import discord

log = logging.getLogger(__name__)

class VoiceManager:
    """Outgoing audio only: use discord.py's standard VoiceClient."""
    def __init__(self, bot):
        self.bot = bot
        self.locks = {}

    async def connect(self, member):
        if not member.voice or not member.voice.channel:
            raise ValueError("ముందుగా Voice Channel లోకి రండి.")

        guild = member.guild
        target = member.voice.channel
        lock = self.locks.setdefault(guild.id, asyncio.Lock())

        async with lock:
            vc = guild.voice_client
            if vc and vc.is_connected():
                if vc.channel != target:
                    await vc.move_to(target)
                return vc

            if vc:
                try:
                    await vc.disconnect(force=True)
                except Exception:
                    log.exception("Could not close stale voice connection")

            return await target.connect(timeout=35, reconnect=True)

    async def disconnect(self, guild):
        lock = self.locks.setdefault(guild.id, asyncio.Lock())
        async with lock:
            vc = guild.voice_client
            if not vc:
                return False
            if vc.is_playing() or vc.is_paused():
                vc.stop()
            await vc.disconnect(force=True)
            return True
