
import asyncio
import os
import discord

from discord.ext import commands
from google.genai import Client
from aiohttp import web


# ==============================
# CONFIGURATION
# ==============================

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")

GEMINI_MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.8-flash"
)

if not DISCORD_TOKEN:
    raise ValueError("DISCORD_TOKEN is missing!")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY is missing!")


# ==============================
# DISCORD BOT SETUP
# ==============================

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents
)

is_afk = False

# Gemini client
client = Client(api_key=GEMINI_API_KEY)


# ==============================
# BOT READY
# ==============================

@bot.event
async def on_ready():
    print("--------------------------------")
    print(f"Bot logged in: {bot.user}")
    print("Gemini AI is ready!")
    print("--------------------------------")


# ==============================
# GEMINI AI COMMAND
# ==============================

@bot.command(name="ask")
async def ask(ctx, *, question=None):

    print(f"ASK COMMAND CALLED: {question}")

    if not question:
        await ctx.send(
            "Please enter a question!\n"
            "Example: !ask What is Python?"
        )
        return

    try:
        async with ctx.typing():

            print("Sending question to Gemini...")

            response = await asyncio.to_thread(
                client.models.generate_content,
                model=GEMINI_MODEL,
                contents=question
            )

            answer = response.text

        if not answer:
            await ctx.send("Gemini returned an empty response.")
            print("Gemini returned no text.")
            return

        print("Gemini response received!")

        # Discord message limit
        for i in range(0, len(answer), 1900):
            await ctx.send(answer[i:i + 1900])

    except Exception as e:

        print("GEMINI ERROR:", repr(e))

        await ctx.send(
            "Sorry! Gemini is having a problem. "
            "Please try again later."
        )


# ==============================
# AFK SYSTEM
# ==============================

@bot.command(name="afk")
async def afk(ctx):

    global is_afk

    is_afk = True

    await ctx.send("AFK mode activated.")

    print("AFK mode activated")


@bot.command(name="afk_off")
async def afk_off(ctx):

    global is_afk

    is_afk = False

    await ctx.send("AFK mode deactivated.")

    print("AFK mode deactivated")


# ==============================
# MESSAGE EVENT
# ==============================

@bot.event
async def on_message(message):

    if message.author.bot:
        return

    print(
        f"MESSAGE RECEIVED: {message.content}"
    )

    global is_afk

    if is_afk and any(
        member.name == "viper061140"
        for member in message.mentions
    ):

        await message.channel.send(
            "Sir busy ga unaru"
        )

        return

    await bot.process_commands(message)


# ==============================
# RENDER WEB SERVER
# ==============================

async def handle(request):

    return web.Response(
        text="Hanu bot is running!"
    )


async def run_server():

    app = web.Application()

    app.router.add_get("/", handle)

    runner = web.AppRunner(app)

    await runner.setup()

    port = int(os.environ.get("PORT", 10000))

    site = web.TCPSite(
        runner,
        "0.0.0.0",
        port
    )

    await site.start()

    print(f"Web server running on port {port}")


# ==============================
# START BOT
# ==============================

async def main():

    print("Starting Hanu bot...")

    await run_server()

    try:
        await bot.start(DISCORD_TOKEN)

    finally:
        await bot.close()


if __name__ == "__main__":

    asyncio.run(main())
    
