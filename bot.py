
import asyncio
import os
import re
import time
import hmac
import hashlib
import secrets
import discord

from discord.ext import commands
from google.genai import Client
from aiohttp import web


# ==========================================
# HANUBOT ULTIMATE - CONFIGURATION
# ==========================================

DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

OWNER_ID = int(os.getenv("OWNER_ID", "0"))

DASHBOARD_PASSWORD = os.getenv("DASHBOARD_PASSWORD")
DASHBOARD_SECRET = os.getenv("DASHBOARD_SECRET")

if not DISCORD_TOKEN:
    raise ValueError("DISCORD_TOKEN is missing!")

if not GEMINI_API_KEY:
    raise ValueError("GEMINI_API_KEY is missing!")

if not OWNER_ID:
    raise ValueError("OWNER_ID is missing!")

if not DASHBOARD_PASSWORD:
    raise ValueError("DASHBOARD_PASSWORD is missing!")

if not DASHBOARD_SECRET:
    raise ValueError("DASHBOARD_SECRET is missing!")


CREATOR_NAME = "Hanuma Chaitanya Yadav"

COOKIE_NAME = "hanu_dashboard_session"
SESSION_DURATION = 60 * 60 * 12

is_afk = False
dashboard_started = False

client = Client(api_key=GEMINI_API_KEY)


# ==========================================
# DISCORD BOT SETUP
# ==========================================

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(
    command_prefix="!",
    intents=intents
)


def is_owner(user):
    return user.id == OWNER_ID


# ==========================================
# CREATOR QUESTIONS
# ==========================================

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


# ==========================================
# SECURE DASHBOARD SESSION
# ==========================================

def create_session():
    expiry = int(time.time()) + SESSION_DURATION

    payload = f"{OWNER_ID}:{expiry}"

    signature = hmac.new(
        DASHBOARD_SECRET.encode(),
        payload.encode(),
        hashlib.sha256
    ).hexdigest()

    return f"{expiry}.{signature}"


def verify_session(request):
    token = request.cookies.get(COOKIE_NAME)

    if not token:
        return False

    try:
        expiry_text, signature = token.split(".", 1)

        expiry = int(expiry_text)

        if expiry < int(time.time()):
            return False

        payload = f"{OWNER_ID}:{expiry}"

        expected = hmac.new(
            DASHBOARD_SECRET.encode(),
            payload.encode(),
            hashlib.sha256
        ).hexdigest()

        return hmac.compare_digest(
            signature,
            expected
        )

    except (ValueError, TypeError):
        return False


def authenticated(handler):

    async def wrapper(request):

        if not verify_session(request):
            return web.json_response(
                {"error": "Unauthorized"},
                status=401
            )

        return await handler(request)

    return wrapper


# ==========================================
# DASHBOARD HTML
# ==========================================

LOGIN_HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HanuBot Login</title>
<style>
*{box-sizing:border-box}
body{
margin:0;
background:#090b13;
color:white;
font-family:Arial,sans-serif;
display:flex;
align-items:center;
justify-content:center;
min-height:100vh;
padding:20px
}
.card{
background:#151827;
border:1px solid #34324d;
border-radius:20px;
padding:30px;
width:100%;
max-width:380px;
text-align:center
}
h1{color:#b99aff}
input{
width:100%;
padding:15px;
border-radius:10px;
border:1px solid #45405e;
background:#0c1020;
color:white;
margin:15px 0
}
button{
width:100%;
padding:15px;
background:#8055ed;
border:0;
border-radius:10px;
color:white;
font-weight:bold;
cursor:pointer
}
#error{color:#ff7272}
</style>
</head>
<body>
<div class="card">
<h1>HANUBOT</h1>
<p>Ultimate Dashboard</p>
<form method="POST" action="/login">
<input type="password" name="password"
placeholder="Dashboard Password" required>
<button type="submit">Secure Login</button>
</form>
<p id="error"></p>
</div>
</body>
</html>
"""


DASHBOARD_HTML = """
<!DOCTYPE html>
<html>
<head>
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HanuBot Ultimate Dashboard</title>

<style>
*{box-sizing:border-box}

body{
margin:0;
background:#090b13;
color:#f5f5ff;
font-family:Arial,sans-serif;
}

header{
background:#141727;
padding:20px;
border-bottom:1px solid #292d44;
display:flex;
justify-content:space-between;
align-items:center;
}

.logo{
font-size:22px;
font-weight:bold;
color:#b99aff;
}

.container{
max-width:1100px;
margin:auto;
padding:22px;
}

.subtitle{color:#a3a5b8}

.grid{
display:grid;
grid-template-columns:repeat(auto-fit,minmax(220px,1fr));
gap:16px;
margin-top:25px;
}

.card{
background:#151a2b;
border:1px solid #30344e;
border-radius:16px;
padding:22px;
}

.card h3{
margin-top:0;
color:#b99aff;
}

.value{
font-size:25px;
font-weight:bold;
margin:15px 0;
}

.online{color:#45e69a}
.offline{color:#ff6868}

button{
padding:12px 18px;
border:0;
border-radius:9px;
background:#8055ed;
color:white;
font-weight:bold;
cursor:pointer;
margin:5px 3px 5px 0;
}

button.red{background:#d34d62}
button.green{background:#178d68}

button:disabled{opacity:.5}

.status{
color:#b9bacb;
font-size:14px;
}

#message{
margin-top:18px;
color:#8ee8bd;
}

footer{
text-align:center;
padding:30px;
color:#777d98;
}

@media(max-width:500px){
header{padding:15px}
.container{padding:14px}
.card{padding:18px}
}
</style>
</head>

<body>

<header>
<div class="logo">HANUBOT ULTIMATE</div>
<form method="POST" action="/logout">
<button class="red" type="submit">Logout</button>
</form>
</header>

<div class="container">

<h2>Welcome, Owner 👑</h2>
<p class="subtitle">
Your Discord Bot Control Center
</p>

<div class="grid">

<div class="card">
<h3>Bot Status</h3>
<div class="value online" id="bot">Checking...</div>
<p class="status" id="botname">Loading...</p>
</div>

<div class="card">
<h3>Discord Servers</h3>
<div class="value" id="servers">0</div>
<p class="status">Connected servers</p>
</div>

<div class="card">
<h3>Total Members</h3>
<div class="value" id="members">0</div>
<p class="status">Approximate total</p>
</div>

<div class="card">
<h3>Gemini AI</h3>
<div class="value online" id="gemini">Configured</div>
<p class="status">API key configured</p>
</div>

<div class="card">
<h3>AFK Control</h3>
<div class="value" id="afk">OFF</div>
<button class="green" onclick="setAFK(true)">AFK ON</button>
<button class="red" onclick="setAFK(false)">AFK OFF</button>
</div>

<div class="card">
<h3>Security Center</h3>
<div class="value">Coming Soon</div>
<p class="status">Anti-Raid / Anti-Nuke modules</p>
</div>

<div class="card">
<h3>Music Center</h3>
<div class="value">Coming Soon</div>
<p class="status">Music module not installed</p>
</div>

<div class="card">
<h3>Welcome System</h3>
<div class="value">Coming Soon</div>
<p class="status">Welcome module not installed</p>
</div>

</div>

<p id="message"></p>

</div>

<footer>
HanuBot Ultimate · Created by Hanuma Chaitanya Yadav
</footer>

<script>

async function loadDashboard(){

try{

const response = await fetch("/api/status");

if(!response.ok){
throw new Error("Session expired");
}

const data = await response.json();

document.getElementById("bot").textContent =
data.online ? "ONLINE" : "OFFLINE";

document.getElementById("botname").textContent =
data.bot_name || "Not connected";

document.getElementById("servers").textContent =
data.servers;

document.getElementById("members").textContent =
data.members.toLocaleString();

document.getElementById("afk").textContent =
data.afk ? "ON" : "OFF";

}catch(error){

document.getElementById("message").textContent =
"Unable to connect. Please login again.";

}

}

async function setAFK(enabled){

const response = await fetch("/api/afk",{
method:"POST",
headers:{"Content-Type":"application/json"},
body:JSON.stringify({enabled:enabled})
});

if(response.ok){

const data = await response.json();

document.getElementById("afk").textContent =
data.afk ? "ON" : "OFF";

document.getElementById("message").textContent =
"AFK setting updated successfully.";

}else{

document.getElementById("message").textContent =
"Unable to update AFK setting.";

}

}

loadDashboard();

setInterval(loadDashboard,15000);

</script>

</body>
</html>
"""


# ==========================================
# DASHBOARD ROUTES
# ==========================================

async def home(request):

    if not verify_session(request):
        raise web.HTTPFound("/login")

    return web.Response(
        text=DASHBOARD_HTML,
        content_type="text/html"
    )


async def login_page(request):

    if verify_session(request):
        raise web.HTTPFound("/")

    return web.Response(
        text=LOGIN_HTML,
        content_type="text/html"
    )


async def login(request):

    data = await request.post()

    password = data.get("password", "")

    if not hmac.compare_digest(
        password,
        DASHBOARD_PASSWORD
    ):
        return web.Response(
            text=LOGIN_HTML.replace(
                '<p id="error"></p>',
                '<p id="error">Incorrect password!</p>'
            ),
            content_type="text/html",
            status=401
        )

    response = web.HTTPFound("/")

    response.set_cookie(
        COOKIE_NAME,
        create_session(),
        max_age=SESSION_DURATION,
        httponly=True,
        secure=True,
        samesite="Strict",
        path="/"
    )

    raise response


async def logout(request):

    response = web.HTTPFound("/login")

    response.del_cookie(
        COOKIE_NAME,
        path="/"
    )

    raise response


@authenticated
async def api_status(request):

    guilds = list(bot.guilds)

    total_members = sum(
        guild.member_count or 0
        for guild in guilds
    )

    return web.json_response({

        "online": bot.is_ready(),

        "bot_name": (
            str(bot.user)
            if bot.user else None
        ),

        "servers": len(guilds),

        "members": total_members,

        "afk": is_afk,

        "gemini_configured": bool(GEMINI_API_KEY)

    })


@authenticated
async def api_afk(request):

    global is_afk

    if not bot.is_ready():
        return web.json_response(
            {"error": "Bot is not ready"},
            status=503
        )

    try:

        data = await request.json()

        enabled = data.get("enabled")

        if not isinstance(enabled, bool):
            raise ValueError("Invalid AFK value")

        is_afk = enabled

        return web.json_response({
            "success": True,
            "afk": is_afk
        })

    except (ValueError, TypeError):
        return web.json_response(
            {"error": "Invalid request"},
            status=400
        )


# ==========================================
# WEB SERVER
# ==========================================

async def run_server():

    app = web.Application()

    app.router.add_get("/", home)

    app.router.add_get("/login", login_page)

    app.router.add_post("/login", login)

    app.router.add_post("/logout", logout)

    app.router.add_get(
        "/api/status",
        api_status
    )

    app.router.add_post(
        "/api/afk",
        api_afk
    )

    runner = web.AppRunner(app)

    await runner.setup()

    port = int(
        os.environ.get("PORT", "10000")
    )

    site = web.TCPSite(
        runner,
        "0.0.0.0",
        port
    )

    await site.start()

    print("HanuBot Dashboard server started!")
    print(f"Port: {port}")


# ==========================================
# BOT READY
# ==========================================

@bot.event
async def on_ready():

    print("--------------------------------")
    print(f"Logged in as {bot.user}")
    print("Hanu Bot is ready!")
    print(f"Creator: {CREATOR_NAME}")
    print("Gemini AI connected!")
    print("--------------------------------")


# ==========================================
# MESSAGE HANDLER
# ==========================================

@bot.event
async def on_message(message):

    global is_afk

    if message.author.bot:
        return

    content = message.content.strip()

    if bot.user not in message.mentions:

        if is_afk:

            owner_mentioned = any(
                member.id == OWNER_ID
                for member in message.mentions
            )

            if owner_mentioned:

                await message.channel.send(
                    "Sir busy ga unaru 😴 Please wait!"
                )

        await bot.process_commands(message)
        return

    question = re.sub(
        rf"<@!?{bot.user.id}>",
        "",
        content
    ).strip()

    question = re.sub(
        r"\s+",
        " ",
        question
    )

    question_lower = question.lower().strip()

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

        return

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

        return

    if is_afk:
        return

    if is_creator_question(question):

        await message.channel.send(
            "I was created and developed by "
            "**Hanuma Chaitanya Yadav.** 👑❤️\n\n"
            "I am Hanu Bot, powered by Google Gemini AI. 🤖"
        )

        return

    if not question:

        await message.channel.send(
            "Hello! Ask me anything. 🤖"
        )

        return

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


# ==========================================
# START HANUBOT
# ==========================================

async def main():

    print("Starting HanuBot Ultimate...")

    await run_server()

    try:

        await bot.start(DISCORD_TOKEN)

    finally:

        await bot.close()


if __name__ == "__main__":

    asyncio.run(main())
    
