# HSC Borsa Analiz - Data Feed Services
# BIST (TEFAS/KAP), Crypto (Binance/Bybit), Forex (TwelveData/AlphaVantage)
import asyncio
import hashlib
import json
import logging
import time
from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import AsyncGenerator, Dict, List, Optional, Any
from urllib.parse import urlencode

import aiohttp
import pandas as pd

from app.core.config import settings
from app.core.database import (
    get_session,
    MarketData,
    DataReliabilityRecord,
)

logger = logging.getLogger(__name__)

# Global lock for database writes to prevent concurrent session conflicts
_db_write_lock = asyncio.Lock()


@dataclass
class MarketTick:
    symbol: str
    source: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float = 0.0
    bid: Optional[float] = None
    ask: Optional[float] = None


class BaseDataFeed(ABC):
    """Abstract base class for data feeds."""

    def __init__(self, name: str, symbols: List[str], interval_sec: int):
        self.name = name
        self.symbols = symbols
        self.interval_sec = interval_sec
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._last_update: Dict[str, datetime] = {}
        self._update_counts: Dict[str, int] = defaultdict(int)
        self._delays: Dict[str, List[float]] = defaultdict(list)

    @abstractmethod
    async def fetch_symbol(self, symbol: str) -> Optional[MarketTick]:
        """Fetch latest tick for a symbol."""
        pass

    async def fetch_all(self) -> List[MarketTick]:
        """Fetch all symbols concurrently."""
        tasks = [self.fetch_symbol(s) for s in self.symbols]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        ticks = []
        for symbol, result in zip(self.symbols, results):
            if isinstance(result, MarketTick):
                ticks.append(result)
            elif isinstance(result, Exception):
                logger.error(f"{self.name} fetch error for {symbol}: {result}")
        return ticks

    async def store_ticks(self, ticks: List[MarketTick]) -> None:
        """Store ticks in database with lock to prevent concurrent session conflicts."""
        if not ticks:
            return
        async with _db_write_lock:
            async with get_session() as session:
                for tick in ticks:
                    record = MarketData(
                        symbol=tick.symbol,
                        source=self.name,
                        timestamp=tick.timestamp,
                        open=tick.open,
                        high=tick.high,
                        low=tick.low,
                        close=tick.close,
                        volume=tick.volume,
                        bid=tick.bid,
                        ask=tick.ask,
                    )
                    session.add(record)

                    # Track reliability
                    self._update_counts[tick.symbol] += 1
                    now = datetime.now(timezone.utc)
                    if tick.symbol in self._last_update:
                        delay = (now - self._last_update[tick.symbol]).total_seconds()
                        self._delays[tick.symbol].append(delay)
                        if len(self._delays[tick.symbol]) > 1000:
                            self._delays[tick.symbol] = self._delays[tick.symbol][-1000:]
                    self._last_update[tick.symbol] = now

                await session.commit()

    async def record_reliability(self) -> None:
        """Record data reliability metrics."""
        async with _db_write_lock:
            async with get_session() as session:
                for symbol in self.symbols:
                    delays = self._delays.get(symbol, [])
                    max_delay = max(delays) if delays else 0.0
                    expected = 3600 / self.interval_sec  # per hour
                    actual = self._update_counts.get(symbol, 0)
                    problems = sum(1 for d in delays if d > self.interval_sec * 2)

                    record = DataReliabilityRecord(
                        timeframe=f"{self.interval_sec}s",
                        symbol=symbol,
                        expected_updates=expected,
                        actual_updates=actual,
                        max_delay_sec=max_delay,
                        problems=problems,
                    )
                    session.add(record)
                await session.commit()

                # Reset counters for next hour
                self._update_counts.clear()

    async def run_loop(self) -> None:
        """Main feed loop."""
        self._running = True
        logger.info(f"Starting data feed: {self.name}")

        while self._running:
            start = time.time()
            try:
                ticks = await self.fetch_all()
                if ticks:
                    await self.store_ticks(ticks)
                    logger.debug(f"{self.name}: stored {len(ticks)} ticks")
            except Exception as e:
                logger.error(f"{self.name} loop error: {e}")

            elapsed = time.time() - start
            sleep_time = max(0, self.interval_sec - elapsed)
            await asyncio.sleep(sleep_time)

    def start(self) -> None:
        """Start the feed loop."""
        if not self._running:
            self._task = asyncio.create_task(self.run_loop())

    def stop(self) -> None:
        """Stop the feed loop."""
        self._running = False
        if self._task:
            self._task.cancel()

    async def close(self) -> None:
        """Close the aiohttp session if it was opened."""
        if getattr(self, "_session", None) is not None and not self._session.closed:
            await self._session.close()


class TEFASFeed(BaseDataFeed):
    """BIST data via TEFAS (Turkish fund prices as proxy)."""

    BASE_URL = "https://www.tefas.gov.tr/api/DB/BindHistoryInfo"
    FUND_MAPPING = {
        "THYAO": "TEFTHYAO",  # Example mapping - needs real fund codes
        "ASELS": "TEFASELS",
        "SISE": "TEFSISE",
        "EREGL": "TEFEREGL",
        "KCHOL": "TEFKCHOL",
        "AKBNK": "TEFAKBNK",
        "GARAN": "TEFGARAN",
        "YKBNK": "TEFYKBNK",
        "ISCTR": "TEFISCTR",
        "TOASO": "TEFTOASO",
    }

    def __init__(self, symbols: List[str], interval_sec: int = 60):
        super().__init__("tefas", symbols, interval_sec)
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=10),
                headers={"User-Agent": "HSC-Borsa-Analiz/1.0"},
            )
        return self._session

    async def _borsapy_fiyat(self, symbol: str) -> Optional[MarketTick]:
        """BIST hissesi için gerçek günlük kapanış (borsapy)."""
        import asyncio as _asyncio

        def _oku():
            import borsapy as bp

            h = bp.Ticker(symbol).history(period="5d", interval="1d")
            if h is None or getattr(h, "empty", True):
                return None
            son = h.iloc[-1]
            return MarketTick(
                symbol=symbol,
                source="borsapy",
                timestamp=datetime.now(timezone.utc),
                open=float(son["Open"]),
                high=float(son["High"]),
                low=float(son["Low"]),
                close=float(son["Close"]),
                volume=float(son.get("Volume", 0) or 0),
            )

        try:
            return await _asyncio.to_thread(_oku)
        except Exception:
            return None

    async def fetch_symbol(self, symbol: str) -> Optional[MarketTick]:
        # BIST hisseleri için gerçek kaynak (TEFAS fon eşlemesi uydurma kodlardı).
        hisse = await self._borsapy_fiyat(symbol)
        if hisse is not None:
            return hisse
        fund_code = self.FUND_MAPPING.get(symbol)
        if not fund_code:
            logger.warning(f"No TEFAS fund mapping for {symbol}")
            return None

        session = await self._get_session()
        try:
            now = datetime.now(timezone.utc)
            params = {
                "fontip": "YAT",
                "fongrup": "ALL",
                "fonkod": fund_code,
                "baslangic": (now - timedelta(days=1)).strftime("%d-%m-%Y"),
                "bitis": now.strftime("%d-%m-%Y"),
            }
            async with session.post(self.BASE_URL, data=params) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
                if not data or "data" not in data or not data["data"]:
                    return None

                latest = data["data"][-1]
                price = float(latest.get("FON_FIYAT", 0))
                if price == 0:
                    return None
                return MarketTick(
                    symbol=symbol,
                    source=self.name,
                    timestamp=datetime.now(timezone.utc),
                    open=price,
                    high=price,
                    low=price,
                    close=price,
                    volume=float(latest.get("FON_TOPLAM_DEGER", 0)),
                )
        except Exception as e:
            logger.error(f"TEFAS fetch error for {symbol}: {e}")
            return None


class BinanceFeed(BaseDataFeed):
    """Crypto data via Binance WebSocket + REST fallback."""

    WS_URL = "wss://stream.binance.com:9443/ws"
    REST_URL = "https://api.binance.com/api/v3/ticker/24hr"
    DEPTH_URL = "https://api.binance.com/api/v3/depth"

    def __init__(self, symbols: List[str], interval_sec: int = 15):
        super().__init__("binance", symbols, interval_sec)
        self._ws: Optional[aiohttp.ClientWebSocketResponse] = None
        self._session: Optional[aiohttp.ClientSession] = None
        self._ws_task: Optional[asyncio.Task] = None
        self._reconnect_task: Optional[asyncio.Task] = None
        self._ws_connected = False

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        return self._session

    async def fetch_symbol(self, symbol: str) -> Optional[MarketTick]:
        session = await self._get_session()
        try:
            # Get 24hr ticker
            async with session.get(f"{self.REST_URL}?symbol={symbol}") as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()

            # Get order book for bid/ask
            bid = ask = 0.0
            try:
                async with session.get(f"{self.DEPTH_URL}?symbol={symbol}&limit=5") as resp:
                    if resp.status == 200:
                        depth = await resp.json()
                        if depth.get("bids") and depth.get("asks"):
                            bid = float(depth["bids"][0][0])
                            ask = float(depth["asks"][0][0])
            except Exception:
                pass

            price = float(data.get("lastPrice", 0))
            if price == 0:
                return None
            return MarketTick(
                symbol=symbol,
                source=self.name,
                timestamp=datetime.now(timezone.utc),
                open=float(data.get("openPrice", 0)),
                high=float(data.get("highPrice", 0)),
                low=float(data.get("lowPrice", 0)),
                close=price,
                volume=float(data.get("volume", 0)),
                bid=bid,
                ask=ask,
            )
        except Exception as e:
            logger.error(f"Binance REST fetch error for {symbol}: {e}")
            return None

    async def _ws_loop(self) -> None:
        """WebSocket connection with auto-reconnect. Batches ticks to reduce DB load."""
        session = await self._get_session()
        streams = "/".join([f"{s.lower()}@ticker" for s in self.symbols])
        url = f"{self.WS_URL}/{streams}"

        # Batch buffer for ticks
        tick_buffer: List[MarketTick] = []
        last_flush = time.time()
        FLUSH_INTERVAL = 1.0  # flush every second
        MAX_BUFFER = 100  # max ticks before forced flush

        while self._running:
            try:
                self._ws = await session.ws_connect(url, heartbeat=30)
                self._ws_connected = True
                logger.info(f"Binance WS connected for {len(self.symbols)} symbols")

                async for msg in self._ws:
                    if not self._running:
                        break
                    if msg.type == aiohttp.WSMsgType.TEXT:
                        data = json.loads(msg.data)
                        if "s" in data and "c" in data:  # stream ticker
                            tick = MarketTick(
                                symbol=data["s"],
                                source=self.name,
                                timestamp=datetime.fromtimestamp(data["E"] / 1000, tz=timezone.utc),
                                open=float(data.get("o", 0)),
                                high=float(data.get("h", 0)),
                                low=float(data.get("l", 0)),
                                close=float(data["c"]),
                                volume=float(data.get("v", 0)),
                                bid=float(data.get("b", 0)),
                                ask=float(data.get("a", 0)),
                            )
                            tick_buffer.append(tick)

                            # Flush buffer if full or time elapsed
                            now = time.time()
                            if len(tick_buffer) >= MAX_BUFFER or now - last_flush >= FLUSH_INTERVAL:
                                if tick_buffer:
                                    await self.store_ticks(tick_buffer)
                                    tick_buffer.clear()
                                last_flush = now
                    elif msg.type in (aiohttp.WSMsgType.ERROR, aiohttp.WSMsgType.CLOSED):
                        break
            except Exception as e:
                logger.error(f"Binance WS error: {e}")
            finally:
                # Flush remaining buffer on disconnect
                if tick_buffer:
                    await self.store_ticks(tick_buffer)
                    tick_buffer.clear()
                self._ws_connected = False
                if self._ws:
                    try:
                        await self._ws.close()
                    except Exception:
                        pass
                if self._running:
                    logger.info("Binance WS reconnecting in 5 seconds...")
                    await asyncio.sleep(5)

    def start(self) -> None:
        super().start()
        if self._ws_task is None or self._ws_task.done():
            self._ws_task = asyncio.create_task(self._ws_loop())

    def stop(self) -> None:
        super().stop()
        if self._ws_task:
            self._ws_task.cancel()
        if self._reconnect_task:
            self._reconnect_task.cancel()


class TwelveDataFeed(BaseDataFeed):
    """Forex data via Twelve Data API."""

    BASE_URL = "https://api.twelvedata.com/price"
    QUOTE_URL = "https://api.twelvedata.com/quote"

    def __init__(
        self, symbols: List[str], interval_sec: int = 30, api_key: str = ""
    ):
        super().__init__("twelvedata", symbols, interval_sec)
        self.api_key = api_key
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        return self._session

    def _normalize_symbol(self, symbol: str) -> str:
        """Convert symbol format for TwelveData API (e.g., USDTRY -> USD/TRY)."""
        # Forex pairs: if 6 chars and ends with TRY/USD/EUR/GBP, insert slash
        if len(symbol) == 6:
            base = symbol[:3]
            quote = symbol[3:]
            if quote in ("TRY", "USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD"):
                return f"{base}/{quote}"
        return symbol

    async def fetch_symbol(self, symbol: str) -> Optional[MarketTick]:
        if not self.api_key:
            logger.warning("TwelveData API key not configured")
            return None

        # Normalize symbol for TwelveData API (e.g., USDTRY -> USD/TRY)
        api_symbol = self._normalize_symbol(symbol)

        session = await self._get_session()
        try:
            params = {"symbol": api_symbol, "apikey": self.api_key}
            async with session.get(self.QUOTE_URL, params=params) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()
                if data.get("status") == "error":
                    logger.error(f"TwelveData error for {api_symbol}: {data.get('message')}")
                    return None

                price = float(data.get("close", 0))
                if price == 0:
                    return None
                return MarketTick(
                    symbol=symbol,
                    source=self.name,
                    timestamp=datetime.now(timezone.utc),
                    open=float(data.get("open", price)),
                    high=float(data.get("high", price)),
                    low=float(data.get("low", price)),
                    close=price,
                    volume=float(data.get("volume", 0)),
                )
        except Exception as e:
            logger.error(f"TwelveData fetch error for {symbol}: {e}")
            return None


class AlphaVantageFeed(BaseDataFeed):
    """Forex/Crypto fallback via Alpha Vantage."""

    BASE_URL = "https://www.alphavantage.co/query"

    def __init__(
        self, symbols: List[str], interval_sec: int = 60, api_key: str = ""
    ):
        super().__init__("alphavantage", symbols, interval_sec)
        self.api_key = api_key
        self._session: Optional[aiohttp.ClientSession] = None

    async def _get_session(self) -> aiohttp.ClientSession:
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10))
        return self._session

    async def fetch_symbol(self, symbol: str) -> Optional[MarketTick]:
        if not self.api_key:
            logger.warning("Alpha Vantage API key not configured")
            return None

        # Determine function based on symbol
        if symbol.endswith("TRY") or symbol in ["USDTRY", "EURTRY", "GBPTRY", "EURUSD", "GBPUSD"]:
            function = "CURRENCY_EXCHANGE_RATE"
            from_sym, to_sym = symbol[:3], symbol[3:]
            params = {
                "function": function,
                "from_currency": from_sym,
                "to_currency": to_sym,
                "apikey": self.api_key,
            }
        else:
            function = "GLOBAL_QUOTE"
            params = {
                "function": function,
                "symbol": symbol,
                "apikey": self.api_key,
            }

        session = await self._get_session()
        try:
            async with session.get(self.BASE_URL, params=params) as resp:
                if resp.status != 200:
                    return None
                data = await resp.json()

            if function == "CURRENCY_EXCHANGE_RATE":
                rate_data = data.get("Realtime Currency Exchange Rate", {})
                price = float(rate_data.get("5. Exchange Rate", 0))
            else:
                quote = data.get("Global Quote", {})
                price = float(quote.get("05. price", 0))

            if price == 0:
                return None
            return MarketTick(
                symbol=symbol,
                source=self.name,
                timestamp=datetime.now(timezone.utc),
                open=price,
                high=price,
                low=price,
                close=price,
                volume=0.0,
            )
        except Exception as e:
            logger.error(f"Alpha Vantage fetch error for {symbol}: {e}")
            return None


class DataFeedManager:
    """Manages all data feeds."""

    def __init__(self):
        self.feeds: List[BaseDataFeed] = []
        self._reliability_task: Optional[asyncio.Task] = None

    def add_feed(self, feed: BaseDataFeed) -> None:
        self.feeds.append(feed)

    def create_feeds_from_config(self) -> None:
        """Create feeds based on config.yaml."""
        ds = settings.data_sources

        # BIST/TEFAS
        bist_config = ds.get("bist")
        if bist_config and bist_config.enabled:
            self.add_feed(
                TEFASFeed(
                    symbols=bist_config.symbols,
                    interval_sec=bist_config.update_interval_sec,
                )
            )

        # Crypto/Binance
        crypto_config = ds.get("crypto")
        if crypto_config and crypto_config.enabled:
            self.add_feed(
                BinanceFeed(
                    symbols=crypto_config.symbols,
                    interval_sec=crypto_config.update_interval_sec,
                )
            )

        # Forex - try TwelveData first, fallback to AlphaVantage
        forex_config = ds.get("forex")
        if forex_config and forex_config.enabled:
            api_key_12d = getattr(settings, 'TWELVE_DATA_API_KEY', '') or getattr(forex_config, "api_key", "")
            api_key_av = getattr(settings, 'ALPHAVANTAGE_API_KEY', '') or getattr(forex_config, "alphavantage_key", "")

            if api_key_12d:
                self.add_feed(
                    TwelveDataFeed(
                        symbols=forex_config.symbols,
                        interval_sec=forex_config.update_interval_sec,
                        api_key=api_key_12d,
                    )
                )
            elif api_key_av:
                self.add_feed(
                    AlphaVantageFeed(
                        symbols=forex_config.symbols,
                        interval_sec=forex_config.update_interval_sec,
                        api_key=api_key_av,
                    )
                )
            else:
                logger.warning("No Forex API key configured (TwelveData or AlphaVantage)")

    async def start_all(self) -> None:
        """Start all feeds."""
        for feed in self.feeds:
            feed.start()
        self._reliability_task = asyncio.create_task(self._reliability_loop())
        logger.info(f"Started {len(self.feeds)} data feeds")

    async def stop_all(self) -> None:
        """Stop all feeds and close their HTTP sessions."""
        for feed in self.feeds:
            feed.stop()
        for feed in self.feeds:
            await feed.close()
        if self._reliability_task:
            self._reliability_task.cancel()
        logger.info("Stopped all data feeds")

    async def _reliability_loop(self) -> None:
        """Record reliability metrics hourly."""
        while True:
            await asyncio.sleep(3600)  # hourly
            for feed in self.feeds:
                await feed.record_reliability()

    def get_feed_status(self) -> Dict[str, Any]:
        """Get status of all feeds."""
        return {
            "feeds": [
                {
                    "name": f.name,
                    "symbols": f.symbols,
                    "interval_sec": f.interval_sec,
                    "running": f._running,
                    "ws_connected": getattr(f, '_ws_connected', None),
                }
                for f in self.feeds
            ]
        }


# Global feed manager
feed_manager = DataFeedManager()