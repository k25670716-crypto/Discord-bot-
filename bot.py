import asyncio
import os
import discord
from discord.ext import commands
from google import genai
from aiohttp import web

# Environment variables
DISCORD_TOKEN = os.environ.get('DISCORD_TOKEN')
GEMINI_KEY = os.environ.get('GEMINI_KEY')

# Gemini setup
client = genai.Client(api_key=GEMINI_KEY)

# Intents setup
intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix='!', intents=intents)

is_afk = False

# Webhooks setup for Render platform
async def handle(request):
    return web.Response(text='Bot is running!')

@bot.event
async def on_ready():
    print(f'Logged in as {bot.user.name}')

@bot.event
async def on_message(message):
    global is_afk
    
    if message.author == bot.user:
        return

    # Check for AFK
    if is_afk and any(m.name == 'viper0611' for m in message.mentions):
        await message.channel.send("Sir busy unnaru, taruvata message cheyandi.")
        return

    # Check if bot is mentioned
    if bot.user in message.mentions:
        try:
            response = await client.models.generate_content(
                model='gemini-1.5-flash',
                contents=message.clean_content
            )
            await message.channel.send(response.text)
        except Exception as e:
            print(f"Error calling Gemini: {e}")

    await bot.process_commands(message)

# Start web app for Render
async def run_app():
    app = web.Application()
    app.router.add_get('/', handle)
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', 10000)
    await site.start()

async def run_server():
    app = web.Application()
    app.add_routes([web.get('/', handle)])
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, '0.0.0.0', int(os.environ.get("PORT", 10000)))
    await site.start()


# Bot స్టార్ట్
async def main():
    await run_server()
    async with bot:
        await bot.start(os.environ["DISCORD_TOKEN"])

if __name__ == "__main__":
    asyncio.run(main())
