import asyncio
import logging

import discord
from discord import app_commands
from discord.ext import commands

log = logging.getLogger(__name__)


class HanuSlashCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="ping", description="Check whether Hanu Bot is responding.")
    async def ping(self, interaction: discord.Interaction):
        await interaction.response.send_message(
            f"Pong! Hanu Bot is online. Latency: {round(self.bot.latency * 1000)} ms",
            ephemeral=True,
        )

    @app_commands.command(name="afk", description="Turn Hanu Bot AFK mode on or off (owner only).")
    @app_commands.describe(enabled="Turn AFK mode on or off")
    async def afk(self, interaction: discord.Interaction, enabled: bool):
        if interaction.user.id != self.bot.settings.owner_id:
            await interaction.response.send_message(
                "Only the bot owner can change AFK mode.", ephemeral=True
            )
            return
        self.bot.is_afk = enabled
        state = "activated 😴" if enabled else "deactivated 👑"
        await interaction.response.send_message(
            f"Hanu Bot AFK mode {state}.", ephemeral=True
        )

    @app_commands.command(name="ask", description="Ask Hanu Bot a question using Gemini AI.")
    @app_commands.describe(question="Your question for Hanu Bot")
    async def ask(self, interaction: discord.Interaction, question: str):
        await interaction.response.defer(thinking=True)
        try:
            from google.genai import Client
            client = Client(api_key=self.bot.settings.gemini_api_key)
            response = await asyncio.to_thread(
                client.models.generate_content,
                model=self.bot.settings.gemini_model,
                contents=(
                    "You are Hanu Bot, a helpful Discord assistant. "
                    "Answer naturally and accurately.\n" + question
                ),
            )
            answer = response.text or "Gemini returned an empty response."
            await interaction.followup.send(answer[:1900])
        except Exception:
            log.exception("Slash /ask failed")
            await interaction.followup.send(
                "Sorry, the AI request failed. Check GEMINI_API_KEY and Render logs.",
                ephemeral=True,
            )

    @app_commands.command(name="vc-join", description="Make Hanu Bot join your current voice channel.")
    async def vc_join(self, interaction: discord.Interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            await interaction.response.send_message(
                "Use this command inside a server.", ephemeral=True
            )
            return
        voice_state = interaction.user.voice
        if not voice_state or not voice_state.channel:
            await interaction.response.send_message(
                "Join a voice channel first, then run /vc-join.", ephemeral=True
            )
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            voice_client = interaction.guild.voice_client
            try:
                from discord.ext import voice_recv
            except ImportError as exc:
                raise RuntimeError("Voice receive dependency is missing. Install requirements.txt.") from exc
            if voice_client and voice_client.is_connected():
                if not isinstance(voice_client, voice_recv.VoiceRecvClient):
                    await voice_client.disconnect(force=True)
                    await voice_state.channel.connect(cls=voice_recv.VoiceRecvClient, timeout=25, reconnect=True)
                elif voice_client.channel != voice_state.channel:
                    await voice_client.move_to(voice_state.channel)
            else:
                await voice_state.channel.connect(cls=voice_recv.VoiceRecvClient, timeout=25, reconnect=True)
            voice_cog = self.bot.get_cog("VoiceAssistant")
            if voice_cog:
                voice_cog.start_listening(interaction.guild.voice_client)
            await interaction.followup.send(
                f"Joined **{voice_state.channel.name}**. 🎙️ Voice commands are listening for the bot owner."
            )
        except discord.Forbidden:
            await interaction.followup.send(
                "I need the Connect and Speak permissions in that voice channel.",
                ephemeral=True,
            )
        except Exception as exc:
            log.exception("Voice join failed")
            await interaction.followup.send(
                f"Could not join voice. Check PyNaCl/voice dependencies and Render logs. ({type(exc).__name__})",
                ephemeral=True,
            )

    @app_commands.command(name="vc-leave", description="Make Hanu Bot leave its current voice channel.")
    async def vc_leave(self, interaction: discord.Interaction):
        if not interaction.guild:
            await interaction.response.send_message(
                "Use this command inside a server.", ephemeral=True
            )
            return
        voice_client = interaction.guild.voice_client
        if not voice_client or not voice_client.is_connected():
            await interaction.response.send_message(
                "I am not connected to a voice channel.", ephemeral=True
            )
            return
        if voice_client.is_listening():
            voice_client.stop_listening()
        await voice_client.disconnect(force=True)
        await interaction.response.send_message("Left the voice channel.")

async def setup(bot):
    await bot.add_cog(HanuSlashCommands(bot))
