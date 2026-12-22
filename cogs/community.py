from discord.ext import commands


class CommunityManagement(commands.Cog):
    """Scaffold for welcome messages, autoroles, tickets and moderation."""
    def __init__(self, bot):
        self.bot = bot


async def setup(bot):
    await bot.add_cog(CommunityManagement(bot))
