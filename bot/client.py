import logging
import discord
from discord.ext import commands
from bot.voice_manager import VoiceManager

log = logging.getLogger(__name__)

class HanuBot(commands.Bot):
    def __init__(self, settings):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        super().__init__(command_prefix=["!", "."], intents=intents)
        self.settings = settings
        self.is_afk = False
        self.voice_manager = VoiceManager(self)
        self.voice_text_channels = {}

    async def setup_hook(self):
        # Security and AFK are preserved. Voice assistant and audio test are disabled.
        extensions = (
            "cogs.afk",
            "cogs.slash",
            "cogs.ai",
            "cogs.security",
            "cogs.music",
            "cogs.community",
            "cogs.games",
        )
        for ext in extensions:
            try:
                await self.load_extension(ext)
                log.info("Loaded extension: %s", ext)
            except Exception:
                log.exception("Could not load extension: %s", ext)

        try:
            synced = await self.tree.sync()
            log.info("Synced %s global slash commands", len(synced))
        except Exception:
            log.exception("Slash command sync failed")

    async def on_ready(self):
        log.info("Logged in as %s; HanuBot ready", self.user)
