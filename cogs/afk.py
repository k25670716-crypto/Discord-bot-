import discord
from discord.ext import commands


class AFK(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not self.bot.user:
            return

        # Preserve the original mention-based AFK controls: @HanuBot afk / afk off.
        if self.bot.user in message.mentions:
            question = message.content
            question = question.replace(f"<@{self.bot.user.id}>", "")
            question = question.replace(f"<@!{self.bot.user.id}>", "")
            question = " ".join(question.lower().split())
            if question in {"afk", "afk on"}:
                if message.author.id != self.bot.settings.owner_id:
                    await message.channel.send("Only my creator can change AFK mode. 👑")
                elif self.bot.is_afk:
                    await message.channel.send("Hanu Bot is already in AFK mode. 😴")
                else:
                    self.bot.is_afk = True
                    await message.channel.send("Hanu Bot AFK mode activated. 😴")
                return
            if question in {"afk off", "afk_off"}:
                if message.author.id != self.bot.settings.owner_id:
                    await message.channel.send("Only my creator can change AFK mode. 👑")
                elif not self.bot.is_afk:
                    await message.channel.send("Hanu Bot is not in AFK mode.")
                else:
                    self.bot.is_afk = False
                    await message.channel.send("Hanu Bot AFK mode deactivated. Welcome back! 👑")
                return

        if self.bot.is_afk and any(member.id == self.bot.settings.owner_id for member in message.mentions):
            await message.channel.send("Sir busy ga unaru 😴 Please wait!")

    @commands.command(name="afk")
    async def afk_command(self, ctx: commands.Context, state: str = "on"):
        if ctx.author.id != self.bot.settings.owner_id:
            await ctx.reply("Only my creator can change AFK mode. 👑", mention_author=False)
            return
        enabled = state.lower() in {"on", "true", "1"}
        self.bot.is_afk = enabled
        await ctx.reply(
            "Hanu Bot AFK mode activated. 😴" if enabled
            else "Hanu Bot AFK mode deactivated. Welcome back! 👑",
            mention_author=False,
        )


async def setup(bot):
    await bot.add_cog(AFK(bot))
