import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    discord_token: str
    gemini_api_key: str
    gemini_model: str
    owner_id: int
    dashboard_password: str
    dashboard_secret: str
    port: int
    cookie_secure: bool


def load_settings() -> Settings:
    # Render and other hosts provide environment variables directly.
    return Settings(
        discord_token=os.getenv("DISCORD_TOKEN", "").strip(),
        gemini_api_key=os.getenv("GEMINI_API_KEY", "").strip(),
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash").strip(),
        owner_id=int(os.getenv("OWNER_ID", "0")),
        dashboard_password=os.getenv("DASHBOARD_PASSWORD", ""),
        dashboard_secret=os.getenv("DASHBOARD_SECRET", ""),
        port=int(os.getenv("PORT", "10000")),
        cookie_secure=os.getenv("COOKIE_SECURE", "true").lower() in {"1", "true", "yes", "on"},
    )


def validate_settings(settings: Settings) -> None:
    required = {
        "DISCORD_TOKEN": settings.discord_token,
        "GEMINI_API_KEY": settings.gemini_api_key,
        "OWNER_ID": settings.owner_id,
        "DASHBOARD_PASSWORD": settings.dashboard_password,
        "DASHBOARD_SECRET": settings.dashboard_secret,
    }
    missing = [name for name, value in required.items() if not value]
    if missing:
        raise RuntimeError("Missing required environment variables: " + ", ".join(missing))
    if len(settings.dashboard_secret) < 32:
        raise RuntimeError("DASHBOARD_SECRET must be at least 32 characters.")
