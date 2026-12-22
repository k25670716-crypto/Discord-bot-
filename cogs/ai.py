import asyncio
import logging
import re

from discord.ext import commands
from google.genai import Client

log = logging.getLogger(__name__)

CREATOR_QUESTIONS = (
    "who created you", "who created hanu bot", "who is your creator",
    "who developed you", "who developed hanu bot", "who made you",
    "who made hanu bot", "who is your owner", "who owns you",
    "who is your developer", "who is your founder", "who built you",
    "who built hanu bot",
)


class AIChat(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.gemini = Client(api_key=bot.settings.gemini_api_key)

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or not self.bot.user:
            return
        if self.bot.user not in message.mentions:
            return
        if self.bot.is_afk:
            return

        question = re.sub(rf"<@!?{self.bot.user.id}>", "", message.content).strip()
        question = re.sub(r"\s+", " ", question)
        if not question:
            await message.channel.send("Hello! Ask me anything. 🤖")
            return

        if question.lower() in CREATOR_QUESTIONS:
            await message.channel.send(
                "I was created and developed by **Hanuma Chaitanya Yadav.** 👑❤️\n\n"
                "I am Hanu Bot, powered by Google Gemini AI. 🤖"
            )
            return

        try:
            async with message.channel.typing():
                response = await asyncio.to_thread(
                    self.gemini.models.generate_content,
                    model=self.bot.settings.gemini_model,
                    contents=(
                        "You are Hanu Bot, a Discord AI assistant. "
                        "Your creator is Hanuma Chaitanya Yadav. "
                        "Google Gemini provides your AI technology. "
                        "Answer the user's question naturally and accurately.\n"
                        f"USER QUESTION:\n{question}"
                    ),
                )
            answer = response.text
            if not answer:
                await message.channel.send("Gemini returned an empty response.")
                return
            for start in range(0, len(answer), 1900):
                await message.channel.send(answer[start:start + 1900])
        except Exception:
            log.exception("Gemini request failed")
            await message.channel.send(
                "Sorry! Gemini is having a problem. Please try again later."
            )


async def setup(bot):
    await bot.add_cog(AIChat(bot))
