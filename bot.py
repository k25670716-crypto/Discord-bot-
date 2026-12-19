import discord

intents = (
    discord.Intents.default()
)
intents.message_content = True

bot = discord.Client(
    intents=intents
)


@bot.event
async def on_message(message):
  if message.author == bot.user:
    return

  if bot.user in message.mentions:
    await message.channel.send(
        "నేను ప్రస్తుతం అందుబాటులో లేను (AFK)."
        " తర్వాత రిప్లై ఇస్తాను."
    )


bot.run("MTU4MzczNDQ4MjgzNjY2MDI0NA.GihffV.bYmZI8punGPTLK_uSOAXxrR2H5bzekQyOC4G4E")
