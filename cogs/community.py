import discord
from discord import app_commands
from discord.ext import commands


class CommunityManagement(commands.Cog):
    """Working welcome configuration and basic moderation utilities."""
    def __init__(self, bot):
        self.bot = bot
        self.welcome_channels = {}

    @app_commands.command(name="welcome-set", description="Set the welcome channel for this server")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def welcome_set(self, interaction: discord.Interaction, channel: discord.TextChannel):
        self.welcome_channels[interaction.guild_id] = channel.id
        await interaction.response.send_message(f"Welcome messages will be sent to {channel.mention}.", ephemeral=True)

    @commands.Cog.listener()
    async def on_member_join(self, member):
        channel_id = self.welcome_channels.get(member.guild.id)
        channel = member.guild.get_channel(channel_id) if channel_id else None
        if channel:
            await channel.send(f"Welcome {member.mention} to **{member.guild.name}**! 🎉")

    @app_commands.command(name="announce", description="Send an announcement to a channel")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def announce(self, interaction: discord.Interaction, channel: discord.TextChannel, message: str):
        await channel.send(f"📢 **Announcement**\n{message}")
        await interaction.response.send_message(f"Announcement sent to {channel.mention}.", ephemeral=True)

    @app_commands.command(name="clear", description="Delete up to 100 recent messages")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def clear(self, interaction: discord.Interaction, amount: app_commands.Range[int, 1, 100]):
        await interaction.response.defer(ephemeral=True)
        deleted = await interaction.channel.purge(limit=amount)
        await interaction.followup.send(f"Deleted {len(deleted)} messages.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(CommunityManagement(bot))
