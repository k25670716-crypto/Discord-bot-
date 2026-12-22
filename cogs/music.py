from discord.ext import commands


class MusicPlayer(commands.Cog):
    """Telugu music feature scaffold.

    Playback is intentionally not enabled in this migration. A production
    player needs an audio backend, source/provider integration, queue lifecycle,
    voice permissions, and deployment-level FFmpeg/audio support.
    """
    def __init__(self, bot):
        self.bot = bot


async def setup(bot):
    await bot.add_cog(MusicPlayer(bot))
