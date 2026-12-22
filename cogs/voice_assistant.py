import asyncio, io, logging, math, os, struct, tempfile, threading, time, wave
from collections import defaultdict
import discord
from discord.ext import commands
from discord.ext import voice_recv
log=logging.getLogger(__name__)

class PerSpeakerSink(voice_recv.AudioSink):
    def __init__(self):
        super().__init__(); self.buffers=defaultdict(bytearray); self.last={}; self.lock=threading.Lock(); self.last_log=0
    def wants_opus(self): return False
    def write(self,user,data):
        if not user or getattr(user,"bot",False) or not data.pcm: return
        pcm=data.pcm[:len(data.pcm)//2*2]
        try:
            n=len(pcm)//2; vals=struct.unpack("<"+"h"*n,pcm); rms=math.sqrt(sum(x*x for x in vals)/max(n,1))
        except Exception: return
        now=time.monotonic()
        with self.lock:
            if now-self.last_log>10:
                log.info("Voice packets received: speaker=%s rms=%.1f",user.id,rms); self.last_log=now
            if rms<150: return
            if len(self.buffers[user.id])<48000*2*2*10: self.buffers[user.id].extend(pcm)
            self.last[user.id]=(user,now)
    def take_ready(self):
        ready=[]; now=time.monotonic()
        with self.lock:
            for uid,(user,last) in list(self.last.items()):
                if now-last<1.0: continue
                pcm=bytes(self.buffers.pop(uid,b"")); self.last.pop(uid,None)
                if len(pcm)>=int(48000*2*2*.35): ready.append((user,pcm))
        return ready
    def cleanup(self):
        with self.lock: self.buffers.clear(); self.last.clear()

class VoiceAssistant(commands.Cog):
    def __init__(self,bot): self.bot=bot; self.sinks={}; self.tasks={}; self.gemini=None; self.speaking=set()
    def start_listening(self,vc):
        gid=vc.guild.id
        if not isinstance(vc,voice_recv.VoiceRecvClient): log.error("Not a VoiceRecvClient"); return
        if vc.is_listening(): return
        old=self.tasks.get(gid)
        if old and not old.done(): old.cancel()
        sink=PerSpeakerSink(); self.sinks[gid]=sink
        vc.listen(sink,after=lambda e: log.error("Voice receive stopped: %s",e) if e else log.info("Voice receive stopped"))
        self.tasks[gid]=self.bot.loop.create_task(self.listen_loop(vc.guild,sink))
        log.info("Voice listener started guild=%s",gid)
    def stop_listening_task(self,gid):
        task=self.tasks.pop(gid,None)
        if task and not task.done(): task.cancel()
        sink=self.sinks.pop(gid,None)
        if sink: sink.cleanup()
    async def listen_loop(self,guild,sink):
        try:
            while True:
                await asyncio.sleep(.25); vc=guild.voice_client
                if not vc or not vc.is_connected() or not vc.is_listening():
                    log.warning("Voice receive loop ended guild=%s",guild.id); return
                for member,pcm in sink.take_ready():
                    if member.id==self.bot.settings.owner_id:
                        log.info("Owner speech segment: %s bytes",len(pcm))
                        asyncio.create_task(self.transcribe_execute(guild,member,pcm))
        except asyncio.CancelledError: raise
        except Exception: log.exception("Recognition loop crashed")
    async def transcribe(self,pcm):
        from google.genai import Client,types
        if self.gemini is None: self.gemini=Client(api_key=self.bot.settings.gemini_api_key)
        b=io.BytesIO()
        with wave.open(b,"wb") as w:
            w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes(pcm)
        part=types.Part.from_bytes(data=b.getvalue(),mime_type="audio/wav")
        result=await asyncio.to_thread(self.gemini.models.generate_content,model=self.bot.settings.gemini_model,contents=["Transcribe exactly in Telugu or English, preserving original language. Return only spoken words.",part])
        return (result.text or "").strip()
    async def send_text(self,guild,msg):
        cid=self.bot.voice_text_channels.get(guild.id); ch=guild.get_channel(cid) if cid else None
        if not ch: ch=guild.system_channel
        if not ch: ch=next((x for x in guild.text_channels if x.permissions_for(guild.me).send_messages),None)
        if ch:
            try: await ch.send(msg)
            except discord.HTTPException: log.exception("Could not post voice text")
    async def transcribe_execute(self,guild,member,pcm):
        try:
            words=await self.transcribe(pcm)
            if not words: log.info("Gemini returned empty transcript"); return
            log.info("Voice command from owner: %s",words)
            await self.send_text(guild,f"🎙️ **మీరు చెప్పింది:** {words}")
            answer=await self.execute(guild,words)
            if answer: await self.respond(guild,answer)
        except Exception:
            log.exception("Transcription/command failed")
            await self.respond(guild,"మీ మాటలు అర్థం కాలేదు. మళ్లీ చెప్పండి.")
    async def respond(self,guild,msg):
        await self.send_text(guild,f"🤖 **HanuBot:** {msg}")
        await self.speak(guild,msg)
    async def speak(self,guild,msg):
        vc=guild.voice_client
        if not vc or not vc.is_connected() or guild.id in self.speaking: return
        self.speaking.add(guild.id); path=None; paused=vc.is_playing()
        try:
            import edge_tts
            voice="te-IN-MohanNeural" if any("\u0c00"<=c<="\u0c7f" for c in msg) else "en-IN-PrabhatNeural"
            with tempfile.NamedTemporaryFile(suffix=".mp3",delete=False) as f: path=f.name
            await edge_tts.Communicate(msg[:850],voice=voice).save(path)
            if paused and vc.is_playing(): vc.pause()
            done=asyncio.Event()
            def after(err):
                if err: log.error("TTS audio error: %s",err)
                self.bot.loop.call_soon_threadsafe(done.set)
            vc.play(discord.FFmpegPCMAudio(path,options="-vn -loglevel error"),after=after)
            await asyncio.wait_for(done.wait(),timeout=50)
        except Exception: log.exception("TTS failed")
        finally:
            if path and os.path.exists(path):
                try: os.remove(path)
                except OSError: pass
            if paused and vc.is_connected() and vc.is_paused(): vc.resume()
            self.speaking.discard(guild.id)
    async def execute(self,guild,spoken):
        t=" ".join(spoken.lower().split()); vc=guild.voice_client; music=self.bot.get_cog("MusicPlayer")
        if any(x in t for x in ("leave vc","leave voice","disconnect","వాయిస్ నుంచి వెళ్ళిపో","వాయిస్ ఛానల్ నుంచి వెళ్ళిపో","బయటకు వెళ్ళు","వెళ్లిపో","వెళ్ళిపో")):
            await self.bot.voice_manager.disconnect(guild); self.stop_listening_task(guild.id); return "Voice Channel నుంచి బయటకు వచ్చాను."
        if any(x in t for x in ("pause","పాజ్","పాట ఆపు")):
            if vc and vc.is_playing(): vc.pause(); return "పాట Pause చేశాను."
            return "పాట ప్లే కావడం లేదు."
        if any(x in t for x in ("resume","play again","రెస్యూమ్","మళ్ళీ ప్లే")):
            if vc and vc.is_paused(): vc.resume(); return "పాట Resume చేశాను."
            return "Paused పాట లేదు."
        if any(x in t for x in ("skip","next","నెక్స్ట్","తర్వాతి పాట","తదుపరి పాట")):
            if vc and (vc.is_playing() or vc.is_paused()): vc.stop(); return "తర్వాతి పాటకు మారుస్తున్నాను."
            return "Skip చేయడానికి పాట లేదు."
        if any(x in t for x in ("stop music","మ్యూజిక్ ఆపు","పాటలు ఆపు","స్టాప్")):
            if music: music.queues[guild.id].clear(); music.now_playing.pop(guild.id,None)
            if vc and (vc.is_playing() or vc.is_paused()): vc.stop()
            return "Music ఆపి queue clear చేశాను."
        q=t
        for prefix in ("play ","ప్లే ","పాట ప్లే చేయి ","పాట ప్లే చెయ్యి ","పాట వేయి ","వేయి ","ప్లే చెయ్యి ","ప్లే చేయి ","పాట పెట్టు "):
            if q.startswith(prefix): q=q[len(prefix):].strip(); break
        else:
            for marker in ("ప్లే చేయి","ప్లే చెయ్యి","పాట వేయి","పాట పెట్టు","play"):
                if marker in q: q=q.split(marker,1)[1].strip(" ,.!?"); break
        if q.startswith("పాట "): q=q[4:].strip()
        if q and len(q)>=2 and music:
            try:
                track=await music.voice_play(guild,q)
                return f"{track['title']} పాటను queueలో పెట్టాను."
            except Exception as e:
                log.exception("Voice music search failed"); return f"పాట దొరకలేదు: {str(e)[:150]}"
        return "నేను విన్నాను. పాట కోసం 'ప్లే [పాట పేరు]' అని చెప్పండి."
    @commands.Cog.listener()
    async def on_voice_state_update(self,member,before,after):
        if member.id==self.bot.settings.owner_id and after.channel:
            vc=member.guild.voice_client
            if vc and vc.is_connected(): self.start_listening(vc)
    def cog_unload(self):
        for task in self.tasks.values(): task.cancel()

async def setup(bot): await bot.add_cog(VoiceAssistant(bot))
