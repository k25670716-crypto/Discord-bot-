import asyncio
import logging
from collections import defaultdict, deque

import discord
from discord import app_commands
from discord.ext import commands
import yt_dlp

try:
    from discord.ext import voice_recv
except ImportError:  # Voice receive is required for speech control, fail clearly at runtime.
    voice_recv = None

log = logging.getLogger(__name__)
YDL_OPTIONS = {
    "format": "bestaudio/best", "noplaylist": True, "quiet": True,
    "no_warnings": True, "default_search": "ytsearch1",
    "source_address": "0.0.0.0",
}
FFMPEG_BEFORE = "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"
FFMPEG_OPTIONS = "-vn -loglevel error"


class MusicPlayer(commands.Cog):
    """Per-guild music queue using yt-dlp and FFmpeg."""
    def __init__(self, bot):
        self.bot = bot
        self.queues = defaultdict(deque)
        self.now_playing = {}
        self.volumes = defaultdict(lambda: 0.65)
        self.locks = defaultdict(asyncio.Lock)

    async def resolve(self, query: str):
        def extract():
            with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
                info = ydl.extract_info(query if query.startswith(("http://", "https://")) else f"ytsearch1:{query}", download=False)
                if "entries" in info:
                    info = next((entry for entry in info["entries"] if entry), None)
                if not info:
                    raise ValueError("No playable result found")
                return {"title": info.get("title", "Unknown title"), "url": info["url"], "webpage_url": info.get("webpage_url", "")}
        return await asyncio.to_thread(extract)

    async def enqueue(self, guild: discord.Guild, query: str, requester: str = "Voice command"):
        track = await self.resolve(query)
        track["requester"] = requester
        self.queues[guild.id].append(track)
        vc = guild.voice_client
        if vc and not vc.is_playing() and not vc.is_paused():
            await self.play_next(guild.id)
        return track

    async def play_next(self, guild_id: int):
        async with self.locks[guild_id]:
            guild = self.bot.get_guild(guild_id)
            vc = guild.voice_client if guild else None
            if not vc or not vc.is_connected() or not self.queues[guild_id]:
                self.now_playing.pop(guild_id, None)
                return
            track = self.queues[guild_id].popleft()
            self.now_playing[guild_id] = track
            source = discord.PCMVolumeTransformer(
                discord.FFmpegPCMAudio(track["url"], before_options=FFMPEG_BEFORE, options=FFMPEG_OPTIONS),
                volume=self.volumes[guild_id],
            )
            def after(error):
                if error:
                    log.error("Audio playback error in guild %s: %s", guild_id, error)
                fut = asyncio.run_coroutine_threadsafe(self.play_next(guild_id), self.bot.loop)
                try:
                    fut.result(timeout=0)
                except Exception:
                    pass
            vc.play(source, after=after)

    async def ensure_voice(self, member: discord.Member):
        if not member.voice or not member.voice.channel:
            raise ValueError("ముందుగా Voice Channel లోకి రండి.")
        guild = member.guild
        vc = guild.voice_client
        if vc and vc.is_connected():
            if vc.channel != member.voice.channel:
                await vc.move_to(member.voice.channel)
            return vc
        if voice_recv is None:
            raise RuntimeError("Voice receive dependency is not installed. Deploy requirements.txt again.")
        return await member.voice.channel.connect(cls=voice_recv.VoiceRecvClient, timeout=25, reconnect=True)

    async def start_voice_listener(self, guild: discord.Guild):
        vc = guild.voice_client
        voice_cog = self.bot.get_cog("VoiceAssistant")
        if vc and voice_recv and isinstance(vc, voice_recv.VoiceRecvClient) and voice_cog:
            voice_cog.start_listening(vc)

    @app_commands.command(name="play", description="Search and play a song in your voice channel")
    @app_commands.describe(query="Song name or supported audio URL")
    async def play(self, interaction: discord.Interaction, query: str):
        await interaction.response.defer(thinking=True)
        try:
            if not isinstance(interaction.user, discord.Member):
                raise ValueError("Use this command in a server.")
            await self.ensure_voice(interaction.user)
            track = await self.enqueue(interaction.guild, query, str(interaction.user))
            await self.start_voice_listener(interaction.guild)
            await interaction.followup.send(f"🎵 Added: **{track['title']}**")
        except Exception as exc:
            log.exception("/play failed")
            await interaction.followup.send(f"పాట ప్లే చేయలేకపోయాను: {exc}", ephemeral=True)

    @app_commands.command(name="pause", description="Pause the current song")
    async def pause(self, interaction: discord.Interaction):
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and vc.is_playing(): vc.pause(); msg = "⏸️ Paused."
        else: msg = "ప్రస్తుతం పాట ప్లే కావడం లేదు."
        await interaction.response.send_message(msg, ephemeral=True)

    @app_commands.command(name="resume", description="Resume the current song")
    async def resume(self, interaction: discord.Interaction):
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and vc.is_paused(): vc.resume(); msg = "▶️ Resumed."
        else: msg = "Paused song ఏదీ లేదు."
        await interaction.response.send_message(msg, ephemeral=True)

    @app_commands.command(name="skip", description="Skip the current song")
    async def skip(self, interaction: discord.Interaction):
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and (vc.is_playing() or vc.is_paused()): vc.stop(); msg = "⏭️ Skipped."
        else: msg = "ప్రస్తుతం పాట లేదు."
        await interaction.response.send_message(msg, ephemeral=True)

    @app_commands.command(name="stop", description="Stop music and clear the queue")
    async def stop(self, interaction: discord.Interaction):
        gid = interaction.guild_id
        if gid:
            self.queues[gid].clear(); self.now_playing.pop(gid, None)
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and (vc.is_playing() or vc.is_paused()): vc.stop()
        await interaction.response.send_message("⏹️ Music stopped; queue cleared.", ephemeral=True)

    @app_commands.command(name="queue", description="Show the current music queue")
    async def queue(self, interaction: discord.Interaction):
        gid = interaction.guild_id
        current = self.now_playing.get(gid)
        upcoming = list(self.queues[gid])[:10] if gid else []
        lines = [f"Now: **{current['title']}**"] if current else ["Nothing is playing."]
        lines += [f"{i}. {item['title']}" for i, item in enumerate(upcoming, 1)]
        await interaction.response.send_message("\n".join(lines), ephemeral=True)

    @app_commands.command(name="volume", description="Set music volume from 1 to 100")
    async def volume(self, interaction: discord.Interaction, percent: app_commands.Range[int, 1, 100]):
        gid = interaction.guild_id
        self.volumes[gid] = percent / 100
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and isinstance(vc.source, discord.PCMVolumeTransformer): vc.source.volume = percent / 100
        await interaction.response.send_message(f"🔊 Volume: {percent}%", ephemeral=True)

    async def voice_play(self, guild: discord.Guild, query: str):
        return await self.enqueue(guild, query, "Voice assistant")


async def setup(bot):
    await bot.add_cog(MusicPlayer(bot))
