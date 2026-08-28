from __future__ import annotations

import json
import logging
import re
import asyncio
from dataclasses import dataclass
from datetime import datetime
from typing import Any
from urllib.parse import urljoin, urlparse

import aiohttp
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


DATETIME_PATTERN = re.compile(r"(20\d{2}-\d{2}-\d{2})[ T](\d{2}:\d{2})")
DATE_PATTERN = re.compile(r"20\d{2}-\d{2}-\d{2}")
TIME_PATTERN = re.compile(r"\b([01]\d|2[0-3]):([0-5]\d)\b")


@dataclass(frozen=True, order=True)
class Slot:
    key: str
    date: str
    time: str


class GenshinCafeMonitor:
    def __init__(self, booking_url: str, timeout_seconds: int):
        self.booking_url = booking_url
        self.timeout = aiohttp.ClientTimeout(total=timeout_seconds)

    async def get_available_slots(self) -> set[Slot] | None:
        try:
            async with aiohttp.ClientSession(timeout=self.timeout) as session:
                page_html = await self._fetch_text(session, self.booking_url)

                api_urls = self._discover_api_urls(page_html)
                if api_urls:
                    logger.info("Discovered %d possible API endpoints", len(api_urls))

                api_slots = await self._collect_slots_from_api(session, api_urls)
                if api_slots:
                    return api_slots

                html_slots = self._extract_slots_from_html(page_html)
                return html_slots
        except (aiohttp.ClientError, asyncio.TimeoutError) as error:
            logger.error("Failed to fetch booking data: %s", error)
            return None
        except Exception as error:
            logger.exception("Unexpected monitor error: %s", error)
            return None

    async def _fetch_text(self, session: aiohttp.ClientSession, url: str) -> str:
        async with session.get(url, headers={"User-Agent": "Mozilla/5.0"}) as response:
            response.raise_for_status()
            return await response.text()

    async def _collect_slots_from_api(
        self,
        session: aiohttp.ClientSession,
        api_urls: list[str],
    ) -> set[Slot]:
        collected: set[Slot] = set()

        for api_url in api_urls[:3]:
            try:
                async with session.get(
                    api_url,
                    headers={"Referer": self.booking_url, "User-Agent": "Mozilla/5.0"},
                ) as response:
                    if response.status >= 400:
                        continue

                    content_type = response.headers.get("Content-Type", "")
                    text = await response.text()
                    payload: Any

                    if "json" in content_type.lower():
                        payload = json.loads(text)
                    else:
                        payload = self._try_load_json(text)

                    if payload is None:
                        continue

                    collected.update(self._extract_slots_from_json(payload))
            except (aiohttp.ClientError, asyncio.TimeoutError, json.JSONDecodeError):
                continue

        return collected

    def _discover_api_urls(self, html: str) -> list[str]:
        soup = BeautifulSoup(html, "html.parser")
        candidates: set[str] = set()

        for script in soup.find_all("script", src=True):
            src = script.get("src", "").strip()
            if src and "api" in src.lower():
                candidates.add(urljoin(self.booking_url, src))

        inline_js = "\n".join(script.get_text(" ", strip=True) for script in soup.find_all("script"))

        url_pattern = re.compile(r"https?://[^\s'\"<>]+|/[a-zA-Z0-9_./?-]+")
        for match in url_pattern.findall(inline_js):
            if any(token in match.lower() for token in ("api", "slot", "book", "time", "calendar")):
                candidates.add(urljoin(self.booking_url, match))

        filtered = [
            candidate
            for candidate in candidates
            if urlparse(candidate).scheme in {"http", "https"}
            and urlparse(candidate).netloc
        ]

        return sorted(filtered)

    def _extract_slots_from_html(self, html: str) -> set[Slot]:
        slots: set[Slot] = set()

        for date_part, time_part in DATETIME_PATTERN.findall(html):
            slots.add(Slot(key=f"{date_part} {time_part}", date=date_part, time=time_part))

        return slots

    def _extract_slots_from_json(self, payload: Any) -> set[Slot]:
        slots: set[Slot] = set()

        def walk(value: Any) -> None:
            if isinstance(value, dict):
                slot = self._slot_from_dict(value)
                if slot is not None:
                    slots.add(slot)
                for nested in value.values():
                    walk(nested)
            elif isinstance(value, list):
                for nested in value:
                    walk(nested)
            elif isinstance(value, str):
                slot = self._slot_from_text(value)
                if slot is not None:
                    slots.add(slot)

        walk(payload)
        return slots

    def _slot_from_dict(self, data: dict[str, Any]) -> Slot | None:
        availability_keys = (
            "available",
            "is_available",
            "isAvailable",
            "free",
            "is_free",
            "bookable",
            "can_book",
            "has_places",
            "in_stock",
        )
        is_available = any(bool(data.get(key)) for key in availability_keys if key in data)
        if not is_available:
            return None

        if "date" in data and "time" in data:
            slot = self._build_slot(str(data["date"]), str(data["time"]))
            if slot:
                return slot

        for key in ("datetime", "date_time", "start", "start_at", "starts_at", "slot"):
            if key in data:
                slot = self._slot_from_text(str(data[key]))
                if slot:
                    return slot

        return None

    def _slot_from_text(self, text: str) -> Slot | None:
        match = DATETIME_PATTERN.search(text)
        if match:
            return self._build_slot(match.group(1), match.group(2))

        date_match = DATE_PATTERN.search(text)
        time_match = TIME_PATTERN.search(text)
        if date_match and time_match:
            return self._build_slot(date_match.group(0), f"{time_match.group(1)}:{time_match.group(2)}")

        return None

    def _build_slot(self, date_raw: str, time_raw: str) -> Slot | None:
        normalized = self._normalize_datetime(date_raw, time_raw)
        if not normalized:
            return None
        return Slot(key=normalized, date=normalized.split(" ")[0], time=normalized.split(" ")[1])

    @staticmethod
    def _normalize_datetime(date_raw: str, time_raw: str) -> str | None:
        date_raw = date_raw.strip()
        time_raw = time_raw.strip()[:5]

        for fmt in ("%Y-%m-%d %H:%M", "%d.%m.%Y %H:%M", "%d/%m/%Y %H:%M"):
            try:
                dt = datetime.strptime(f"{date_raw} {time_raw}", fmt)
                return dt.strftime("%Y-%m-%d %H:%M")
            except ValueError:
                continue
        return None

    @staticmethod
    def _try_load_json(text: str) -> Any | None:
        text = text.strip()
        if not text:
            return None

        if text.startswith("{") or text.startswith("["):
            return json.loads(text)

        return None


def calculate_new_slots(previous_slot_keys: set[str], current_slots: set[Slot]) -> set[Slot]:
    return {slot for slot in current_slots if slot.key not in previous_slot_keys}
