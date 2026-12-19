import asyncio
import os
import discord
from discord.ext import commands
import google.generativeai as genai
from aiohttp import web

# కాన్ఫిగరేషన్
intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix='!', intents=intents)

# AFK స్టేటస్
is_afk = False

# Gemini సెటప్
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

genai.configure(api_key=GEMINI_API_KEY)
model = genai.GenerativeModel('gemini-1.5-flash')

@bot.event
async def on_ready():
    print(f'Logged in as {bot.user}')

@bot.command()
async def afk(ctx):
    global is_afk
    is_afk = True
    await ctx.send("AFK mode activated.")

@bot.command(name="afk off")
async def afk_off(ctx):
    global is_afk
    is_afk = False
    await ctx.send("AFK mode deactivated.")

@bot.event
async def on_message(message):
    if message.author == bot.user:
        return

    global is_afk
    if is_afk and "@viper" in message.content.lower():
        await message.channel.send("Sir busy ga unaru")
        return

    await bot.process_commands(message)

# Webhooks కోసం (Render ప్లాట్‌ఫారమ్ కోసం తప్పనిసరి)
@bot.event
async def handle(request):
        return web.Response(text="Bot is running")

async def run_server():
    app = web.Application()
    app.add_routes([web.get('/', handle)])
    runner = web.AppRunner(app)
    await runner.setup()
    _site = web.TCPSite(runner, '0.0.0.0', int(os.environ.get('PORT', 10000)))
    await _site.start()

# Bot స్టార్ట్
@bot.event
async def on_startup():
    # Render వెబ్హుక్ సర్వర్ మొదలుపెట్టు
    import asyncio
    asyncio.create_task(run_server())

bot.run(os.environ["DISCORD_TOKEN"])
