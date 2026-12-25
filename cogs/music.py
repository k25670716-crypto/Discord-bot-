import asyncio
import logging
import random
import shlex
from collections import defaultdict, deque

import aiohttp
import discord
import yt_dlp
from discord import app_commands
from discord.ext import commands

log = logging.getLogger(__name__)

YDL = {
    "format": "bestaudio[protocol=https]/bestaudio[protocol=http]/bestaudio/best",
    "noplaylist": True,
    "quiet": True,
    "socket_timeout": 30,
    "retries": 5,
    "extractor_retries": 3,
    "fragment_retries": 5,
}

FFMPEG_OPTIONS = "-vn -loglevel warning"


class PlayerControls(discord.ui.View):
    def __init__(self, cog, guild_id):
        super().__init__(timeout=None)
        self.cog = cog
        self.guild_id = guild_id

    async def interaction_check(self, interaction):
        if interaction.guild_id != self.guild_id:
            await interaction.response.send_message(
                "ఈ Player వేరే సర్వర్‌ది.",
                ephemeral=True
            )
            return False
        return True

    @discord.ui.button(
        emoji="⏸️",
        style=discord.ButtonStyle.secondary
    )
    async def pause_resume(self, interaction, button):
        vc = interaction.guild.voice_client

        if vc and vc.is_playing():
            vc.pause()
            button.emoji = "▶️"

        elif vc and vc.is_paused():
            vc.resume()
            button.emoji = "⏸️"

        else:
            await interaction.response.send_message(
                "పాట ప్లే కావడం లేదు.",
                ephemeral=True
            )
            return

        await interaction.response.edit_message(
            view=self
        )

    @discord.ui.button(
        emoji="⏭️",
        style=discord.ButtonStyle.secondary
    )
    async def skip(self, interaction, button):
        ok = self.cog.skip_track(interaction.guild)

        await interaction.response.send_message(
            "⏭️ Skip చేశాను." if ok else "పాట లేదు.",
            ephemeral=True
        )

    @discord.ui.button(
        emoji="📜",
        style=discord.ButtonStyle.secondary
    )
    async def show_queue(self, interaction, button):
        await interaction.response.send_message(
            self.cog.queue_text(self.guild_id),
            ephemeral=True
        )

    @discord.ui.button(
        emoji="⏹️",
        style=discord.ButtonStyle.danger
    )
    async def stop(self, interaction, button):
        self.cog.stop_tracks(interaction.guild)

        await interaction.response.send_message(
            "⏹️ Music ఆపాను.",
            ephemeral=True
        )

    @discord.ui.button(
        label="Loop",
        emoji="🔁",
        style=discord.ButtonStyle.secondary,
        row=1
    )
    async def loop(self, interaction, button):
        self.cog.looping[self.guild_id] = (
            not self.cog.looping[self.guild_id]
        )

        button.style = (
            discord.ButtonStyle.success
            if self.cog.looping[self.guild_id]
            else discord.ButtonStyle.secondary
        )

        await interaction.response.edit_message(
            view=self
        )

    @discord.ui.button(
        label="Shuffle",
        emoji="🔀",
        style=discord.ButtonStyle.secondary,
        row=1
    )
    async def shuffle(self, interaction, button):
        self.cog.shuffle_tracks(self.guild_id)

        await interaction.response.send_message(
            "🔀 Queue Shuffle చేశాను.",
            ephemeral=True
        )


class MusicPlayer(commands.Cog):

    def __init__(self, bot):
        self.bot = bot
        self.queues = defaultdict(deque)
        self.now_playing = {}
        self.volumes = defaultdict(lambda: 0.65)
        self.locks = defaultdict(asyncio.Lock)
        self.looping = defaultdict(bool)
        self.player_messages = {}
        self.generations = defaultdict(int)

    async def resolve(self, query):
        query = query.strip()

        if "open.spotify.com/track/" in query:

            async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=20)
            ) as session:

                async with session.get(
                    "https://open.spotify.com/oembed",
                    params={"url": query}
                ) as response:

                    if response.status != 200:
                        raise RuntimeError(
                            "Spotify track metadata దొరకలేదు."
                        )

                    data = await response.json()

            query = (
                f"{data.get('title', '')} "
                f"{data.get('author_name', '')}"
            ).strip()

        def extract():

            target = (
                query
                if query.startswith(
                    ("http://", "https://")
                )
                else "scsearch1:" + query
            )

            with yt_dlp.YoutubeDL(YDL) as ydl:
                info = ydl.extract_info(
                    target,
                    download=False
                )

            if info and "entries" in info:
                info = next(
                    (x for x in info["entries"] if x),
                    None
                )

            if not info or not info.get("url"):
                raise RuntimeError(
                    "Playable audio దొరకలేదు."
                )

            return {
                "title": info.get("title", "Unknown"),
                "url": info["url"],
                "source": info.get(
                    "extractor_key", "audio"
                ),
                "webpage_url": info.get(
                    "webpage_url", ""
                ),
                "http_headers": (
                    info.get("http_headers") or {}
                ),
                "protocol": info.get("protocol", ""),
            }

        return await asyncio.to_thread(extract)

    async def ensure_voice(self, member):
        return await self.bot.voice_manager.connect(
            member
        )

    def queue_text(self, gid):
        current = self.now_playing.get(gid)

        lines = [
            f"🎵 **Now Playing:** {current['title']}"
            if current
            else "ఇప్పుడు పాట ప్లే కావడం లేదు."
        ]

        for i, track in enumerate(
            list(self.queues[gid])[:10], 1
        ):
            lines.append(
                f"{i}. {track['title']}"
            )

        if len(lines) == 1 and not current:
            lines.append("Queue ఖాళీగా ఉంది.")

        return "\n".join(lines)[:1900]

    async def post_player(self, gid, channel_id):

        channel = self.bot.get_channel(channel_id)
        track = self.now_playing.get(gid)

        if not channel or not track:
            return

        embed = discord.Embed(
            title="🎶 Now Playing",
            description=(
                f"**{track['title']}**\n"
                f"Requested by: "
                f"{track.get('requester', 'Unknown')}"
            ),
            color=discord.Color.blurple()
        )

        embed.add_field(
            name="Queue",
            value=str(len(self.queues[gid])),
            inline=True
        )

        embed.add_field(
            name="Loop",
            value=(
                "On" if self.looping[gid] else "Off"
            ),
            inline=True
        )

        view = PlayerControls(self, gid)
        message = self.player_messages.get(gid)

        try:
            if message:
                await message.edit(
                    embed=embed,
                    view=view
                )
            else:
                self.player_messages[gid] = (
                    await channel.send(
                        embed=embed,
                        view=view
                    )
                )

        except discord.NotFound:
            self.player_messages[gid] = (
                await channel.send(
                    embed=embed,
                    view=view
                )
            )

        except Exception:
            log.exception(
                "Could not update music player message"
            )

    async def enqueue(
        self,
        guild,
        query,
        requester,
        channel_id
    ):

        track = await self.resolve(query)

        track.update(
            requester=requester,
            search_query=query
        )

        self.queues[guild.id].append(track)

        self.bot.voice_text_channels[guild.id] = (
            channel_id
        )

        await self.play_next(guild.id)

        return track

    async def refresh_track(self, track):

        url = (
            track.get("webpage_url")
            or track.get("search_query")
        )

        if not url:
            return track

        fresh = await self.resolve(url)

        fresh.update(
            requester=track.get(
                "requester", "Unknown"
            ),
            search_query=track.get(
                "search_query", ""
            )
        )

        return fresh

    async def play_next(self, gid):

        async with self.locks[gid]:

            guild = self.bot.get_guild(gid)
            vc = guild.voice_client if guild else None

            if not vc or not vc.is_connected():
                self.now_playing.pop(gid, None)
                return

            if (
                vc.is_playing()
                or vc.is_paused()
                or gid in self.now_playing
            ):
                return

            while self.queues[gid]:

                track = self.queues[gid].popleft()
                generation = self.generations[gid]
                audio = None

                try:

                    track = await self.refresh_track(
                        track
                    )

                    if (
                        generation != self.generations[gid]
                        or not vc.is_connected()
                    ):
                        return

                    args = [
                        "-nostdin",
                        "-reconnect", "1",
                        "-reconnect_streamed", "1",
                        "-reconnect_delay_max", "5",
                        "-rw_timeout", "30000000"
                    ]

                    if "m3u8" in track.get(
                        "protocol", ""
                    ):
                        args.extend([
                            "-http_persistent", "0",
                            "-http_multiple", "0"
                        ])

                    headers = (
                        track.get("http_headers") or {}
                    )

                    header_text = "".join(
                        f"{k}: {v}\r\n"
                        for k, v in headers.items()
                    )

                    if header_text:
                        args.extend([
                            "-headers",
                            header_text
                        ])

                    audio = discord.FFmpegPCMAudio(
                        track["url"],
                        before_options=shlex.join(args),
                        options=FFMPEG_OPTIONS
                    )

                    source = discord.PCMVolumeTransformer(
                        audio,
                        volume=self.volumes[gid]
                    )

                    self.now_playing[gid] = track

                    loop = asyncio.get_running_loop()

                    def after(
                        error,
                        track=track,
                        generation=generation
                    ):

                        if not loop.is_closed():

                            future = (
                                asyncio.run_coroutine_threadsafe(
                                    self.finish_track(
                                        gid,
                                        track,
                                        generation,
                                        error
                                    ),
                                    loop
                                )
                            )

                            def report(done):

                                if (
                                    not done.cancelled()
                                    and done.exception()
                                ):
                                    log.error(
                                        "Queue advance failed: %s",
                                        done.exception()
                                    )

                            future.add_done_callback(
                                report
                            )

                    vc.play(source, after=after)

                    log.info(
                        "Started audio playback: %s | source=%s | protocol=%s",
                        track["title"],
                        track["source"],
                        track["protocol"]
                    )

                    channel_id = (
                        self.bot.voice_text_channels.get(
                            gid
                        )
                    )

                    if channel_id:
                        asyncio.create_task(
                            self.post_player(
                                gid,
                                channel_id
                            )
                        )

                    return

                except Exception:

                    if audio:
                        audio.cleanup()

                    self.now_playing.pop(gid, None)

                    log.exception(
                        "Playback start failed"
                    )

                    if generation != self.generations[gid]:
                        return

            self.now_playing.pop(gid, None)

    async def finish_track(
        self,
        gid,
        track,
        generation,
        error
    ):

        if self.now_playing.get(gid) is track:

            self.now_playing.pop(gid, None)

            if error:
                log.error(
                    "Playback error: %s",
                    error
                )

            if (
                not error
                and self.looping[gid]
                and generation == self.generations[gid]
            ):
                self.queues[gid].append(track)

        await self.play_next(gid)

    def skip_track(self, guild):

        vc = guild.voice_client

        if vc and (
            vc.is_playing() or vc.is_paused()
        ):

            self.generations[guild.id] += 1
            vc.stop()

            return True

        return False

    def stop_tracks(self, guild):

        gid = guild.id

        self.generations[gid] += 1
        self.queues[gid].clear()
        self.looping[gid] = False
        self.now_playing.pop(gid, None)

        vc = guild.voice_client

        if vc and (
            vc.is_playing() or vc.is_paused()
        ):
            vc.stop()

    def shuffle_tracks(self, gid):

        items = list(self.queues[gid])

        random.shuffle(items)

        self.queues[gid].clear()
        self.queues[gid].extend(items)

    async def play_request(
        self,
        member,
        query,
        channel
    ):

        if not getattr(member, "guild", None):
            raise ValueError(
                "Serverలో ఉపయోగించండి."
            )

        await self.ensure_voice(member)

        return await self.enqueue(
            member.guild,
            query,
            str(member),
            channel.id
        )

    @app_commands.command(
        name="play",
        description="Play a song by name or URL"
    )
    async def slash_play(
        self,
        interaction,
        query: str
    ):

        await interaction.response.defer(
            thinking=True
        )

        try:

            track = await self.play_request(
                interaction.user,
                query,
                interaction.channel
            )

            await interaction.followup.send(
                f"🎵 Queueలో చేర్చాను: **{track['title']}**"
            )

        except Exception:

            log.exception("/play failed")

            await interaction.followup.send(
                "Play failed. మరో పాట ప్రయత్నించండి.",
                ephemeral=True
            )

    @commands.command(
        name="p",
        aliases=["play"]
    )
    async def prefix_play(
        self,
        ctx,
        *,
        query: str
    ):

        try:

            track = await self.play_request(
                ctx.author,
                query,
                ctx.channel
            )

            await ctx.send(
                f"🎵 Queueలో చేర్చాను: **{track['title']}**"
            )

        except Exception:

            log.exception(".p failed")

            await ctx.send(
                "Play failed. మరో పాట ప్రయత్నించండి."
            )

    @app_commands.command(
        name="pause",
        description="Pause music"
    )
    async def pause(self, interaction):

        vc = (
            interaction.guild.voice_client
            if interaction.guild
            else None
        )

        if vc and vc.is_playing():

            vc.pause()

            await interaction.response.send_message(
                "⏸️ Pause అయింది."
            )

        else:

            await interaction.response.send_message(
                "పాట ప్లే కావడం లేదు.",
                ephemeral=True
            )

    @app_commands.command(
        name="resume",
        description="Resume music"
    )
    async def resume(self, interaction):

        vc = (
            interaction.guild.voice_client
            if interaction.guild
            else None
        )

        if vc and vc.is_paused():

            vc.resume()

            await interaction.response.send_message(
                "▶️ Resume అయింది."
            )

        else:

            await interaction.response.send_message(
                "Paused పాట లేదు.",
                ephemeral=True
            )

    @app_commands.command(
        name="skip",
        description="Skip current song"
    )
    async def skip(self, interaction):

        ok = (
            interaction.guild
            and self.skip_track(interaction.guild)
        )

        await interaction.response.send_message(
            "⏭️ Skip చేశాను." if ok else "పాట లేదు."
        )

    @app_commands.command(
        name="stop",
        description="Stop music and clear queue"
    )
    async def stop(self, interaction):

        if interaction.guild:
            self.stop_tracks(interaction.guild)

        await interaction.response.send_message(
            "⏹️ Music ఆపి Queue క్లియర్ చేశాను."
        )

    @app_commands.command(
        name="queue",
        description="Show music queue"
    )
    async def queue(self, interaction):

        await interaction.response.send_message(
            self.queue_text(interaction.guild_id),
            ephemeral=True
        )

    @app_commands.command(
        name="volume",
        description="Set volume from 1 to 100"
    )
    async def volume(
        self,
        interaction,
        percent: app_commands.Range[int, 1, 100]
    ):

        gid = interaction.guild_id

        self.volumes[gid] = percent / 100

        vc = (
            interaction.guild.voice_client
            if interaction.guild
            else None
        )

        if vc and isinstance(
            vc.source,
            discord.PCMVolumeTransformer
        ):
            vc.source.volume = percent / 100

        await interaction.response.send_message(
            f"🔊 Volume {percent}%"
        )

    @app_commands.command(
        name="shuffle",
        description="Shuffle queued songs"
    )
    async def slash_shuffle(self, interaction):

        self.shuffle_tracks(interaction.guild_id)

        
        await interaction.response.send_message(
            "🔀 Queue Shuffle చేశాను."
        )

    @app_commands.command(
        name="loop",
        description="Toggle current queue loop"
    )
    async def slash_loop(self, interaction):
        gid = interaction.guild_id
        self.looping[gid] = not self.looping[gid]
        await interaction.response.send_message(
            f"🔁 Loop {'On' if self.looping[gid] else 'Off'}",
            ephemeral=True
        )

    @app_commands.command(
        name="audiotest",
        description="Test Discord voice audio"
    )
    @app_commands.guild_only()
    async def audiotest(self, interaction):
        await interaction.response.defer(
            thinking=True
        )

        audio = None

        try:
            await self.ensure_voice(interaction.user)
            vc = interaction.guild.voice_client

            if not vc or not vc.is_connected():
                raise RuntimeError("Voice not connected")

            if vc.is_playing() or vc.is_paused():
                await interaction.followup.send(
                    "ముందుగా /stop ఉపయోగించండి."
                )
                return

                      
            audio = discord.FFmpegOpusAudio(
                "sine=frequency=440:sample_rate=48000:duration=5",
                before_options="-nostdin -f lavfi",
                options="-vn -af volume=0.3 -loglevel info"
            
            )

            source = audio

            def after(error):
                if error:
                    log.error("Audio test failed: %s", error)
                else:
                    log.info("Audio test playback ended")

            log.info("VOICE MODE: %s", getattr(vc, "mode", "UNKNOWN"))
            log.info("DISCORD VERSION: %s", __import__("importlib.metadata", fromlist=["version"]).version("discord.py"))
            log.info("DAVEY VERSION: %s", __import__("importlib.metadata", fromlist=["version"]).version("davey"))
            for _ in range(60):
                if getattr(vc._connection, 
            "can_encrypt", False):
                   break
                await asyncio.sleep(0.5)
            log.info("DAVE AFTER WAIT: %s", getattr(vc._connection, "can_encrypt", "UNKNOWN"))
            log.info("DAVE VERSION: %s", getattr(vc._connection, "dave_protocol_version", "UNKNOWN"))
            log.info("DAVE READY: %s", getattr(vc._connection, "can_encrypt", "UNKNOWN"))
            log.info("PACKET TEST BEFORE: %s", vc.sequence)
            vc.play(source, after=after)
            await asyncio.sleep(2)
            log.info("PACKET TEST AFTER: %s", vc.sequence)
            log.info("VOICE DEBUG: Opus after play: %s", discord.opus.is_loaded())
            await interaction.followup.send(
                "🔊 5 seconds audio test started."
            )

        except Exception:
            if audio and not (
                interaction.guild.voice_client
                and interaction.guild.voice_client.is_playing()
            ):
                audio.cleanup()

            log.exception("Audio test failed")

            await interaction.followup.send(
                "❌ Audio test failed. Check Render logs."
            )


async def setup(bot):
    await bot.add_cog(MusicPlayer(bot))
