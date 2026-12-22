import asyncio, logging, discord
from discord.ext import voice_recv
log = logging.getLogger(__name__)

class VoiceManager:
    def __init__(self, bot):
        self.bot = bot
        self.locks = {}

    async def connect(self, member):
        if not member.voice or not member.voice.channel:
            raise ValueError("ముందుగా Voice Channel లోకి రండి.")
        guild, target = member.guild, member.voice.channel
        lock = self.locks.setdefault(guild.id, asyncio.Lock())
        async with lock:
            vc = guild.voice_client
            if vc and vc.is_connected():
                if isinstance(vc, voice_recv.VoiceRecvClient):
                    if vc.channel != target:
                        await vc.move_to(target)
                    return vc
                await vc.disconnect(force=True)
                await asyncio.sleep(1)
            elif vc:
                try: await vc.disconnect(force=True)
                except Exception: log.exception("Stale voice disconnect")
                await asyncio.sleep(1)
            try:
                return await target.connect(cls=voice_recv.VoiceRecvClient, timeout=35, reconnect=True)
            except discord.ClientException:
                current = guild.voice_client
                if current and current.is_connected() and isinstance(current, voice_recv.VoiceRecvClient):
                    if current.channel != target: await current.move_to(target)
                    return current
                raise

    async def disconnect(self, guild):
        lock = self.locks.setdefault(guild.id, asyncio.Lock())
        async with lock:
            vc = guild.voice_client
            if not vc: return False
            if vc.is_playing() or vc.is_paused(): vc.stop()
            if hasattr(vc, "is_listening") and vc.is_listening(): vc.stop_listening()
            await vc.disconnect(force=True)
            return True
