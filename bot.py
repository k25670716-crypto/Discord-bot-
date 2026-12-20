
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
# BOT IDENTITY
# ==============================

CREATOR_NAME = "Hanuma Chaitanya Yadav"

CREATOR_QUESTIONS = [
    "who created you",
    "who created hanu bot",
    "who is your creator",
    "who developed you",
    "who developed hanu bot",
    "who made you",
    "who made hanu bot",
    "who is your owner",
    "who owns you",
    "who is your developer",
    "who is your founder",
    "who built you",
    "who built hanu bot"
]

def is_creator_question(question):

    text = question.lower().strip()

    return any(
        phrase in text
        for phrase in CREATOR_QUESTIONS
    )

# ==============================
# BOT READY
# ==============================

@bot.event
async def on_ready():

    print("--------------------------------")
    print(f"Bot logged in: {bot.user}")
    print("Hanu Bot is ready!")
    print(f"Creator: {CREATOR_NAME}")
    print("Gemini AI is connected!")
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

    # ==============================
    # CREATOR IDENTITY CHECK
    # ==============================

    if is_creator_question(question):

        await ctx.send(
            "I was created and developed by "
            "**Hanuma Chaitanya Yadav.** 👑❤️\n\n"
            "I am Hanu Bot, powered by Google Gemini AI. 🤖"
        )

        print("Creator question answered!")

        return

    # ==============================
    # NORMAL GEMINI AI ANSWERS
    # ==============================

    try:

        async with ctx.typing():

            print("Sending question to Gemini...")

            response = await asyncio.to_thread(
                client.models.generate_content,
                model=GEMINI_MODEL,
                contents=f"""
You are Hanu Bot, a Discord AI assistant.

Your creator and developer is Hanuma Chaitanya Yadav.

Google Gemini AI provides the AI technology
that powers your responses.

Never confuse the AI provider with the creator
of Hanu Bot.

Answer the user's question naturally and accurately.

USER QUESTION:
{question}
"""
            )

            answer = response.text

        if not answer:

            await ctx.send(
                "Gemini returned an empty response."
            )

            print("Gemini returned no text.")
            return

        print("Gemini response received!")

        # Discord message limit

        for i in range(0, len(answer), 1900):

            await ctx.send(
                answer[i:i + 1900]
            )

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

    await ctx.send(
        "AFK mode activated."
    )

    print("AFK mode activated")


@bot.command(name="afk_off")
async def afk_off(ctx):

    global is_afk

    is_afk = False

    await ctx.send(
        "AFK mode deactivated."
    )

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

    port = int(
        os.environ.get("PORT", 10000)
    )

    site = web.TCPSite(
        runner,
        "0.0.0.0",
        port
    )

    await site.start()

    print(
        f"Web server running on port {port}"
    )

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
    
