import hmac
import logging
from aiohttp import web

from dashboard.auth import DashboardAuth, COOKIE_NAME, SESSION_DURATION
from dashboard.pages import LOGIN_HTML, DASHBOARD_HTML

log = logging.getLogger(__name__)


class DashboardServer:
    def __init__(self, bot, settings):
        self.bot = bot
        self.settings = settings
        self.auth = DashboardAuth(settings)
        self.runner = None

    async def home(self, request):
        session = self.auth.verify_session(request)
        if not session:
            raise web.HTTPFound("/login")
        html = DASHBOARD_HTML.replace("__CSRF__", session["csrf"])
        return web.Response(text=html, content_type="text/html")

    async def login_page(self, request):
        if self.auth.verify_session(request):
            raise web.HTTPFound("/")
        return web.Response(text=LOGIN_HTML, content_type="text/html")

    async def login(self, request):
        if self.auth.rate_limited(request):
            raise web.HTTPTooManyRequests(text="Too many login attempts. Try again later.")
        data = await request.post()
        password = data.get("password", "")
        if not hmac.compare_digest(password, self.settings.dashboard_password):
            return web.Response(
                text=LOGIN_HTML.replace("</form>", "<p>Incorrect password.</p></form>"),
                content_type="text/html",
                status=401,
            )
        token, _csrf = self.auth.create_session()
        response = web.HTTPFound("/")
        response.set_cookie(
            COOKIE_NAME, token, max_age=SESSION_DURATION,
            httponly=True, secure=self.settings.cookie_secure,
            samesite="Strict", path="/",
        )
        raise response

    async def logout(self, request):
        session = self.auth.require_session(request)
        data = await request.post()
        supplied = data.get("csrf", "")
        if not hmac.compare_digest(supplied, session["csrf"]):
            raise web.HTTPForbidden(text="Invalid CSRF token")
        response = web.HTTPFound("/login")
        response.del_cookie(COOKIE_NAME, path="/")
        raise response

    async def api_status(self, request):
        self.auth.require_session(request)
        guilds = list(self.bot.guilds)
        total_members = sum(guild.member_count or 0 for guild in guilds)
        return web.json_response({
            "online": self.bot.is_ready(),
            "bot_name": str(self.bot.user) if self.bot.user else None,
            "servers": len(guilds),
            "members": total_members,
            "afk": self.bot.is_afk,
            "gemini_configured": bool(self.settings.gemini_api_key),
        })

    async def api_afk(self, request):
        session = self.auth.require_session(request)
        self.auth.require_csrf(request, session)
        if not self.bot.is_ready():
            return web.json_response({"error": "Bot is not ready"}, status=503)
        try:
            data = await request.json()
        except Exception:
            return web.json_response({"error": "Invalid JSON"}, status=400)
        enabled = data.get("enabled") if isinstance(data, dict) else None
        if not isinstance(enabled, bool):
            return web.json_response({"error": "Invalid request"}, status=400)
        self.bot.is_afk = enabled
        return web.json_response({"success": True, "afk": self.bot.is_afk})

    async def api_security_status(self, request):
        self.auth.require_session(request)
        settings = getattr(self.bot, "security_settings", {
            "anti_spam": False, "anti_raid": False, "anti_nuke": False
        })
        return web.json_response(settings)

    async def api_security(self, request):
        session = self.auth.require_session(request)
        self.auth.require_csrf(request, session)
        if not self.bot.is_ready():
            return web.json_response({"error": "Bot is not ready"}, status=503)
        try:
            data = await request.json()
        except Exception:
            return web.json_response({"error": "Invalid JSON"}, status=400)
        if not isinstance(data, dict):
            return web.json_response({"error": "Invalid request"}, status=400)
        allowed = {"anti_spam", "anti_raid", "anti_nuke"}
        if any(key not in allowed or not isinstance(value, bool) for key, value in data.items()):
            return web.json_response({"error": "Invalid security setting"}, status=400)
        settings = getattr(self.bot, "security_settings", None)
        if settings is None:
            return web.json_response({"error": "Security module is not loaded"}, status=503)
        settings.update(data)
        return web.json_response({"success": True, "security": settings})


    async def api_music(self, request):
        session = self.auth.require_session(request)
        self.auth.require_csrf(request, session)
        if not self.bot.is_ready():
            return web.json_response({"error": "Bot is not ready"}, status=503)
        try:
            data = await request.json()
        except Exception:
            return web.json_response({"error": "Invalid JSON"}, status=400)
        action = data.get("action") if isinstance(data, dict) else None
        guild = self.bot.guilds[0] if self.bot.guilds else None
        if not guild:
            return web.json_response({"error": "Bot is not connected to a server"}, status=409)
        music = self.bot.get_cog("MusicPlayer")
        if not music:
            return web.json_response({"error": "Music module is unavailable"}, status=503)
        vc = guild.voice_client
        try:
            if action == "play":
                query = str(data.get("query", "")).strip()
                if not query or len(query) > 300:
                    return web.json_response({"error": "Enter a song name (max 300 characters)"}, status=400)
                if not vc or not vc.is_connected():
                    return web.json_response({"error": "Join a voice channel with /vc-join first"}, status=409)
                track = await music.enqueue(guild, query, "Dashboard")
                return web.json_response({"success": True, "message": f"Queued: {track['title']}"})
            if action == "pause" and vc and vc.is_playing(): vc.pause()
            elif action == "resume" and vc and vc.is_paused(): vc.resume()
            elif action == "skip" and vc and (vc.is_playing() or vc.is_paused()): vc.stop()
            elif action == "stop":
                music.queues[guild.id].clear(); music.now_playing.pop(guild.id, None)
                if vc and (vc.is_playing() or vc.is_paused()): vc.stop()
            elif action not in {"pause", "resume", "skip", "stop"}:
                return web.json_response({"error": "Unknown music action"}, status=400)
            current = music.now_playing.get(guild.id)
            return web.json_response({"success": True, "current": current.get("title") if current else None, "queued": len(music.queues[guild.id])})
        except Exception as exc:
            log.exception("Dashboard music action failed")
            return web.json_response({"error": str(exc)[:250]}, status=500)

    async def start(self):
        app = web.Application(client_max_size=16 * 1024)
        app.router.add_get("/", self.home)
        app.router.add_get("/login", self.login_page)
        app.router.add_post("/login", self.login)
        app.router.add_post("/logout", self.logout)
        app.router.add_get("/api/status", self.api_status)
        app.router.add_post("/api/afk", self.api_afk)
        app.router.add_get("/api/security", self.api_security_status)
        app.router.add_post("/api/security", self.api_security)
        app.router.add_post("/api/music", self.api_music)
        self.runner = web.AppRunner(app)
        await self.runner.setup()
        site = web.TCPSite(self.runner, "0.0.0.0", self.settings.port)
        await site.start()
        log.info("Dashboard server started on port %s", self.settings.port)

    async def stop(self):
        if self.runner:
            await self.runner.cleanup()
            self.runner = None
