import logging
import discord
from discord.ext import commands

log = logging.getLogger(__name__)


class HanuBot(commands.Bot):
    def __init__(self, settings):
        intents = discord.Intents.default()
        intents.message_content = True
        intents.members = True
        super().__init__(command_prefix="!", intents=intents)
        self.settings = settings
        self.is_afk = False

    async def setup_hook(self) -> None:
        # Keep feature modules isolated. A failed optional extension is logged,
        # rather than preventing the entire bot from starting.
        extensions = (
            "cogs.afk",
            "cogs.slash",
            "cogs.ai",
            "cogs.security",
            "cogs.music",
            "cogs.voice_assistant",
            "cogs.community",
            "cogs.games",
        )
        for extension in extensions:
            try:
                await self.load_extension(extension)
                log.info("Loaded extension: %s", extension)
            except Exception:
                log.exception("Could not load extension: %s", extension)

        # Replace stale application commands from the previous platform with
        # the commands actually implemented by this Python bot.
        try:
            synced = await self.tree.sync()
            log.info("Synced %s global slash commands: %s",
                     len(synced), ", ".join(command.name for command in synced))
        except Exception:
            log.exception("Could not sync Discord slash commands")

    async def on_ready(self) -> None:
        log.info("--------------------------------")
        log.info("Logged in as %s", self.user)
        log.info("Hanu Bot is ready!")
        log.info("--------------------------------")
