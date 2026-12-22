import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque

from aiohttp import web

COOKIE_NAME = "hanu_dashboard_session"
SESSION_DURATION = 60 * 60 * 12


class DashboardAuth:
    def __init__(self, settings):
        self.settings = settings
        self.login_attempts = defaultdict(deque)

    def _signature(self, expiry: int, csrf: str) -> str:
        payload = f"{self.settings.owner_id}:{expiry}:{csrf}"
        return hmac.new(
            self.settings.dashboard_secret.encode(),
            payload.encode(),
            hashlib.sha256,
        ).hexdigest()

    def create_session(self):
        expiry = int(time.time()) + SESSION_DURATION
        csrf = secrets.token_urlsafe(24)
        signature = self._signature(expiry, csrf)
        return f"{expiry}.{csrf}.{signature}", csrf

    def verify_session(self, request):
        token = request.cookies.get(COOKIE_NAME, "")
        try:
            expiry_text, csrf, signature = token.split(".", 2)
            expiry = int(expiry_text)
            if expiry < int(time.time()):
                return None
            expected = self._signature(expiry, csrf)
            if not hmac.compare_digest(signature, expected):
                return None
            return {"csrf": csrf, "expiry": expiry}
        except (ValueError, TypeError):
            return None

    def require_session(self, request):
        session = self.verify_session(request)
        if not session:
            raise web.HTTPUnauthorized(text="Unauthorized")
        return session

    def require_csrf(self, request, session):
        supplied = request.headers.get("X-CSRF-Token", "")
        if not supplied:
            raise web.HTTPForbidden(text="Missing CSRF token")
        if not hmac.compare_digest(supplied, session["csrf"]):
            raise web.HTTPForbidden(text="Invalid CSRF token")

    def rate_limited(self, request):
        ip = request.remote or "unknown"
        now = time.time()
        attempts = self.login_attempts[ip]
        while attempts and attempts[0] < now - 300:
            attempts.popleft()
        if len(attempts) >= 8:
            return True
        attempts.append(now)
        return False
