intents = discord.Intents.default() intents.message_content = True

bot = discord.Client(intents=intents)

@bot.event

async def on_ready():

print(f'{bot.user} ఆన్లైన ్ క ి వచ్చింది!')

@bot.event

async def on_message(message):

if message.author == bot.user:

return

contents=message.content

if message.content:

)

response = client.models.generate_content( model='gemini-1.5-flash',

await message.channel.send(response.text) డిస్కార ్ డ ్ బాట ్ టోకెను ఇక్కడ ఇవ్వండి bot.run('MTU4MzUzNjMyNzE1OTMyNDc1NQ.GFxSJR.thSrKgO6Mac7mU1fWiHfXpQ4pt7LmPv7n2QjYE')
