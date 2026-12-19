import asyncio
import os
import discord
from discord.ext import commands
from aiohttp import web

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix='!', intents=intents)

is_afk = False

@bot.event
async def on_ready():
    print(f'Logged in as {bot.user}')

@bot.command()
async def afk(ctx):
    global is_afk
    is_afk = True
    await ctx.send("AFK mode activated.")

@bot.event
async def on_message(message):
    if message.author == bot.user:
        return

    global is_afk
    if is_afk and bot.user.mentioned_in(message):
        await message.channel.send("Sir busy ga unaru")

    await bot.process_commands(message)

async def handle(request):
    return web.Response(text="Bot is running")

async def run_server():
    app = web.Application()
    app.add_routes([web.get('/', handle)])
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', int(os.environ.get('PORT', 8080)))
    await site.start()

async def main():
    await asyncio.gather(
        run_server(),
        bot.start(os.environ['DISCORD_TOKEN'])
    )

if __name__ == '__main__':
    asyncio.run(main())
