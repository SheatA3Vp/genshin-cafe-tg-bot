from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    bot_token: str
    booking_url: str
    check_interval: int
    request_timeout: int
    state_file: Path


DEFAULT_BOOKING_URL = "https://sayly.ru/genshincafe_moscow/sneznaia-nacinaetsia-s-kofe"


def load_settings() -> Settings:
    load_dotenv()

    bot_token = os.getenv("BOT_TOKEN", "").strip()
    if not bot_token:
        raise ValueError("BOT_TOKEN is not set. Fill it in .env")

    booking_url = os.getenv("BOOKING_URL", DEFAULT_BOOKING_URL).strip() or DEFAULT_BOOKING_URL
    check_interval = _read_int("CHECK_INTERVAL", 60)
    request_timeout = _read_int("REQUEST_TIMEOUT", 15)
    state_file = Path(os.getenv("STATE_FILE", "state.json")).expanduser().resolve()

    return Settings(
        bot_token=bot_token,
        booking_url=booking_url,
        check_interval=check_interval,
        request_timeout=request_timeout,
        state_file=state_file,
    )


def _read_int(name: str, default: int) -> int:
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    value = int(raw)
    if value <= 0:
        raise ValueError(f"{name} must be greater than 0")
    return value
