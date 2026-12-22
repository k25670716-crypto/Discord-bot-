import asyncio
import logging
import random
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
FFMPEG_OPTIONS = "-vn -loglevel warning -bufsize 512k"


class PlayerControls(discord.ui.View):
    def __init__(self, cog, guild_id):
        super().__init__(timeout=None)
        self.cog = cog
        self.guild_id = guild_id

    async def interaction_check(self, interaction):
        if not interaction.guild or interaction.guild.id != self.guild_id:
            await interaction.response.send_message("ఈ Player వేరే సర్వర్‌ది.", ephemeral=True)
            return False
        return True

    @discord.ui.button(emoji="⏸️", style=discord.ButtonStyle.secondary)
    async def pause_resume(self, interaction, button):
        vc = interaction.guild.voice_client
        if vc and vc.is_playing():
            vc.pause()
            button.emoji = "▶️"
            await interaction.response.edit_message(view=self)
        elif vc and vc.is_paused():
            vc.resume()
            button.emoji = "⏸️"
            await interaction.response.edit_message(view=self)
        else:
            await interaction.response.send_message("ప్రస్తుతం పాట ప్లే కావడం లేదు.", ephemeral=True)

    @discord.ui.button(emoji="⏭️", style=discord.ButtonStyle.secondary)
    async def skip(self, interaction, button):
        vc = interaction.guild.voice_client
        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
            await interaction.response.send_message("⏭️ పాట Skip చేశాను.", ephemeral=True)
        else:
            await interaction.response.send_message("Skip చేయడానికి పాట లేదు.", ephemeral=True)

    @discord.ui.button(emoji="📜", style=discord.ButtonStyle.secondary)
    async def show_queue(self, interaction, button):
        await interaction.response.send_message(self.cog.queue_text(self.guild_id), ephemeral=True)

    @discord.ui.button(emoji="⏹️", style=discord.ButtonStyle.danger)
    async def stop(self, interaction, button):
        self.cog.queues[self.guild_id].clear()
        self.cog.looping[self.guild_id] = False
        self.cog.now_playing.pop(self.guild_id, None)
        vc = interaction.guild.voice_client
        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
        await interaction.response.send_message("⏹️ Music ఆపి Queue క్లియర్ చేశాను.", ephemeral=True)

    @discord.ui.button(label="Loop", emoji="🔁", style=discord.ButtonStyle.secondary, row=1)
    async def loop(self, interaction, button):
        self.cog.looping[self.guild_id] = not self.cog.looping[self.guild_id]
        button.style = discord.ButtonStyle.success if self.cog.looping[self.guild_id] else discord.ButtonStyle.secondary
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="Shuffle", emoji="🔀", style=discord.ButtonStyle.secondary, row=1)
    async def shuffle(self, interaction, button):
        q = self.cog.queues[self.guild_id]
        items = list(q)
        random.shuffle(items)
        q.clear()
        q.extend(items)
        await interaction.response.send_message("🔀 Queue Shuffle చేశాను.", ephemeral=True)


class MusicPlayer(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.queues = defaultdict(deque)
        self.now_playing = {}
        self.volumes = defaultdict(lambda: 0.65)
        self.locks = defaultdict(asyncio.Lock)
        self.looping = defaultdict(bool)
        self.player_messages = {}

    async def resolve(self, query):
        query = query.strip()
        if "open.spotify.com/track/" in query:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as session:
                async with session.get("https://open.spotify.com/oembed", params={"url": query}) as response:
                    if response.status != 200:
                        raise RuntimeError("Spotify track metadata దొరకలేదు.")
                    data = await response.json()
            query = f"{data.get('title', '')} {data.get('author_name', '')}".strip()

        def extract():
            def normalize(info):
                if info and "entries" in info:
                    info = next((x for x in info["entries"] if x), None)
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
                    return normalize(ydl.extract_info(query, download=False))

            errors = []
            for prefix in ("ytsearch1:", "scsearch1:"):
                try:
                    with yt_dlp.YoutubeDL(YDL) as ydl:
                        return normalize(ydl.extract_info(prefix + query, download=False))
                except Exception as exc:
                    errors.append(str(exc))
                    log.warning("%s failed: %s", prefix, exc)
            raise RuntimeError("YouTube/SoundCloudలో పాట దొరకలేదు. మరో పాట పేరు లేదా direct audio URL ప్రయత్నించండి.")

        return await asyncio.to_thread(extract)

    async def ensure_voice(self, member):
        return await self.bot.voice_manager.connect(member)

    def queue_text(self, gid):
        current = self.now_playing.get(gid)
        lines = [f"🎵 **Now Playing:** {current['title']}" if current else "ఇప్పుడు పాట ప్లే కావడం లేదు."]
        for i, track in enumerate(list(self.queues[gid])[:10], 1):
            lines.append(f"{i}. {track['title']}")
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
            description=f"**{track['title']}**\nRequested by: {track.get('requester', 'Unknown')}",
            color=discord.Color.blurple(),
        )
        embed.add_field(name="Queue", value=str(len(self.queues[gid])), inline=True)
        embed.add_field(name="Loop", value="On" if self.looping[gid] else "Off", inline=True)
        message = self.player_messages.get(gid)
        view = PlayerControls(self, gid)
        try:
            if message:
                await message.edit(embed=embed, view=view)
            else:
                self.player_messages[gid] = await channel.send(embed=embed, view=view)
        except discord.NotFound:
            self.player_messages[gid] = await channel.send(embed=embed, view=view)
        except Exception:
            log.exception("Could not update music player message")

    async def enqueue(self, guild, query, requester, channel_id):
        track = await self.resolve(query)
        track["requester"] = requester
        track["search_query"] = query
        self.queues[guild.id].append(track)
        self.bot.voice_text_channels[guild.id] = channel_id
        vc = guild.voice_client
        if vc and vc.is_connected() and not vc.is_playing() and not vc.is_paused():
            await self.play_next(guild.id)
        return track

    async def refresh_track(self, track):
        url = track.get("webpage_url")
        if not url:
            return track
        try:
            fresh = await self.resolve(url)
            fresh["requester"] = track.get("requester", "Unknown")
            fresh["search_query"] = track.get("search_query", "")
            return fresh
        except Exception:
            log.exception("Audio URL refresh failed; using existing URL")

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
                header_text = "".join(f"{k}: {v}\r\n" for k, v in headers.items())
                args = ["-nostdin", "-reconnect", "1", "-reconnect_streamed", "1",
                        "-reconnect_delay_max", "5", "-rw_timeout", "15000000"]
                if header_text:
                    args.extend(["-headers", header_text])
                audio = discord.FFmpegPCMAudio(
                    track["url"], before_options=shlex.join(args), options=FFMPEG_OPTIONS
                )
                source = discord.PCMVolumeTransformer(audio, volume=self.volumes[gid])

                def after(error):
                    if error:
                        log.error("Playback error for %s: %s", track["title"], error)
                    if self.looping[gid]:
                        self.queues[gid].append(track)
                    future = asyncio.run_coroutine_threadsafe(self.play_next(gid), self.bot.loop)
                    def report(done):
                        if not done.cancelled() and done.exception():
                            log.error("Queue advance failed: %s", done.exception())
                    future.add_done_callback(report)

                vc.play(source, after=after)
                log.info("Started audio playback: %s | source=%s", track["title"], track["source"])
                channel_id = self.bot.voice_text_channels.get(gid)
                if channel_id:
                    asyncio.create_task(self.post_player(gid, channel_id))
            except Exception:
                self.now_playing.pop(gid, None)
                log.exception("Playback start failed for %s", track.get("title"))
                if self.queues[gid]:
                    asyncio.create_task(self.play_next(gid))

    async def play_request(self, member, query, channel):
        if not member.guild:
            raise ValueError("Serverలో ఉపయోగించండి.")
        await self.ensure_voice(member)
        return await self.enqueue(member.guild, query, str(member), channel.id)

    @app_commands.command(name="play", description="Play a song by name or URL")
    async def slash_play(self, interaction, query: str):
        await interaction.response.defer(thinking=True)
        try:
            if not isinstance(interaction.user, discord.Member):
                raise ValueError("Serverలో ఉపయోగించండి.")
            track = await self.play_request(interaction.user, query, interaction.channel)
            await interaction.followup.send(f"🎵 Queueలో చేర్చాను: **{track['title']}**")
        except Exception as exc:
            log.exception("/play failed")
            await interaction.followup.send(f"Play failed: {str(exc)[:400]}", ephemeral=True)

    @commands.command(name="p", aliases=["play"])
    async def prefix_play(self, ctx, *, query: str):
        try:
            track = await self.play_request(ctx.author, query, ctx.channel)
            await ctx.send(f"🎵 Queueలో చేర్చాను: **{track['title']}**")
        except Exception as exc:
            log.exception(".p failed")
            await ctx.send(f"Play failed: {str(exc)[:350]}")

    @app_commands.command(name="pause", description="Pause music")
    async def pause(self, interaction):
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and vc.is_playing():
            vc.pause()
            await interaction.response.send_message("⏸️ Pause అయింది.")
        else:
            await interaction.response.send_message("పాట ప్లే కావడం లేదు.", ephemeral=True)

    @app_commands.command(name="resume", description="Resume music")
    async def resume(self, interaction):
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and vc.is_paused():
            vc.resume()
            await interaction.response.send_message("▶️ Resume అయింది.")
        else:
            await interaction.response.send_message("Paused పాట లేదు.", ephemeral=True)

    @app_commands.command(name="skip", description="Skip current song")
    async def skip(self, interaction):
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
            await interaction.response.send_message("⏭️ Skip చేశాను.")
        else:
            await interaction.response.send_message("పాట లేదు.", ephemeral=True)

    @app_commands.command(name="stop", description="Stop music and clear queue")
    async def stop(self, interaction):
        gid = interaction.guild_id
        self.queues[gid].clear()
        self.looping[gid] = False
        self.now_playing.pop(gid, None)
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and (vc.is_playing() or vc.is_paused()):
            vc.stop()
        await interaction.response.send_message("⏹️ Music ఆపి Queue క్లియర్ చేశాను.")

    @app_commands.command(name="queue", description="Show music queue")
    async def queue(self, interaction):
        await interaction.response.send_message(self.queue_text(interaction.guild_id), ephemeral=True)

    @app_commands.command(name="volume", description="Set volume from 1 to 100")
    async def volume(self, interaction, percent: app_commands.Range[int, 1, 100]):
        gid = interaction.guild_id
        self.volumes[gid] = percent / 100
        vc = interaction.guild.voice_client if interaction.guild else None
        if vc and isinstance(vc.source, discord.PCMVolumeTransformer):
            vc.source.volume = percent / 100
        await interaction.response.send_message(f"🔊 Volume {percent}%")

    @app_commands.command(name="shuffle", description="Shuffle queued songs")
    async def slash_shuffle(self, interaction):
        items = list(self.queues[interaction.guild_id])
        random.shuffle(items)
        self.queues[interaction.guild_id].clear()
        self.queues[interaction.guild_id].extend(items)
        await interaction.response.send_message("🔀 Queue Shuffle చేశాను.", ephemeral=True)

    @app_commands.command(name="loop", description="Toggle current queue loop")
    async def slash_loop(self, interaction):
        gid = interaction.guild_id
        self.looping[gid] = not self.looping[gid]
        await interaction.response.send_message(f"🔁 Loop {'On' if self.looping[gid] else 'Off'}", ephemeral=True)


async def setup(bot):
    await bot.add_cog(MusicPlayer(bot))
