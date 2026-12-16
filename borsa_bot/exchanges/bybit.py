#!/usr/bin/env python3
"""
Bybit Exchange Adapter - Mevcut ui/bybit_bot.py sarmalayıcı (wrapper).

Bu adaptör, mevcut Bybit implementasyonunu ExchangeBase arayüzüne uygun hale getirir.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Optional


from borsa_bot.config import Config
from borsa_bot.exchange_base import (
    AccountType,
    Balance,
    ExchangeBase,
    ExchangeInfo,
    ExchangeRegistry,
    ExchangeUnavailableError,
    Kline,
    Order,
    OrderBook,
    OrderBookEntry,
    OrderResult,
    OrderSide,
    OrderType,
    Ticker,
    Trade,
)

if TYPE_CHECKING:
    pass


def sign_v5(secret: str, timestamp: str, api_key: str, recv_window: str,
            payload_str: str) -> str:
    """Bybit v5 imzasi: HMAC_SHA256(secret, ts + api_key + recv + payload).

    GET'te payload_str = query string, POST'ta = tam JSON govdesi.
    Ayri fonksiyon: deterministik test vektoruyle dogrulanabilsin.
    """
    message = f"{timestamp}{api_key}{recv_window}{payload_str}"
    return hmac.new(str(secret).encode(), message.encode(), hashlib.sha256).hexdigest()


class BybitExchange(ExchangeBase):
    """Bybit borsa adaptörü."""
    
    # Bybit sabitleri (v5 REST) - Binance TR uclari KULLANILMAZ.
    BASE_URL = "https://api.bybit.com"
    TESTNET_BASE_URL = "https://api-testnet.bybit.com"
    WS_URL = "wss://stream.bybit.com/v5/public/spot"
    KLINE_PATH = "/v5/market/kline"
    TICKERS_PATH = "/v5/market/tickers"
    ORDERBOOK_PATH = "/v5/market/orderbook"
    INSTRUMENTS_PATH = "/v5/market/instruments-info"
    CLOCK_TOLERANCE_MS = 5000
    RECV_WINDOW = "5000"
    ORDER_PATH = "/v5/order/create"
    CANCEL_PATH = "/v5/order/cancel"
    CANCEL_ALL_PATH = "/v5/order/cancel-all"
    REALTIME_PATH = "/v5/order/realtime"
    ORDER_HISTORY_PATH = "/v5/order/history"   # P0-49 mutabakat: kapanmış/dolmuş emir
    WALLET_PATH = "/v5/account/wallet-balance"
    TIME_PATH = "/v5/market/time"
    CATEGORY = "spot"
    
    _clock_blocked = False
    
    def __init__(
        self,
        config: Config,
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        testnet: bool = False,
        **kwargs
    ):
        super().__init__(config, api_key, api_secret, testnet, **kwargs)
        self._armed = False
        
    @property
    def exchange_info(self) -> ExchangeInfo:
        return ExchangeInfo(
            name="bybit",
            display_name="Bybit",
            base_url=self.BASE_URL,
            ws_url=self.WS_URL,
            supported_symbols=[],  # Dynamic from exchange_info
            supported_intervals=["1m", "3m", "5m", "15m", "30m", "1h", "2h", "4h", "6h", "8h", "12h", "1d", "3d", "1w", "1M"],
            supported_order_types=[OrderType.MARKET, OrderType.LIMIT, OrderType.STOP_LOSS, OrderType.STOP_LOSS_LIMIT],
            supported_account_types=[AccountType.SPOT],
            rate_limits={"weight": 1200, "orders": 50},  # Per minute
            features={
                "spot": True,
                "margin": False,
                "futures": False,
                "options": False,
                # P0-17 — Bybit SPOT'ta tek API çağrısında OCO yaratma
                # belgelenmemiştir: `takeProfit`/`stopLoss` alanları spot limit
                # emre eklenebiliyor ancak "bir bacak dolunca diğeri iptal"
                # garantisi API sözleşmesinde YOK (OcoOrder yalnız sorgu/iptal
                # filtresi olarak listelenir). Bu yüzden bayrak False kalır ve
                # ui.oco YEREL koruma moduna düşer (süreç çökerse uyarı verir).
                "oco": False,
                "webSocket": True,
            },
            is_testnet=self.testnet,
        )
    
    # ==================== Connection & Auth ====================
    
    async def connect(self) -> bool:
        """Bağlantı kur ve kimlik doğrula."""
        try:
            # API credentials kontrol
            if not self._get_credentials():
                return False
            
            # Clock sync
            if not self._sync_clock():
                return False
            
            # Test credentials
            if not await self.verify_credentials():
                return False
            
            self._connected = True
            return True
        except Exception:
            self._connected = False
            return False
    
    async def disconnect(self) -> None:
        """Bağlantıyı kapat."""
        self._connected = False
    
    async def ping(self) -> bool:
        """Bağlantı kontrolü."""
        try:
            return self._sync_clock()
        except Exception:
            return False
    
    async def verify_credentials(self) -> bool:
        """API anahtarlarının geçerliliğini kontrol et."""
        try:
            result = await self.get_account_info()
            return result.get("ok", False)
        except Exception:
            return False
    
    def _get_credentials(self) -> tuple[Optional[str], Optional[str]]:
        """API credentials al (secrets_access üzerinden)."""
        try:
            from ui.secrets_access import get as get_secret
            api_key = get_secret("bybit", "api_key")
            api_secret = get_secret("bybit", "secret_key")
            return api_key, api_secret
        except Exception:
            return self.api_key, self.api_secret
    
    def _configured(self) -> bool:
        """API keys configured?"""
        api_key, api_secret = self._get_credentials()
        return bool(api_key and api_secret)
    
    def _sync_clock(self) -> bool:
        """Sunucu saati ile senkronize ol."""
        try:
            offset = self._get_clock_offset_ms()
            return offset is not None and abs(offset) <= self.CLOCK_TOLERANCE_MS
        except Exception:
            return False
    
    def _get_clock_offset_ms(self) -> Optional[int]:
        """Sunucu saati - yerel saat (ms)."""
        try:
            import json
            with urllib.request.urlopen(self._base_url() + self.TIME_PATH, timeout=5) as resp:
                payload = json.loads(resp.read().decode())
            body = (payload.get("result") or payload.get("data") or {}) if isinstance(payload, dict) else {}
            sec = body.get("timeSecond")
            if sec is None:
                return None
            return int(sec) * 1000 - int(time.time() * 1000)
        except Exception:
            return None
    
    def _symbol(self, symbol: str) -> str:
        """BTC_USDT / BTC-USDT -> BTCUSDT (Bybit v5 spot bicimi: ayirici YOK)."""
        value = str(symbol or "").upper()
        return "".join(ch for ch in value if ch.isalnum())

    def _base_url(self) -> str:
        return self.TESTNET_BASE_URL if self.testnet else self.BASE_URL
    
    def _denormalize_symbol(self, symbol: str) -> str:
        """BTC_USDT -> BTC/USDT"""
        return symbol.replace("_", "/")
    
    # ==================== Request Helper ====================
    
    def _request(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        signed: bool = False,
        method: str = "GET",
        _retry: int = 1,
        _offset_ms: int = 0,
    ) -> tuple[bool, Any]:
        """Bybit v5 HTTP istegi - kendi taban URL'i, kendi imzasi.

        v5 imzasi: HMAC_SHA256(secret, timestamp + api_key + recv_window + payload).
        GET'te payload=query string, POST'ta tam JSON govdesi.
        Binance TR `_request`'i (ui.binance_tr_bot) buradan ASLA cagrilmaz.
        """
        method = str(method).upper()
        if self._clock_blocked and method != "GET":
            return False, {"code": -1021, "msg": "clock dogrulanamadi",
                           "sent": False, "venue": "bybit"}

        params = dict(params or {})
        headers: dict[str, str] = {"Accept": "application/json"}
        if method == "GET":
            query = urllib.parse.urlencode(params)
            body = ""
        else:
            query = ""
            body = json.dumps(params, separators=(",", ":"), ensure_ascii=False)
            headers["Content-Type"] = "application/json"

        if signed:
            if not self._configured():
                return False, {"code": -1, "msg": "Bybit anahtari yok",
                               "sent": False, "venue": "bybit"}
            api_key, api_secret = self._get_credentials()
            ts = str(int(time.time() * 1000) + int(_offset_ms))
            recv = str(self.RECV_WINDOW)
            headers["X-BAPI-API-KEY"] = str(api_key or "")
            headers["X-BAPI-TIMESTAMP"] = ts
            headers["X-BAPI-RECV-WINDOW"] = recv
            headers["X-BAPI-SIGN"] = sign_v5(str(api_secret or ""), ts,
                                            str(api_key or ""), recv,
                                            query if method == "GET" else body)

        url = self._base_url() + path + (("?" + query) if query else "")
        data_bytes = body.encode() if method != "GET" else None
        try:
            req = urllib.request.Request(url, data=data_bytes, headers=headers,
                                         method=method)
            with urllib.request.urlopen(req, timeout=15) as resp:
                payload = json.loads(resp.read().decode())
            if isinstance(payload, dict) and payload.get("retCode") not in (0, None):
                try:
                    rc = int(payload.get("retCode"))
                except (TypeError, ValueError):
                    rc = 0
                if rc in (10002, -10002):
                    return self._clock_retry(path, params, signed=signed,
                                             method=method, _retry=_retry)
                return False, payload
            return True, payload
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                try:
                    raw_wait = float(exc.headers.get("Retry-After", 1) or 1)
                except (TypeError, ValueError):
                    raw_wait = 1.0
                wait = min(max(raw_wait, 0.0), 60.0)
                return False, f"HTTP 429: rate limit - {wait:.0f} sn beklenmeli"
            body_text = exc.read().decode(errors="replace")
            try:
                err = json.loads(body_text)
                code = int(err.get("retCode", err.get("code", 0)) or 0)
                msg = str(err.get("retMsg", err.get("msg", "")))[:120]
            except Exception:
                code, msg = 0, body_text[:120]
            if code in (10002, -10002):
                return self._clock_retry(path, params, signed=signed,
                                         method=method, _retry=_retry)
            return False, {"code": code, "msg": msg or f"HTTP {exc.code}",
                           "sent": True, "venue": "bybit", "http": exc.code}
        except Exception as exc:
            return False, f"Baglanti hatasi ({type(exc).__name__})"

    def _clock_retry(self, path: str, params: dict[str, Any] | None, *,
                     signed: bool, method: str,
                     _retry: int) -> tuple[bool, Any]:
        """Bybit 10002 (timestamp recvWindow disi) - TEK saat senkronu + TEK retry.

        Desen Binance TR -1021 ile aynidir: sapma olculemezse saat bloğu
        kapatilir (sonraki yazma istekleri reddedilir); olculurse istek BIR KEZ,
        duzeltilmis timestamp ile tekrarlanir. 429'da retry YOKTUR.
        """
        if _retry <= 0:
            self._clock_blocked = True
            return False, {"code": 10002, "sent": True, "venue": "bybit",
                           "msg": "timestamp sapmasi - retry hakki bitti; saat bloke"}
        offset = self._get_clock_offset_ms()
        if offset is None:
            self._clock_blocked = True
            return False, {"code": 10002, "sent": True, "venue": "bybit",
                           "msg": "timestamp sapmasi - sunucu saati okunamadi; saat bloke"}
        time.sleep(0.3)
        return self._request(path, params, signed=signed, method=method,
                             _retry=_retry - 1, _offset_ms=offset)
    
    # ==================== Account & Balance ====================
    
    async def get_balances(self, account_type: AccountType = AccountType.SPOT) -> list[Balance]:
        """Tum bakiyeler - Bybit v5 `/v5/account/wallet-balance`."""
        acct = self._account_type_param(account_type)
        ok, data = self._request(self.WALLET_PATH, {"accountType": acct}, signed=True)
        if not ok:
            return []
        rows = ((data or {}).get("result") or {}).get("list") or []
        balances: list[Balance] = []
        for wallet in rows:
            for coin in wallet.get("coin") or []:
                asset = coin.get("coin")
                if not asset:
                    continue
                try:
                    total = float(coin.get("walletBalance") or 0)
                except (TypeError, ValueError):
                    total = 0.0
                try:
                    locked = float(coin.get("locked") or 0)
                except (TypeError, ValueError):
                    locked = 0.0
                free_raw = coin.get("availableToWithdraw")
                try:
                    free = float(free_raw) if free_raw not in (None, "") else max(total - locked, 0.0)
                except (TypeError, ValueError):
                    free = max(total - locked, 0.0)
                if free > 0 or locked > 0:
                    balances.append(Balance(asset=str(asset),
                                            free=Decimal(str(free)),
                                            locked=Decimal(str(locked))))
        return balances
    
    async def get_balance(self, asset: str, account_type: AccountType = AccountType.SPOT) -> Optional[Balance]:
        """Tek bir varlık için bakiye getir."""
        balances = await self.get_balances(account_type)
        for b in balances:
            if b.asset == asset.upper():
                return b
        return None
    
    def _account_type_param(self, account_type: AccountType) -> str:
        """Bybit v5 wallet-balance accountType degeri.

        NOT (dogrulanmadi): v5 dokumani bu ucta UNIFIED bekler; klasik spot
        hesaplarda dogru deger canli API'de teyit edilmedi.
        """
        return "UNIFIED" if account_type == AccountType.SPOT else str(account_type)

    async def get_account_info(self, account_type: AccountType = AccountType.SPOT) -> dict[str, Any]:
        """Hesap bilgisi - Bybit v5 `/v5/account/wallet-balance`.

        Donus sozlesmesi korunur: ok/balances/can_trade/can_withdraw/fields.
        Bybit yanitinda canTrade/canWithdraw alanlari YOK; muhafazakar turetilir.
        """
        acct = self._account_type_param(account_type)
        ok, data = self._request(self.WALLET_PATH, {"accountType": acct}, signed=True)
        if not ok:
            reason = data.get("msg") if isinstance(data, dict) else str(data)
            return {"ok": False, "reason": str(reason)[:200]}
        rows = ((data or {}).get("result") or {}).get("list") or []
        balances: list[dict[str, Any]] = []
        for wallet in rows:
            for coin in wallet.get("coin") or []:
                asset = coin.get("coin")
                if not asset:
                    continue
                try:
                    locked = float(coin.get("locked") or 0)
                except (TypeError, ValueError):
                    locked = 0.0
                free_raw = coin.get("availableToWithdraw")
                try:
                    free = float(free_raw) if free_raw not in (None, "") else 0.0
                except (TypeError, ValueError):
                    free = 0.0
                if free > 0 or locked > 0:
                    balances.append({"asset": str(asset), "free": free, "locked": locked})
        first = rows[0] if rows and isinstance(rows[0], dict) else {}
        return {
            "ok": True,
            "balances": balances[:10],
            "can_trade": bool(rows),
            "can_withdraw": False,
            "fields": sorted(first.keys())[:12],
        }
    
    # ==================== Market Data ====================
    
    async def get_ticker(self, symbol: str) -> Ticker:
        """Anlik ticker - Bybit v5 `/v5/market/tickers` (TR kaynagi DEGIL)."""
        sym = self._symbol(symbol)
        ok, data = self._request(self.TICKERS_PATH,
                                 {"category": self.CATEGORY, "symbol": sym})
        rows = ((data or {}).get("result") or {}).get("list") or [] if ok else []
        if not rows:
            raise ExchangeUnavailableError(f"{symbol}: fiyat verisi alinamadi")
        row = rows[0]
        try:
            price = Decimal(str(row.get("lastPrice") or "0"))
        except Exception:
            raise ExchangeUnavailableError(f"{symbol}: fiyat cozulemedi")

        def _dec(key: str) -> Optional[Decimal]:
            value = row.get(key)
            try:
                return Decimal(str(value)) if value not in (None, "") else None
            except Exception:
                return None

        ts_ms = row.get("time")
        stamp = (datetime.fromtimestamp(int(ts_ms) / 1000, tz=timezone.utc)
                 if ts_ms else datetime.now(timezone.utc))
        return Ticker(symbol=sym, price=price, bid=_dec("bid1Price"),
                      ask=_dec("ask1Price"), bid_qty=_dec("bid1Size"),
                      ask_qty=_dec("ask1Size"), timestamp=stamp,
                      source="api.bybit.com/v5")
    
    async def get_tickers(self, symbols: Optional[list[str]] = None) -> dict[str, Ticker]:
        """Birden fazla sembol için ticker getir."""
        result = {}
        if symbols:
            for sym in symbols:
                try:
                    result[sym] = await self.get_ticker(sym)
                except Exception:
                    pass
        return result
    
    async def get_order_book(self, symbol: str, depth: int = 100) -> OrderBook:
        """Order book - Bybit v5 `/v5/market/orderbook`."""
        sym = self._symbol(symbol)
        ok, data = self._request(self.ORDERBOOK_PATH,
                                 {"category": self.CATEGORY, "symbol": sym,
                                  "limit": int(depth)})
        result = ((data or {}).get("result") or {}) if ok else {}
        if not result:
            raise ExchangeUnavailableError(f"Order book alinamadi: {symbol}")
        bids = [OrderBookEntry(Decimal(str(b[0])), Decimal(str(b[1])))
                for b in result.get("b") or []]
        asks = [OrderBookEntry(Decimal(str(a[0])), Decimal(str(a[1])))
                for a in result.get("a") or []]
        return OrderBook(symbol=sym, bids=bids, asks=asks,
                         timestamp=datetime.now(timezone.utc),
                         source="api.bybit.com/v5")
    
    _INTERVAL_MAP = {
        "1m": "1", "3m": "3", "5m": "5", "15m": "15", "30m": "30",
        "1h": "60", "2h": "120", "4h": "240", "6h": "360", "8h": "480",
        "12h": "720", "1d": "D", "3d": "D", "1w": "W", "1M": "M",
    }

    async def get_klines(
        self,
        symbol: str,
        interval: str,
        limit: int = 100,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[Kline]:
        """Mum (OHLCV) - Bybit v5 `/v5/market/kline` (TR sema kopyasi DEGIL).

        Bybit satirlari YENIDEN ESKIYE gelir: [start, open, high, low, close,
        volume, turnover]; eskiden yeniye cevrilir.
        """
        sym = self._symbol(symbol)
        params: dict[str, Any] = {
            "category": self.CATEGORY, "symbol": sym,
            "interval": self._INTERVAL_MAP.get(str(interval), str(interval)),
            "limit": int(limit),
        }
        if start_time is not None:
            params["start"] = int(start_time.timestamp() * 1000)
        if end_time is not None:
            params["end"] = int(end_time.timestamp() * 1000)
        ok, data = self._request(self.KLINE_PATH, params)
        rows = ((data or {}).get("result") or {}).get("list") or [] if ok else []
        klines: list[Kline] = []
        for row in reversed(rows):
            try:
                start_ms = int(row[0])
                opened = datetime.fromtimestamp(start_ms / 1000, tz=timezone.utc)
                klines.append(Kline(
                    symbol=sym, interval=str(interval),
                    open_time=opened, close_time=opened,
                    open=Decimal(str(row[1])), high=Decimal(str(row[2])),
                    low=Decimal(str(row[3])), close=Decimal(str(row[4])),
                    volume=Decimal(str(row[5])),
                    quote_volume=Decimal(str(row[6])) if len(row) > 6 else Decimal("0"),
                    source="api.bybit.com/v5",
                ))
            except (IndexError, TypeError, ValueError):
                continue
        return klines
    
    async def get_recent_trades(self, symbol: str, limit: int = 100) -> list[Trade]:
        """Son işlemleri getir - Bybit'da desteklenmiyor."""
        return []
    
    async def get_exchange_info(self) -> dict[str, Any]:
        """Borsa kurallari - Bybit v5 `/v5/market/instruments-info`.

        Donus Bybit v5 zarfi: {retCode, result: {list: [...]}} (TR semasi DEGIL).
        Cagiran yok; sozlesme degisikligi raporda bildirildi.
        """
        ok, data = self._request(self.INSTRUMENTS_PATH,
                                 {"category": self.CATEGORY, "limit": 1000})
        return data if ok and isinstance(data, dict) else {}
    
    # ==================== Order Management ====================
    
    async def place_order(self, order: Order) -> OrderResult:
        """Emir gonder - Bybit v5 `/v5/order/create`, gateway'den gecerek."""
        try:
            from ui import order_gateway

            sym = self._symbol(order.symbol)  # BTCUSDT
            limit = order.price is not None and float(order.price) > 0
            # Bybit v5 spot yuku - Binance TR yuk semasi KOPYALANMAZ.
            payload: dict[str, Any] = {
                "category": self.CATEGORY,
                "symbol": sym,
                "side": "Buy" if order.side == OrderSide.BUY else "Sell",
                "orderType": "Limit" if limit else "Market",
                "qty": str(order.quantity),
            }
            if limit:
                payload["price"] = str(order.price)
                payload["timeInForce"] = order.time_in_force.value
            if order.client_order_id:
                payload["orderLinkId"] = str(order.client_order_id)

            success, data = order_gateway.send_payload(
                payload, path=self.ORDER_PATH, base_url=self._base_url(),
                request_fn=self._request, strategy="bybit_adapter", symbol=sym,
            )
            if success and isinstance(data, dict) and data.get("retCode") not in (0, None):
                success = False
            if success:
                return OrderResult(success=True, order=order, raw_response=data)
            reason = data.get("msg") if isinstance(data, dict) else str(data)
            return OrderResult(success=False, error_message=str(reason)[:200],
                               raw_response=data if isinstance(data, dict) else None)
        except Exception as exc:
            return OrderResult(success=False, error_message=f"Emir hatasi: {exc}")
    
    async def cancel_order(self, symbol: str, order_id: str, client_order_id: Optional[str] = None) -> OrderResult:
        """Emir iptal et - Bybit v5 `/v5/order/cancel` (Binance TR ucu DEGIL)."""
        try:
            payload: dict[str, Any] = {"category": self.CATEGORY,
                                       "symbol": self._symbol(symbol)}
            if order_id:
                payload["orderId"] = str(order_id)
            elif client_order_id:
                payload["orderLinkId"] = str(client_order_id)
            else:
                return OrderResult(success=False,
                                   error_message="orderId veya clientOrderId gerekli")
            ok, data = self._request(self.CANCEL_PATH, payload, signed=True,
                                     method="POST")
            if not ok:
                reason = data.get("msg") if isinstance(data, dict) else str(data)
                return OrderResult(success=False, error_message=str(reason)[:200])
            return OrderResult(success=True, raw_response=data)
        except Exception as exc:
            return OrderResult(success=False, error_message=str(exc))
    
    async def cancel_all_orders(self, symbol: Optional[str] = None) -> list[OrderResult]:
        """Tüm emirleri iptal et."""
        open_orders = await self.get_open_orders(symbol)
        results = []
        for order in open_orders:
            results.append(await self.cancel_order(order.symbol, order.id))
        return results
    
    async def get_order(self, symbol: str, order_id: str, client_order_id: Optional[str] = None) -> Optional[Order]:
        """Emir sorgula."""
        ok, data = self._request(
            self.REALTIME_PATH,
            params={"category": self.CATEGORY, "symbol": self._symbol(symbol),
                    "orderId": str(order_id)},
            signed=True
        )
        if not ok:
            return None
        # Parse order data...
        return None  # Simplified
    
    async def get_open_orders(self, symbol: Optional[str] = None) -> list[Order]:
        """Açık emirleri getir."""
        params: dict[str, Any] = {"category": self.CATEGORY, "openOnly": 0}
        if symbol:
            params["symbol"] = self._symbol(symbol)
        ok, data = self._request(self.REALTIME_PATH, params=params, signed=True)
        if not ok:
            return []
        # Parse orders...
        return []  # Simplified
    
    async def get_order_history(
        self,
        symbol: Optional[str] = None,
        limit: int = 100,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[Order]:
        """Emir geçmişi getir."""
        return []  # Simplified
    
    async def get_trade_history(
        self,
        symbol: Optional[str] = None,
        limit: int = 100,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[Trade]:
        """İşlem geçmişi getir."""
        return []  # Simplified
    
    # ==================== Utility ====================
    
    def normalize_symbol(self, symbol: str) -> str:
        return self._symbol(symbol)
    
    def denormalize_symbol(self, symbol: str) -> str:
        return self._denormalize_symbol(symbol)
    
    def get_server_time(self) -> datetime:
        offset = self._get_clock_offset_ms()
        if offset is not None:
            return datetime.fromtimestamp((time.time() * 1000 + offset) / 1000, tz=timezone.utc)
        return datetime.now(timezone.utc)


# Register the exchange
ExchangeRegistry.register("bybit", BybitExchange)
