
import asyncio
import logging
from collections import defaultdict, deque
from urllib.parse import urlparse

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands
import yt_dlp

try:
    from discord.ext import voice_recv
except ImportError:
    voice_recv = None

log = logging.getLogger(__name__)

YDL_OPTIONS = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "source_address": "0.0.0.0",
    "socket_timeout": 20,
    "retries": 2,
}

SEARCH_SOURCES = ("ytsearch1:", "scsearch1:")

FFMPEG_BEFORE = (
    "-reconnect 1 -reconnect_streamed 1 "
    "-reconnect_delay_max 5"
)
FFMPEG_OPTIONS = "-vn -loglevel error"


class MusicPlayer(commands.Cog):
    """Discord music player with Spotify metadata and source fallback."""

    def __init__(self, bot):
        self.bot = bot
        self.queues = defaultdict(deque)
        self.now_playing = {}
        self.volumes = defaultdict(lambda: 0.65)
        self.locks = defaultdict(asyncio.Lock)

    async def spotify_metadata(self, url):
        """Get Spotify track title and artist through Spotify oEmbed."""
        parsed = urlparse(url)
        parts = parsed.path.strip("/").split("/")

        if len(parts) < 2 or parts[-2] != "track":
            raise ValueError(
                "ప్రస్తుతం Spotify individual track links మాత్రమే సపోర్ట్ చేస్తాయి."
            )

        oembed_url = "https://open.spotify.com/oembed"

        timeout = aiohttp.ClientTimeout(total=15)

        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(
                oembed_url,
                params={"url": url}
            ) as response:
                if response.status != 200:
                    raise RuntimeError(
                        "Spotify పాట వివరాలు పొందలేకపోయాను."
                    )

                data = await response.json()

        title = data.get("title", "").strip()
        artist = data.get("author_name", "").strip()

        if not title:
            raise RuntimeError("Spotify పాట పేరు దొరకలేదు.")

        return f"{title} {artist}".strip()

    async def resolve(self, query):
        """Resolve direct audio URLs or search YouTube then SoundCloud."""

        search_query = query.strip()

        # Convert Spotify track URL into a searchable song query.
        if "open.spotify.com/track/" in search_query:
            search_query = await self.spotify_metadata(search_query)

        def extract():
            def get_track(info):
                if info and "entries" in info:
                    info = next(
                        (entry for entry in info["entries"] if entry),
                        None
                    )

                if not info or not info.get("url"):
                    raise ValueError("Playable audio not found.")

                return {
                    "title": info.get("title", "Unknown title"),
                    "url": info["url"],
                    "webpage_url": info.get("webpage_url", ""),
                    "source": info.get(
                        "extractor_key", "Unknown"
                    ),
                }

            # Direct YouTube or SoundCloud URLs.
            if search_query.startswith(("http://", "https://")):
                with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
                    info = ydl.extract_info(
                        search_query,
                        download=False
                    )
                return get_track(info)

            errors = []

            # Search YouTube first, then SoundCloud.
            for prefix in SEARCH_SOURCES:
                try:
                    with yt_dlp.YoutubeDL(YDL_OPTIONS) as ydl:
                        info = ydl.extract_info(
                            prefix + search_query,
                            download=False
                        )

                    track = get_track(info)
                    track["source"] = track.get("source") or prefix
                    return track

                except Exception as exc:
                    errors.append(str(exc))
                    log.warning(
                        "Search failed on %s: %s",
                        prefix,
                        exc
                    )

            raise RuntimeError(
                "YouTube మరియు SoundCloud రెండింటిలోనూ "
                "పాట దొరకలేదు. మరోసారి ప్రయత్నించండి."
            )

        return await asyncio.to_thread(extract)

    async def enqueue(self, guild, query, requester="Voice command"):
        track = await self.resolve(query)
        track["requester"] = requester

        self.queues[guild.id].append(track)

        vc = guild.voice_client

        if vc and not vc.is_playing() and not vc.is_paused():
            await self.play_next(guild.id)

        return track

    async def play_next(self, guild_id):
        async with self.locks[guild_id]:
            guild = self.bot.get_guild(guild_id)
            vc = guild.voice_client if guild else None

            if (
                not vc
                or not vc.is_connected()
                or not self.queues[guild_id]
            ):
                self.now_playing.pop(guild_id, None)
                return

            track = self.queues[guild_id].popleft()
            self.now_playing[guild_id] = track

            source = discord.PCMVolumeTransformer(
                discord.FFmpegPCMAudio(
                    track["url"],
                    before_options=FFMPEG_BEFORE,
                    options=FFMPEG_OPTIONS
                ),
                volume=self.volumes[guild_id]
            )

            def after(error):
                if error:
                    log.error(
                        "Playback error in guild %s: %s",
                        guild_id,
                        error
                    )

                future = asyncio.run_coroutine_threadsafe(
                    self.play_next(guild_id),
                    self.bot.loop
                )

                try:
                    future.result(timeout=0)
                except Exception:
                    pass

            vc.play(source, after=after)

    async def ensure_voice(self, member):
        if not member.voice or not member.voice.channel:
            raise ValueError(
                "ముందుగా Voice Channel లోకి రండి."
            )

        guild = member.guild
        vc = guild.voice_client

        if vc and vc.is_connected():
            if vc.channel != member.voice.channel:
                await vc.move_to(member.voice.channel)
            return vc

        if voice_recv is None:
            raise RuntimeError(
                "Voice receive dependency install కాలేదు."
            )

        return await member.voice.channel.connect(
            cls=voice_recv.VoiceRecvClient,
            timeout=25,
            reconnect=True
        )

    async def start_voice_listener(self, guild):
        vc = guild.voice_client
        voice_cog = self.bot.get_cog("VoiceAssistant")

        if (
            vc
            and voice_recv
            and isinstance(vc, voice_recv.VoiceRecvClient)
            and voice_cog
        ):
            voice_cog.start_listening(vc)

    @app_commands.command(
        name="play",
        description="Play a song by name or Spotify/audio URL"
    )
    @app_commands.describe(
        query="Song name, Spotify track URL or supported audio URL"
    )
    async def play(self, interaction: discord.Interaction, query: str):
        await interaction.response.defer(thinking=True)

        try:
            if not isinstance(interaction.user, discord.Member):
                raise ValueError("Use this command inside a server.")

            await self.ensure_voice(interaction.user)

            track = await self.enqueue(
                interaction.guild,
                query,
                str(interaction.user)
            )

            await self.start_voice_listener(interaction.guild)

            await interaction.followup.send(
                f"🎵 **Added to Queue**\n"
                f"**Song:** {track['title']}\n"
                f"**Source:** {track['source']}"
            )

        except Exception as exc:
            log.exception("/play failed")
            await interaction.followup.send(
                f"పాట ప్లే చేయలేకపోయాను: {exc}",
                ephemeral=True
            )

    @app_commands.command(name="pause", description="Pause music")
    async def pause(self, interaction: discord.Interaction):
        vc = interaction.guild.voice_client if interaction.guild else None

        if vc and vc.is_playing():
            vc.pause()
            message = "⏸️ పాట Pause అయింది."
        else:
            message = "ప్రస్తుతం పాట ప్లే కావడం లేదు."

        await interaction.response.send_message(
            message,
            ephemeral=True
        )

    @app_commands.command(name="resume", description="Resume music")
    async def resume(self, interaction: discord.Interaction):
        vc = interaction.guild.voice_client if interaction.guild else None

        if vc and vc.is_paused():
            vc.resume()
            message = "▶️ పాట Resume అయింది."
        else:
            message = "Paused song ఏదీ లేదు."

        await interaction.response.send_message(
            message,
            ephemeral=True
        )

    @app_commands.command(name="skip", description="Skip current song")
    async def skip(self, interaction: discord.Interaction):
        vc = interaction.guild.voice_client if interaction.guild else None

        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
            message = "⏭️ పాట Skip అయింది."
        else:
            message = "ప్రస్తుతం పాట లేదు."

        await interaction.response.send_message(
            message,
            ephemeral=True
        )

    @app_commands.command(
        name="stop",
        description="Stop music and clear queue"
    )
    async def stop(self, interaction: discord.Interaction):
        gid = interaction.guild_id

        if gid:
            self.queues[gid].clear()
            self.now_playing.pop(gid, None)

        vc = interaction.guild.voice_client if interaction.guild else None

        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()

        await interaction.response.send_message(
            "⏹️ Music stopped. Queue cleared.",
            ephemeral=True
        )

    @app_commands.command(name="queue", description="Show music queue")
    async def queue(self, interaction: discord.Interaction):
        gid = interaction.guild_id
        current = self.now_playing.get(gid)
        upcoming = list(self.queues[gid])[:10] if gid else []

        lines = []

        if current:
            lines.append(
                f"🎵 Now Playing: **{current['title']}**"
            )
        else:
            lines.append("Nothing is playing.")

        for index, item in enumerate(upcoming, 1):
            lines.append(f"{index}. {item['title']}")

        await interaction.response.send_message(
            "\n".join(lines),
            ephemeral=True
        )

    @app_commands.command(
        name="volume",
        description="Set volume from 1 to 100"
    )
    async def volume(
        self,
        interaction: discord.Interaction,
        percent: app_commands.Range[int, 1, 100]
    ):
        gid = interaction.guild_id
        self.volumes[gid] = percent / 100

        vc = interaction.guild.voice_client if interaction.guild else None

        if vc and isinstance(
            vc.source,
            discord.PCMVolumeTransformer
        ):
            vc.source.volume = percent / 100

        await interaction.response.send_message(
            f"🔊 Volume: {percent}%",
            ephemeral=True
        )

    async def voice_play(self, guild, query):
        return await self.enqueue(
            guild,
            query,
            "Voice assistant"
        )


async def setup(bot):
    await bot.add_cog(MusicPlayer(bot))
    
