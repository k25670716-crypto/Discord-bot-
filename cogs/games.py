from discord.ext import commands


class GamesAndEntertainment(commands.Cog):
    """Scaffold for games, giveaways, polls and leveling."""
    def __init__(self, bot):
        self.bot = bot


async def setup(bot):
    await bot.add_cog(GamesAndEntertainment(bot))
