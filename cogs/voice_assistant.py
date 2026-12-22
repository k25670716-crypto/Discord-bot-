import asyncio
import io
import logging
import math
import struct
import wave
from collections import defaultdict

import discord
from discord.ext import commands
try:
    from discord.ext import voice_recv
except ImportError:
    voice_recv = None

log = logging.getLogger(__name__)


class PerSpeakerSink(voice_recv.AudioSink if voice_recv else object):
    """Collect short PCM utterances per speaker; callback runs on voice worker thread."""
    def __init__(self, cog):
        if voice_recv:
            super().__init__()
        self.cog = cog
        self.buffers = defaultdict(bytearray)
        self.last_audio = {}
        self.lock = __import__("threading").Lock()

    def wants_opus(self):
        return False

    def write(self, user, data):
        if not user or getattr(user, "bot", False) or not data.pcm:
            return
        pcm = data.pcm
        # Ignore near-silence packets to avoid repeatedly sending empty audio to Gemini.
        try:
            samples = struct.unpack("<" + "h" * (len(pcm) // 2), pcm[:len(pcm) // 2 * 2])
            rms = math.sqrt(sum(x * x for x in samples) / max(1, len(samples)))
        except Exception:
            return
        if rms < 240:
            return
        with self.lock:
            buf = self.buffers[user.id]
            if len(buf) < 48000 * 2 * 2 * 9:  # cap at about 9 seconds, 48kHz stereo s16
                buf.extend(pcm)
            self.last_audio[user.id] = (user, __import__("time").monotonic())

    def take_ready(self, silence_seconds=1.15, min_seconds=0.55):
        import time
        ready = []
        now = time.monotonic()
        with self.lock:
            for uid, (user, last) in list(self.last_audio.items()):
                if now - last < silence_seconds:
                    continue
                pcm = bytes(self.buffers.pop(uid, b""))
                self.last_audio.pop(uid, None)
                if len(pcm) >= int(48000 * 2 * 2 * min_seconds):
                    ready.append((user, pcm))
        return ready

    def cleanup(self):
        with self.lock:
            self.buffers.clear(); self.last_audio.clear()


class VoiceAssistant(commands.Cog):
    """Gemini speech-to-text and command routing for members in the bot's VC."""
    def __init__(self, bot):
        self.bot = bot
        self.sinks = {}
        self.tasks = {}
        self.gemini = None

    def start_listening(self, voice_client):
        if not voice_recv or not isinstance(voice_client, voice_recv.VoiceRecvClient):
            log.warning("Voice receive unavailable; install discord-ext-voice-recv")
            return
        if voice_client.is_listening():
            return
        sink = PerSpeakerSink(self)
        self.sinks[voice_client.guild.id] = sink
        voice_client.listen(sink, after=lambda error: log.error("Voice listener stopped: %s", error) if error else None)
        task = self.bot.loop.create_task(self._recognition_loop(voice_client.guild, sink))
        self.tasks[voice_client.guild.id] = task
        log.info("Voice command listener started in guild %s", voice_client.guild.id)

    async def _recognition_loop(self, guild, sink):
        while guild.voice_client and guild.voice_client.is_connected() and guild.voice_client.is_listening():
            await asyncio.sleep(0.35)
            for member, pcm in sink.take_ready():
                if member.id != self.bot.settings.owner_id:
                    continue  # owner-only voice commands prevent other members controlling the bot
                self.bot.loop.create_task(self._transcribe_and_execute(guild, member, pcm))

    async def _transcribe(self, pcm):
        from google.genai import types
        if self.gemini is None:
            from google.genai import Client
            self.gemini = Client(api_key=self.bot.settings.gemini_api_key)
        wav_bytes = io.BytesIO()
        with wave.open(wav_bytes, "wb") as wav:
            wav.setnchannels(2); wav.setsampwidth(2); wav.setframerate(48000); wav.writeframes(pcm)
        audio_part = types.Part.from_bytes(data=wav_bytes.getvalue(), mime_type="audio/wav")
        response = await asyncio.to_thread(
            self.gemini.models.generate_content,
            model=self.bot.settings.gemini_model,
            contents=["Transcribe the spoken command exactly. The speaker may use Telugu, Telugu written in Telugu script, or English. Return only the words spoken; do not answer the command.", audio_part],
        )
        return (response.text or "").strip()

    async def _transcribe_and_execute(self, guild, member, pcm):
        try:
            text = await self._transcribe(pcm)
            if not text:
                return
            log.info("Voice command from owner: %s", text)
            await self.execute_command(guild, member, text)
        except Exception:
            log.exception("Voice transcription/command failed")
            await self._say_status(guild, "మీ మాటలను అర్థం చేసుకోలేకపోయాను. మళ్లీ చెప్పండి.")

    async def _say_status(self, guild, message):
        vc = guild.voice_client
        if vc and vc.channel:
            # Status feedback is posted in a text channel associated with the VC, if available.
            for channel in guild.text_channels:
                if channel.permissions_for(guild.me).send_messages:
                    try:
                        await channel.send(f"🎙️ {message}")
                    except discord.HTTPException:
                        pass
                    break

    async def execute_command(self, guild, member, spoken):
        text = " ".join(spoken.lower().strip().split())
        music = self.bot.get_cog("MusicPlayer")
        vc = guild.voice_client
        leave_words = ("leave vc", "leave voice", "disconnect", "leave the channel", "వెళ్లిపో", "వెళ్ళిపో", "బయటకు వెళ్ళు", "బయటకు వెళ్లిపో", "వాయిస్ నుంచి వెళ్ళిపో", "వాయిస్ ఛానల్ నుంచి వెళ్ళిపో", "వాయిస్ నుండి బయటకు")
        pause_words = ("pause", "పాజ్", "పాట ఆపు")
        resume_words = ("resume", "play again", "రెస్యూమ్", "మళ్ళీ ప్లే")
        skip_words = ("skip", "next", "నెక్స్ట్", "తర్వాతి పాట", "తదుపరి పాట")
        stop_words = ("stop", "ఆపు", "మ్యూజిక్ ఆపు")
        if any(w in text for w in leave_words):
            if vc:
                if vc.is_playing() or vc.is_paused(): vc.stop()
                if vc.is_listening(): vc.stop_listening()
                await vc.disconnect(force=True)
            self.tasks.pop(guild.id, None); self.sinks.pop(guild.id, None)
            return
        if not vc or not vc.is_connected():
            return
        if any(w in text for w in pause_words):
            if vc.is_playing(): vc.pause()
            return
        if any(w in text for w in resume_words):
            if vc.is_paused(): vc.resume()
            return
        if any(w in text for w in skip_words):
            if vc.is_playing() or vc.is_paused(): vc.stop()
            return
        if any(w in text for w in stop_words):
            if music:
                music.queues[guild.id].clear(); music.now_playing.pop(guild.id, None)
            if vc.is_playing() or vc.is_paused(): vc.stop()
            return
        # Natural-language play intent: remove common command prefixes and search the remaining title.
        prefixes = ("play ", "ప్లే ", "పాట ప్లే చేయి ", "పాట ప్లే చెయ్యి ", "పాట వేయి ", "వేయి ", "ప్లే చెయ్యి ", "ప్లే చేయి ", "పాటలు ప్లే చేయి ")
        query = text
        for prefix in prefixes:
            if query.startswith(prefix):
                query = query[len(prefix):].strip(); break
        else:
            # Natural phrasing such as “ఈ పాట ప్లే చేయి <title>” or “ప్లే చేయమంటా <title>”.
            for marker in ("ప్లే చేయమంటా", "ప్లే చేయి", "ప్లే చెయ్యి", "పాట వేయి", "play"):
                if marker in query:
                    query = query.split(marker, 1)[1].strip(" ,.!?")
                    break
        query = query.removeprefix("పాట ").strip()
        if query and music and len(query) >= 2:
            await music.voice_play(guild, query)

    @commands.Cog.listener()
    async def on_voice_state_update(self, member, before, after):
        if member.id != self.bot.settings.owner_id or not after.channel:
            return
        guild = member.guild
        vc = guild.voice_client
        if vc and vc.is_connected() and isinstance(vc, voice_recv.VoiceRecvClient if voice_recv else ()):
            self.start_listening(vc)

    def cog_unload(self):
        for task in self.tasks.values():
            task.cancel()


async def setup(bot):
    await bot.add_cog(VoiceAssistant(bot))
