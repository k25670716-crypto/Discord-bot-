
import asyncio
import io
import logging
import math
import struct

import discord
from discord import app_commands
from discord.ext import commands

log = logging.getLogger(__name__)


class AudioTest(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(
        name="audiotest",
        description="Test direct Discord voice audio output"
    )
    async def audiotest(self, interaction: discord.Interaction):

        await interaction.response.defer(ephemeral=True, thinking=True)

        try:
            member = interaction.user

            if not isinstance(member, discord.Member):
                await interaction.followup.send(
                    "ఈ కమాండ్ Server లో మాత్రమే ఉపయోగించాలి.",
                    ephemeral=True
                )
                return

            if not member.voice or not member.voice.channel:
                await interaction.followup.send(
                    "ముందుగా Voice Channel లోకి రండి.",
                    ephemeral=True
                )
                return

            vc = await self.bot.voice_manager.connect(member)

            if not vc or not vc.is_connected():
                await interaction.followup.send(
                    "Voice connection విఫలమైంది.",
                    ephemeral=True
                )
                return

            if vc.is_playing() or vc.is_paused():
                await interaction.followup.send(
                    "ఇప్పటికే Audio ప్లే అవుతోంది. ముందుగా పాటను Stop చేసి మళ్లీ ప్రయత్నించండి.",
                    ephemeral=True
                )
                return

            # Generate 440 Hz stereo PCM audio.
            sample_rate = 48000
            duration = 2.5
            frequency = 440
            amplitude = 5000

            pcm = bytearray()

            for i in range(int(sample_rate * duration)):
                sample = int(
                    amplitude * math.sin(
                        2 * math.pi * frequency * i / sample_rate
                    )
                )
                pcm.extend(struct.pack("<hh", sample, sample))

            source = discord.PCMAudio(io.BytesIO(bytes(pcm)))

            loop = asyncio.get_running_loop()
            finished = asyncio.Event()
            playback_error = {"error": None}

            def after(error):
                playback_error["error"] = error
                loop.call_soon_threadsafe(finished.set)

            log.info(
                "Audio test starting: guild=%s channel=%s connected=%s",
                interaction.guild_id,
                vc.channel.id,
                vc.is_connected()
            )

            vc.play(source, after=after)

            await asyncio.wait_for(finished.wait(), timeout=10)

            if playback_error["error"]:
                raise playback_error["error"]

            log.info(
                "Audio test completed: guild=%s connected=%s",
                interaction.guild_id,
                vc.is_connected()
            )

            await interaction.followup.send(
                "Test Tone పంపడం పూర్తయింది.\n\n"
                "మీకు మరియు ఇతర సభ్యులకు శబ్దం వినిపించిందా? "
                "అది నాకు చెప్పండి.\n\n"
                "గమనిక: ఈ సందేశం Audio Source పూర్తయిందని మాత్రమే నిర్ధారిస్తుంది; "
                "అందరికీ శబ్దం వినిపించిందని కాదు.",
                ephemeral=True
            )

        except asyncio.TimeoutError:
            log.error("Audio test timed out")

            await interaction.followup.send(
                "Audio Test Timeout అయింది. Render Logs పరిశీలించాలి.",
                ephemeral=True
            )

        except Exception:
            log.exception("Audio test failed")

            await interaction.followup.send(
                "Audio Test విఫలమైంది. Render Logsలో ERROR చూడండి.",
                ephemeral=True
            )


async def setup(bot):
    await bot.add_cog(AudioTest(bot))
