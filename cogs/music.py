import asyncio, logging
from collections import defaultdict, deque
from urllib.parse import urlparse
import aiohttp, discord, yt_dlp
from discord import app_commands
from discord.ext import commands
log = logging.getLogger(__name__)
YDL = {"format":"bestaudio/best","noplaylist":True,"quiet":True,"no_warnings":True,"source_address":"0.0.0.0","socket_timeout":25,"retries":2,"extractor_retries":2}
BEFORE = "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"
OPTIONS = "-vn -loglevel error"

class MusicPlayer(commands.Cog):
    def __init__(self, bot):
        self.bot=bot; self.queues=defaultdict(deque); self.now_playing={}; self.volumes=defaultdict(lambda:.65); self.locks=defaultdict(asyncio.Lock)

    async def resolve(self, query):
        query=query.strip()
        if "open.spotify.com/track/" in query:
            p=urlparse(query).path.strip("/").split("/")
            if len(p)<2 or p[-2]!="track": raise ValueError("Spotify track link మాత్రమే ఇవ్వండి.")
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=20)) as s:
                async with s.get("https://open.spotify.com/oembed",params={"url":query}) as r:
                    if r.status!=200: raise RuntimeError("Spotify metadata దొరకలేదు.")
                    data=await r.json()
            query=f"{data.get('title','')} {data.get('author_name','')}".strip()
        def extract():
            def norm(info):
                if info and "entries" in info: info=next((x for x in info["entries"] if x),None)
                if not info or not info.get("url"): raise RuntimeError("Playable audio దొరకలేదు.")
                return {"title":info.get("title","Unknown"),"url":info["url"],"source":info.get("extractor_key","audio"),"webpage_url":info.get("webpage_url","")}
            if query.startswith(("http://","https://")):
                with yt_dlp.YoutubeDL(YDL) as y: return norm(y.extract_info(query,download=False))
            errors=[]
            for prefix in ("ytsearch1:","scsearch1:"):
                try:
                    with yt_dlp.YoutubeDL(YDL) as y: return norm(y.extract_info(prefix+query,download=False))
                except Exception as e:
                    errors.append(str(e)); log.warning("%s search failed: %s",prefix,e)
            raise RuntimeError("YouTube మరియు SoundCloud search విఫలమయ్యాయి. YouTube anti-bot verification ఉంటే మరో పాట/direct URL ప్రయత్నించండి.")
        return await asyncio.to_thread(extract)

    async def enqueue(self,guild,query,requester="Unknown"):
        track=await self.resolve(query); track["requester"]=requester; self.queues[guild.id].append(track)
        vc=guild.voice_client
        if vc and vc.is_connected() and not vc.is_playing() and not vc.is_paused(): await self.play_next(guild.id)
        return track

    async def play_next(self,gid):
        async with self.locks[gid]:
            guild=self.bot.get_guild(gid); vc=guild.voice_client if guild else None
            if not vc or not vc.is_connected() or not self.queues[gid]:
                self.now_playing.pop(gid,None); return
            track=self.queues[gid].popleft(); self.now_playing[gid]=track
            try:
                src=discord.PCMVolumeTransformer(discord.FFmpegPCMAudio(track["url"],before_options=BEFORE,options=OPTIONS),volume=self.volumes[gid])
                def after(err):
                    if err: log.error("Audio playback error: %s",err)
                    fut=asyncio.run_coroutine_threadsafe(self.play_next(gid),self.bot.loop)
                    fut.add_done_callback(lambda f: log.error("Queue advance: %s",f.exception()) if not f.cancelled() and f.exception() else None)
                vc.play(src,after=after); log.info("Playing %s",track["title"])
            except Exception:
                self.now_playing.pop(gid,None); log.exception("Playback start failed")

    async def ensure_voice(self,member):
        vc=await self.bot.voice_manager.connect(member)
        cog=self.bot.get_cog("VoiceAssistant")
        if cog: cog.start_listening(vc)
        return vc

    @app_commands.command(name="play",description="Play song by name or Spotify/audio URL")
    async def play(self,interaction,query:str):
        await interaction.response.defer(thinking=True)
        try:
            if not interaction.guild or not isinstance(interaction.user,discord.Member): raise ValueError("Server లో వాడండి.")
            await self.ensure_voice(interaction.user)
            self.bot.voice_text_channels[interaction.guild.id]=interaction.channel_id
            t=await self.enqueue(interaction.guild,query,str(interaction.user))
            await interaction.followup.send(f"🎵 Queueలో చేర్చాను: **{t['title']}** · `{t['source']}`")
        except Exception as e:
            log.exception("/play failed"); await interaction.followup.send(f"Play failed: {str(e)[:450]}",ephemeral=True)

    @app_commands.command(name="pause",description="Pause music")
    async def pause(self,i):
        v=i.guild.voice_client if i.guild else None
        if v and v.is_playing(): v.pause(); m="⏸️ Pause అయింది."
        else: m="పాట ప్లే కావడం లేదు."
        await i.response.send_message(m,ephemeral=True)

    @app_commands.command(name="resume",description="Resume music")
    async def resume(self,i):
        v=i.guild.voice_client if i.guild else None
        if v and v.is_paused(): v.resume(); m="▶️ Resume అయింది."
        else: m="Paused పాట లేదు."
        await i.response.send_message(m,ephemeral=True)

    @app_commands.command(name="skip",description="Skip song")
    async def skip(self,i):
        v=i.guild.voice_client if i.guild else None
        if v and (v.is_playing() or v.is_paused()): v.stop(); m="⏭️ Skip చేశాను."
        else: m="పాట లేదు."
        await i.response.send_message(m,ephemeral=True)

    @app_commands.command(name="stop",description="Stop music and clear queue")
    async def stop(self,i):
        gid=i.guild_id; self.queues[gid].clear(); self.now_playing.pop(gid,None)
        v=i.guild.voice_client if i.guild else None
        if v and (v.is_playing() or v.is_paused()): v.stop()
        await i.response.send_message("⏹️ Music ఆపి queue clear చేశాను.",ephemeral=True)

    @app_commands.command(name="queue",description="Show queue")
    async def queue(self,i):
        gid=i.guild_id; cur=self.now_playing.get(gid); items=list(self.queues[gid])[:10]
        lines=[f"🎵 Now playing: **{cur['title']}**" if cur else "పాట ప్లే కావడం లేదు."]
        lines += [f"{n}. {x['title']}" for n,x in enumerate(items,1)]
        await i.response.send_message("\\n".join(lines),ephemeral=True)

    @app_commands.command(name="volume",description="Set volume 1-100")
    async def volume(self,i,percent:app_commands.Range[int,1,100]):
        gid=i.guild_id; self.volumes[gid]=percent/100; v=i.guild.voice_client if i.guild else None
        if v and isinstance(v.source,discord.PCMVolumeTransformer): v.source.volume=percent/100
        await i.response.send_message(f"🔊 Volume {percent}%",ephemeral=True)

    async def voice_play(self,guild,query): return await self.enqueue(guild,query,"Voice assistant")

async def setup(bot): await bot.add_cog(MusicPlayer(bot))
