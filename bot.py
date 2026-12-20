
import asyncio
import os
import re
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
# DISCORD SETUP
# ==============================

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents
)

client = Client(api_key=GEMINI_API_KEY)

is_afk = False

# Your Discord username
OWNER_USERNAME = "viper061140"

CREATOR_NAME = "Hanuma Chaitanya Yadav"


# ==============================
# OWNER VERIFICATION
# ==============================

def is_owner(user):

    return (
        user.name.lower() == OWNER_USERNAME.lower()
    )


# ==============================
# CREATOR QUESTIONS
# ==============================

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
    print(f"Logged in as {bot.user}")
    print("Hanu Bot is ready!")
    print(f"Creator: {CREATOR_NAME}")
    print("Gemini AI connected!")
    print("--------------------------------")


# ==============================
# MESSAGE HANDLER
# ==============================

@bot.event
async def on_message(message):

    global is_afk

    if message.author.bot:
        return

    content = message.content.strip()

    print(f"MESSAGE RECEIVED: {content}")

    # ==============================
    # CHECK BOT MENTION
    # ==============================

    if bot.user not in message.mentions:

        # Owner AFK notification
        if is_afk:

            owner_mentioned = any(
                member.name.lower() == OWNER_USERNAME.lower()
                for member in message.mentions
            )

            if owner_mentioned:

                await message.channel.send(
                    "Sir busy ga unaru 😴 Please wait!"
                )

        await bot.process_commands(message)
        return

    # ==============================
    # REMOVE BOT MENTION
    # ==============================

    question = re.sub(
        rf"<@!?{bot.user.id}>",
        "",
        content
    ).strip()

    question = re.sub(r"\s+", " ", question)

    question_lower = question.lower().strip()

    print(f"QUESTION: {question}")


    # ==============================
    # AFK ON
    # ==============================

    if question_lower in ["afk", "afk on"]:

        if not is_owner(message.author):

            await message.channel.send(
                "Only my creator can change AFK mode. 👑"
            )

            return

        if is_afk:

            await message.channel.send(
                "Hanu Bot is already in AFK mode. 😴"
            )

            return

        is_afk = True

        await message.channel.send(
            "Hanu Bot AFK mode activated. 😴"
        )

        print("AFK ON")

        return


    # ==============================
    # AFK OFF
    # ==============================

    if question_lower in ["afk off", "afk_off"]:

        if not is_owner(message.author):

            await message.channel.send(
                "Only my creator can change AFK mode. 👑"
            )

            return

        if not is_afk:

            await message.channel.send(
                "Hanu Bot is not in AFK mode."
            )

            return

        is_afk = False

        await message.channel.send(
            "Hanu Bot AFK mode deactivated. "
            "Welcome back! 👑"
        )

        print("AFK OFF")

        return


    # ==============================
    # IGNORE QUESTIONS WHILE AFK
    # ==============================

    if is_afk:
        return


    # ==============================
    # CREATOR IDENTITY
    # ==============================

    if is_creator_question(question):

        await message.channel.send(
            "I was created and developed by "
            "**Hanuma Chaitanya Yadav.** 👑❤️\n\n"
            "I am Hanu Bot, powered by Google Gemini AI. 🤖"
        )

        return


    # ==============================
    # EMPTY QUESTION
    # ==============================

    if not question:

        await message.channel.send(
            "Hello! Ask me anything. 🤖"
        )

        return


    # ==============================
    # GEMINI AI
    # ==============================

    try:

        async with message.channel.typing():

            response = await asyncio.to_thread(
                client.models.generate_content,

                model=GEMINI_MODEL,

                contents=f"""
You are Hanu Bot, a Discord AI assistant.

Your creator is Hanuma Chaitanya Yadav.
Google Gemini provides your AI technology.

Answer the user's question naturally and accurately.

USER QUESTION:
{question}
"""
            )

        answer = response.text

        if not answer:

            await message.channel.send(
                "Gemini returned an empty response."
            )

            return

        # Discord message length limit

        for i in range(0, len(answer), 1900):

            await message.channel.send(
                answer[i:i + 1900]
            )


    except Exception as e:

        print("GEMINI ERROR:", repr(e))

        await message.channel.send(
            "Sorry! Gemini is having a problem. "
            "Please try again later."
        )


# ==============================
# RENDER SERVER
# ==============================

async def handle(request):

    return web.Response(
        text="Hanu Bot is running!"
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

    print(f"Web server running on port {port}")


# ==============================
# START BOT
# ==============================

async def main():

    print("Starting Hanu Bot...")

    await run_server()

    try:

        await bot.start(DISCORD_TOKEN)

    finally:

        await bot.close()


if __name__ == "__main__":

    asyncio.run(main())
    
