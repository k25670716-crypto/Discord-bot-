import asyncio
import logging
import shlex
from collections import defaultdict, deque
from urllib.parse import urlparse

import aiohttp
import discord
import yt_dlp
from discord import app_commands
from discord.ext import commands

log = logging.getLogger(__name__)

YDL = {
    "format": "bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "no_warnings": True,
    "source_address": "0.0.0.0",
    "socket_timeout": 25,
    "retries": 3,
    "extractor_retries": 3,
}

OPTIONS = "-vn -loglevel warning -bufsize 512k"


class MusicPlayer(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.queues = defaultdict(deque)
        self.now_playing = {}
        self.volumes = defaultdict(lambda: 0.65)
        self.locks = defaultdict(asyncio.Lock)

    async def resolve(self, query):
        query = query.strip()

        if "open.spotify.com/track/" in query:
            p = urlparse(query).path.strip("/").split("/")
            if len(p) < 2 or p[-2] != "track":
                raise ValueError("Spotify track link మాత్రమే ఇవ్వండి.")

            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=20)
            ) as session:
                async with session.get(
                    "https://open.spotify.com/oembed",
                    params={"url": query},
                ) as response:
                    if response.status != 200:
                        raise RuntimeError("Spotify metadata దొరకలేదు.")
                    data = await response.json()

            query = (
                f"{data.get('title', '')} "
                f"{data.get('author_name', '')}"
            ).strip()

        def extract():
            def normalize(info):
                if info and "entries" in info:
                    info = next(
                        (item for item in info["entries"] if item),
                        None,
                    )

                if not info or not info.get("url"):
                    raise RuntimeError("Playable audio దొరకలేదు.")

                return {
                    "title": info.get("title", "Unknown"),
                    "url": info["url"],
                    "source": info.get("extractor_key", "audio"),
                    "webpage_url": info.get("webpage_url", ""),
                    "http_headers": info.get("http_headers") or {},
                }

            if query.startswith(("http://", "https://")):
                with yt_dlp.YoutubeDL(YDL) as ydl:
                    return normalize(
                        ydl.extract_info(query, download=False)
                    )

            errors = []

            for prefix in ("ytsearch1:", "scsearch1:"):
                try:
                    with yt_dlp.YoutubeDL(YDL) as ydl:
                        return normalize(
                            ydl.extract_info(prefix + query, download=False)
                        )
                except Exception as error:
                    errors.append(str(error))
                    log.warning("%s search failed: %s", prefix, error)

            raise RuntimeError(
                "YouTube/SoundCloud search విఫలమయ్యాయి. "
                "YouTube anti-bot verification ఉంటే మరో source ప్రయత్నించండి."
            )

        return await asyncio.to_thread(extract)

    async def enqueue(self, guild, query, requester="Unknown"):
        track = await self.resolve(query)
        track["requester"] = requester
        track["search_query"] = query

        self.queues[guild.id].append(track)

        vc = guild.voice_client
        if (
            vc
            and vc.is_connected()
            and not vc.is_playing()
            and not vc.is_paused()
        ):
            await self.play_next(guild.id)

        return track

    async def refresh_track(self, track):
        webpage_url = track.get("webpage_url")

        if not webpage_url:
            return track

        try:
            fresh = await self.resolve(webpage_url)
            fresh["requester"] = track.get("requester", "Unknown")
            fresh["search_query"] = track.get("search_query", "")
            return fresh
        except Exception:
            log.exception("Could not refresh audio URL; using queued URL")
            return track

    async def play_next(self, gid):
        async with self.locks[gid]:
            guild = self.bot.get_guild(gid)
            vc = guild.voice_client if guild else None

            if not vc or not vc.is_connected():
                self.now_playing.pop(gid, None)
                return

            if not self.queues[gid]:
                self.now_playing.pop(gid, None)
                return

            track = self.queues[gid].popleft()
            track = await self.refresh_track(track)
            self.now_playing[gid] = track

            try:
                headers = track.get("http_headers") or {}

                header_text = "".join(
                    f"{key}: {value}\r\n"
                    for key, value in headers.items()
                )

                # reconnect_at_eof తీసివేయబడింది.
                before_args = [
                    "-nostdin",
                    "-reconnect", "1",
                    "-reconnect_streamed", "1",
                    "-reconnect_delay_max", "5",
                    "-rw_timeout", "15000000",
                ]

                if header_text:
                    before_args.extend(["-headers", header_text])

                before_options = shlex.join(before_args)

                audio = discord.FFmpegPCMAudio(
                    track["url"],
                    before_options=before_options,
                    options=OPTIONS,
                )

                source = discord.PCMVolumeTransformer(
                    audio,
                    volume=self.volumes[gid],
                )

                def after(error):
                    if error:
                        log.error(
                            "Audio playback error for %s: %s",
                            track.get("title"),
                            error,
                        )

                    future = asyncio.run_coroutine_threadsafe(
                        self.play_next(gid),
                        self.bot.loop,
                    )

                    def report_result(done):
                        if not done.cancelled():
                            exception = done.exception()
                            if exception:
                                log.error(
                                    "Queue advance failed: %s",
                                    exception,
                                )

                    future.add_done_callback(report_result)

                vc.play(source, after=after)

                log.info(
                    "Started audio playback: %s | source=%s",
                    track["title"],
                    track["source"],
                )

            except Exception:
                self.now_playing.pop(gid, None)
                log.exception(
                    "Playback start failed for %s",
                    track.get("title"),
                )

                if self.queues[gid]:
                    asyncio.create_task(self.play_next(gid))

    async def ensure_voice(self, member):
        vc = await self.bot.voice_manager.connect(member)

        cog = self.bot.get_cog("VoiceAssistant")
        if cog:
            cog.start_listening(vc)

        return vc

    @app_commands.command(
        name="play",
        description="Play song by name or Spotify/audio URL",
    )
    async def play(self, interaction, query: str):
        await interaction.response.defer(thinking=True)

        try:
            if (
                not interaction.guild
                or not isinstance(interaction.user, discord.Member)
            ):
                raise ValueError("Server లో వాడండి.")

            await self.ensure_voice(interaction.user)

            self.bot.voice_text_channels[
                interaction.guild.id
            ] = interaction.channel_id

            track = await self.enqueue(
                interaction.guild,
                query,
                str(interaction.user),
            )

            await interaction.followup.send(
                f"🎵 Queueలో చేర్చాను: **{track['title']}** "
                f"· `{track['source']}`"
            )

        except Exception as error:
            log.exception("/play failed")
            await interaction.followup.send(
                f"Play failed: {str(error)[:450]}",
                ephemeral=True,
            )

    @app_commands.command(name="pause", description="Pause music")
    async def pause(self, interaction):
        vc = interaction.guild.voice_client if interaction.guild else None

        if vc and vc.is_playing():
            vc.pause()
            message = "⏸️ Pause అయింది."
        else:
            message = "పాట ప్లే కావడం లేదు."

        await interaction.response.send_message(
            message,
            ephemeral=True,
        )

    @app_commands.command(name="resume", description="Resume music")
    async def resume(self, interaction):
        vc = interaction.guild.voice_client if interaction.guild else None

        if vc and vc.is_paused():
            vc.resume()
            message = "▶️ Resume అయింది."
        else:
            message = "Paused పాట లేదు."

        await interaction.response.send_message(
            message,
            ephemeral=True,
        )

    @app_commands.command(name="skip", description="Skip song")
    async def skip(self, interaction):
        vc = interaction.guild.voice_client if interaction.guild else None

        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
            message = "⏭️ Skip చేశాను."
        else:
            message = "పాట లేదు."

        await interaction.response.send_message(
            message,
            ephemeral=True,
        )

    @app_commands.command(
        name="stop",
        description="Stop music and clear queue",
    )
    async def stop(self, interaction):
        gid = interaction.guild_id

        self.queues[gid].clear()
        self.now_playing.pop(gid, None)

        vc = interaction.guild.voice_client if interaction.guild else None

        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()

        await interaction.response.send_message(
            "⏹️ Music ఆపి queue clear చేశాను.",
            ephemeral=True,
        )

    @app_commands.command(name="queue", description="Show queue")
    async def queue(self, interaction):
        gid = interaction.guild_id
        current = self.now_playing.get(gid)
        items = list(self.queues[gid])[:10]

        lines = [
            f"🎵 Now playing: **{current['title']}**"
            if current
            else "పాట ప్లే కావడం లేదు."
        ]

        lines += [
            f"{number}. {item['title']}"
            for number, item in enumerate(items, 1)
        ]

        await interaction.response.send_message(
            "\n".join(lines),
            ephemeral=True,
        )

    @app_commands.command(
        name="volume",
        description="Set volume 1-100",
    )
    async def volume(
        self,
        interaction,
        percent: app_commands.Range[int, 1, 100],
    ):
        gid = interaction.guild_id
        self.volumes[gid] = percent / 100

        vc = interaction.guild.voice_client if interaction.guild else None

        if vc and isinstance(
            vc.source,
            discord.PCMVolumeTransformer,
        ):
            vc.source.volume = percent / 100

        await interaction.response.send_message(
            f"🔊 Volume {percent}%",
            ephemeral=True,
        )

    async def voice_play(self, guild, query):
        return await self.enqueue(
            guild,
            query,
            "Voice assistant",
        )


async def setup(bot):
    await bot.add_cog(MusicPlayer(bot))
