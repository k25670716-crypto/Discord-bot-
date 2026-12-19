import discord
from google import genai

client = genai.Client(api_key='YOUR_GEMINI_API_KEY')

intents = discord.Intents.default()
intents.message_content = True

bot = discord.Client(intents=intents)

@bot.event
async def on_ready():
    print(f'{bot.user} ఆన్‌లైన్‌లోకి వచ్చింది!')

@bot.event
async def on_message(message):
    if message.author == bot.user:
        return
    
    if message.content:
        response = client.models.generate_content(
            model='gemini-1.5-flash',
            contents=message.content
        )
        await message.channel.send(response.text)

bot.run('MTU4MzUzNjMyNzE1OTMyNDc1NQ.GHj8AH.rQFzChKlwxn3xnE-yQrJ05E2d91b8z_Vqw2I9U')
