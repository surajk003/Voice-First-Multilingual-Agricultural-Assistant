"""Live data tools: mandi prices and weather. Return structured, time-stamped data; never indexed in the vector
store. Mock/fixture mode works offline (clearly flagged is_mock). Real: data.gov.in (Agmarknet) and Open-Meteo."""
from __future__ import annotations

import json
import os
import time
from collections import deque
from collections.abc import Callable
from datetime import date, datetime
from pathlib import Path
from typing import Any

import httpx

from agri_assistant.types import PriceTool, ToolResult, WeatherTool

FIXTURES = Path(__file__).resolve().parents[2] / "data" / "fixtures"
# Public coordinates for a few places; extend via config/DB for production.
COORDS = {"pune": (18.52, 73.86), "nagpur": (21.15, 79.09), "nashik": (20.0, 73.79), "lasalgaon": (20.14, 74.24)}


class TTLCache:
    """In-process TTL cache. (Swap for Redis in production via REDIS_URL; same get/set interface.)"""

    def __init__(self, ttl: float = 900, clock: Callable[[], float] = time.monotonic):
        self.ttl, self.clock = ttl, clock
        self._d: dict[str, tuple[float, Any]] = {}

    def get(self, key: str) -> Any:
        hit = self._d.get(key)
        if hit and self.clock() - hit[0] < self.ttl:
            return hit[1]
        return None

    def set(self, key: str, value: Any) -> None:
        self._d[key] = (self.clock(), value)


class RateLimiter:
    def __init__(self, max_calls: int, per_seconds: float, clock: Callable[[], float] = time.monotonic):
        self.max, self.per, self.clock = max_calls, per_seconds, clock
        self._calls: deque[float] = deque()

    def allow(self) -> bool:
        now = self.clock()
        while self._calls and now - self._calls[0] > self.per:
            self._calls.popleft()
        if len(self._calls) >= self.max:
            return False
        self._calls.append(now)
        return True


class MockPriceTool:
    def __init__(self) -> None:
        self._rows = json.loads((FIXTURES / "mandi_prices.json").read_text(encoding="utf-8"))["rows"]

    def get_price(self, commodity: str, market: str | None, state: str | None) -> ToolResult | None:
        rows = [r for r in self._rows if r["commodity"].lower() == commodity.lower()]
        if market:
            exact = [r for r in rows if r["market"].lower() == market.lower()]
            rows = exact or []
        if not rows:
            return None
        r = rows[0]
        return ToolResult("mandi_price", {**r}, date.today().isoformat(), "MOCK fixture (not real Agmarknet data)", True)


class DataGovPriceTool:  # pragma: no cover - needs DATAGOV_API_KEY + network
    RESOURCE = "9ef84268-d588-465a-a308-a864a43d0070"  # Agmarknet daily prices (verify before use)

    def __init__(self, cache: TTLCache | None = None, limiter: RateLimiter | None = None) -> None:
        self.key = os.environ["DATAGOV_API_KEY"]
        self.cache, self.limiter = cache or TTLCache(3600), limiter or RateLimiter(30, 60)

    def get_price(self, commodity: str, market: str | None, state: str | None) -> ToolResult | None:
        ck = f"price:{commodity}:{market}:{state}"
        if (hit := self.cache.get(ck)) is not None:
            return hit  # type: ignore[no-any-return]
        if not self.limiter.allow():
            return None
        params: dict[str, Any] = {"api-key": self.key, "format": "json", "limit": 100, "filters[commodity]": commodity.title()}
        if market:
            params["filters[market]"] = market.title()
        if state:
            params["filters[state]"] = state.title()
        r = httpx.get(f"https://api.data.gov.in/resource/{self.RESOURCE}", params=params, timeout=15)
        r.raise_for_status()
        recs = r.json().get("records", [])
        if not recs:
            return None
        rec = max(recs, key=lambda x: datetime.strptime(x["arrival_date"], "%d/%m/%Y"))
        res = ToolResult("mandi_price", {
            "commodity": rec["commodity"], "market": rec["market"], "state": rec["state"],
            "min": rec["min_price"], "max": rec["max_price"], "modal": rec["modal_price"],
        }, datetime.strptime(rec["arrival_date"], "%d/%m/%Y").date().isoformat(), "Agmarknet via data.gov.in")
        self.cache.set(ck, res)
        return res


class MockWeatherTool:
    def __init__(self) -> None:
        self._rows = json.loads((FIXTURES / "weather.json").read_text(encoding="utf-8"))["rows"]

    def get_weather(self, location: str) -> ToolResult | None:
        for r in self._rows:
            if r["location"].lower() == location.lower():
                return ToolResult("weather", {**r}, date.today().isoformat(), "MOCK fixture (not a real forecast)", True)
        return None


class OpenMeteoWeatherTool:  # pragma: no cover - needs network
    def __init__(self, cache: TTLCache | None = None, limiter: RateLimiter | None = None) -> None:
        self.cache, self.limiter = cache or TTLCache(1800), limiter or RateLimiter(60, 60)

    def get_weather(self, location: str) -> ToolResult | None:
        coords = COORDS.get(location.lower())
        if not coords:
            return None
        if (hit := self.cache.get(f"wx:{location}")) is not None:
            return hit  # type: ignore[no-any-return]
        if not self.limiter.allow():
            return None
        r = httpx.get("https://api.open-meteo.com/v1/forecast", timeout=15, params={
            "latitude": coords[0], "longitude": coords[1], "timezone": "auto", "forecast_days": 1,
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_sum"})
        r.raise_for_status()
        d = r.json()["daily"]
        res = ToolResult("weather", {"location": location.title(), "tmax": d["temperature_2m_max"][0],
                                     "tmin": d["temperature_2m_min"][0], "rain_mm": d["precipitation_sum"][0]},
                         d["time"][0], "Open-Meteo forecast")
        self.cache.set(f"wx:{location}", res)
        return res


def make_price_tool(kind: str) -> PriceTool:
    return MockPriceTool() if kind == "mock" else DataGovPriceTool()


def make_weather_tool(kind: str) -> WeatherTool:
    return MockWeatherTool() if kind == "mock" else OpenMeteoWeatherTool()
