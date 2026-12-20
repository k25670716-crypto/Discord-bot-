import asyncio
import os
import discord
from discord.ext import commands
from google.genai import Client
import aiohttp
from aiohttp import web

# కాన్ఫిగరేషన్
intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix='!', intents=intents)

# AFK స్టేటస్
is_afk = False

# Gemini సెటప్
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

client = Client(api_key=GEMINI_API_KEY)


@bot.event
async def on_ready():
    print(f'Logged in as {bot.user}')

@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
        if bot.user.mentioned_in(message):

        await message.channel.send(f'{message.author.mention} నేనున్నాను, చెప్పండి.')
        
    await bot.process_commands(message)
    
@bot.command()
async def afk(ctx):
    global is_afk
    is_afk = True
    await ctx.send("AFK mode activated.")


@bot.command(name="afk_off")
async def afk_off(ctx):
    global is_afk
    is_afk = False
    await ctx.send("AFK mode deactivated.")


@bot.command()
async def ask(ctx, *, question):
    response = await client.models.generate_content(
        model='gemini-1.5-flash', contents=question
    )

    await ctx.send(response.text)


@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
    print("message received")
    global is_afk
    if is_afk and any(
        m.name == 'viper061140' for m in message.mentions
    ):
        await message.channel.send("Sir busy ga unaru")
        return

    if bot.user in message.mentions:
        try:
            response = await client.models.generate_content(
                model='gemini-1.5-flash', contents=message.clean_content
            )
            await message.channel.send(response.text)
        except Exception as e:
            print(f"Error calling Gemini: {e}")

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
    site = web.TCPSite(
        runner, '0.0.0.0', int(os.environ.get("PORT", 10000))
    )
    await site.start()


# Bot స్టార్ట్
async def main():
    await run_server()
    async with bot:
        await bot.start(os.environ["DISCORD_TOKEN"])


if __name__ == "__main__":
    asyncio.run(main())
