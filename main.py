import asyncio
import logging

from config import load_settings, validate_settings
from bot.client import HanuBot
from dashboard.app import DashboardServer

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
log = logging.getLogger("hanubot")
logging.getLogger("discord.voice_state").setLevel(logging.DEBUG)


async def main() -> None:
    settings = load_settings()
    validate_settings(settings)

    bot = HanuBot(settings)
    dashboard = DashboardServer(bot, settings)

    await dashboard.start()
    try:
        log.info("Starting HanuBot Ultimate...")
        await bot.start(settings.discord_token)
    finally:
        await dashboard.stop()
        if not bot.is_closed():
            await bot.close()

import discord
import importlib.metadata as metadata

print("VOICE DEBUG: Discord version:", discord.__version__, flush=True)

for package in ("PyNaCl", "davey"):
    try:
        print("VOICE DEBUG:", package, metadata.version(package), flush=True)
    except metadata.PackageNotFoundError:
        print("VOICE DEBUG:", package, "NOT INSTALLED", flush=True)

print("VOICE DEBUG: Opus loaded:", discord.opus.is_loaded(), flush=True)


if __name__ == "__main__":
    asyncio.run(main())
