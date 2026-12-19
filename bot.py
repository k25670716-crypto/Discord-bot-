import os
import discord
from discord.ext import commands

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
        await message.channel.send("Sir is busy")

    await bot.process_commands(message)
    

bot run(os.environ['DISCORD_TOKEN'])
