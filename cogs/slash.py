import asyncio
import logging
import discord
from discord import app_commands
from discord.ext import commands

log = logging.getLogger(__name__)

class HanuSlashCommands(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="ping", description="Check Hanu Bot")
    async def ping(self, interaction):
        await interaction.response.send_message(
            f"Pong! {round(self.bot.latency * 1000)} ms", ephemeral=True
        )

    @app_commands.command(name="afk", description="Toggle AFK mode (owner only)")
    async def afk(self, interaction, enabled: bool):
        if interaction.user.id != self.bot.settings.owner_id:
            return await interaction.response.send_message("Owner only.", ephemeral=True)
        self.bot.is_afk = enabled
        await interaction.response.send_message(
            f"AFK {'on' if enabled else 'off'}", ephemeral=True
        )

    @app_commands.command(name="ask", description="Ask Gemini text AI")
    async def ask(self, interaction, question: str):
        await interaction.response.defer(thinking=True)
        try:
            from google.genai import Client
            client = Client(api_key=self.bot.settings.gemini_api_key)
            result = await asyncio.to_thread(
                client.models.generate_content,
                model=self.bot.settings.gemini_model,
                contents=question,
            )
            await interaction.followup.send((result.text or "Empty response")[:1900])
        except Exception:
            log.exception("/ask failed")
            await interaction.followup.send(
                "Gemini request failed; check Render logs.", ephemeral=True
            )

    @app_commands.command(name="vc-join", description="Join your voice channel")
    async def vc_join(self, interaction):
        if not interaction.guild or not isinstance(interaction.user, discord.Member):
            return await interaction.response.send_message("Serverలో వాడండి.", ephemeral=True)
        if not interaction.user.voice or not interaction.user.voice.channel:
            return await interaction.response.send_message(
                "ముందుగా Voice Channelలోకి రండి.", ephemeral=True
            )
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            vc = await self.bot.voice_manager.connect(interaction.user)
            self.bot.voice_text_channels[interaction.guild.id] = interaction.channel_id
            await interaction.followup.send(
                f"✅ **{vc.channel.name}** Voice Channelలోకి వచ్చాను. పాట ప్లే చేయడానికి `/play` వాడండి."
            )
        except discord.Forbidden:
            await interaction.followup.send(
                "Botకు Connect, Speak permissions ఇవ్వండి.", ephemeral=True
            )
        except Exception as exc:
            log.exception("/vc-join failed")
            await interaction.followup.send(
                f"Join failed: `{type(exc).__name__}: {str(exc)[:220]}`", ephemeral=True
            )

    @app_commands.command(name="vc-leave", description="Leave voice channel")
    async def vc_leave(self, interaction):
        if not interaction.guild:
            return await interaction.response.send_message("Serverలో వాడండి.", ephemeral=True)
        try:
            left = await self.bot.voice_manager.disconnect(interaction.guild)
            await interaction.response.send_message(
                "👋 Voice నుంచి బయటకు వచ్చాను." if left else "నేను Voice Channelలో లేను."
            )
        except Exception:
            log.exception("/vc-leave failed")
            await interaction.response.send_message(
                "Leave విఫలమైంది; Render logs చూడండి.", ephemeral=True
            )

async def setup(bot):
    await bot.add_cog(HanuSlashCommands(bot))
