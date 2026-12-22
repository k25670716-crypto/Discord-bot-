import discord
from discord import app_commands
from discord.ext import commands


class GamesAndEntertainment(commands.Cog):
    """Interactive polls and lightweight message-based leveling."""
    def __init__(self, bot):
        self.bot = bot
        self.xp = {}

    @app_commands.command(name="poll", description="Create a poll with two choices")
    async def poll(self, interaction: discord.Interaction, question: str, option_one: str, option_two: str):
        embed = discord.Embed(title="📊 " + question, color=discord.Color.blurple())
        embed.add_field(name="🇦", value=option_one, inline=True)
        embed.add_field(name="🇧", value=option_two, inline=True)
        embed.set_footer(text=f"Poll by {interaction.user.display_name}")
        await interaction.response.send_message(embed=embed)
        message = await interaction.original_response()
        await message.add_reaction("🇦")
        await message.add_reaction("🇧")

    @app_commands.command(name="rank", description="Show your message activity level")
    async def rank(self, interaction: discord.Interaction, member: discord.Member = None):
        target = member or interaction.user
        xp = self.xp.get((interaction.guild_id, target.id), 0)
        level = int((xp / 100) ** 0.5) if xp else 0
        await interaction.response.send_message(f"🏅 {target.display_name}: Level {level} · {xp} XP", ephemeral=True)

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.guild and not message.author.bot:
            key = (message.guild.id, message.author.id)
            self.xp[key] = self.xp.get(key, 0) + 5


async def setup(bot):
    await bot.add_cog(GamesAndEntertainment(bot))
