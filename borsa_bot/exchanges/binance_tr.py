#!/usr/bin/env python3
"""
Binance TR Exchange Adapter - Mevcut ui/binance_tr_bot.py sarmalayıcı (wrapper).

Bu adaptör, mevcut Binance TR implementasyonunu ExchangeBase arayüzüne uygun hale getirir.
"""

from __future__ import annotations

import functools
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


def _gecikme_olc(ad: str):
    """P0-22 — süre ölçümü. `ui.gecikme` yalnız ÇAĞRI anında import edilir
    (borsa_bot paketi ui'ye bağımsız kalır, dairesel import yok)."""

    def sar(fn):
        @functools.wraps(fn)
        def ic(self, path, *args, **kwargs):
            from ui import gecikme

            with gecikme.olc(f"{ad}:{path}") as olcum:
                sonuc = fn(self, path, *args, **kwargs)
                tur = gecikme.ikili_sonuc(sonuc)
                if tur != "basarili":
                    olcum.hata(tur)
                return sonuc

        return ic

    return sar


class BinanceTRExchange(ExchangeBase):
    """Binance TR borsa adaptörü."""
    
    # Binance TR sabitleri
    BASE_URL = "https://www.binance.tr"
    KLINES_BASE = "https://www.binance.tr/open/v1"
    #: P0-17 — OCO bacak çifti (stop + hedef) tek istekte.
    OCO_PATH = "/open/v1/orders/oco"
    DEPTH_BASE = "https://api.binance.me/api/v3"
    CLOCK_TOLERANCE_MS = 5000
    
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
            name="binance_tr",
            display_name="Binance TR",
            base_url=self.BASE_URL,
            ws_url="wss://stream.binance.tr:9443/ws",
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
                # P0-17 — Binance TR OCO'yu DESTEKLİYOR: "New OCO (SIGNED)"
                # POST /open/v1/orders/oco (price/stopPrice/stopLimitPrice).
                # İki bacak tek emir listesindedir; biri dolunca diğeri iptal.
                "oco": True,
                "oco_path": "/open/v1/orders/oco",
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
            api_key = get_secret("binance_tr", "api_key")
            api_secret = get_secret("binance_tr", "secret_key")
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
            with urllib.request.urlopen(self.BASE_URL + "/open/v1/time", timeout=5) as resp:
                payload = json.loads(resp.read().decode())
            body = payload.get("data", payload) if isinstance(payload, dict) else {}
            return int(body["serverTime"]) - int(time.time() * 1000)
        except Exception:
            return None
    
    def _symbol(self, symbol: str) -> str:
        """BTC_TRY / BTC-USDT -> BTC_USDT (Binance TR formatı)."""
        value = str(symbol).upper().replace("-", "_").replace("/", "_")
        return value if "_" in value else value[:-4] + "_" + value[-4:]
    
    def _denormalize_symbol(self, symbol: str) -> str:
        """BTC_USDT -> BTC/USDT"""
        return symbol.replace("_", "/")
    
    # ==================== Request Helper ====================

    @_gecikme_olc("tr_adapter")
    def _request(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        *,
        signed: bool = False,
        method: str = "GET",
        _retry: int = 1,
    ) -> tuple[bool, Any]:
        """HTTP isteği gönder (mevcut _request mantığı)."""
        import hashlib
        import hmac
        import json
        
        if self._clock_blocked and method.upper() != "GET":
            return False, "API -1021: clock senkronizasyonu doğrulanamadı — emirler bloke"
        
        params = dict(params or {})
        headers: dict[str, str] = {"Accept": "application/json"}
        
        if signed:
            if not self._configured():
                return False, "Binance TR anahtarı yok"
            api_key, api_secret = self._get_credentials()
            params["timestamp"] = int(time.time() * 1000)
            params["recvWindow"] = 5000
            query = urllib.parse.urlencode(params)
            signature = hmac.new(
                api_secret.encode(), query.encode(), hashlib.sha256
            ).hexdigest()
            query += "&signature=" + signature
            headers["X-MBX-APIKEY"] = api_key
        else:
            query = urllib.parse.urlencode(params)
        
        url = self.BASE_URL + path + ("?" + query if query else "")
        
        try:
            req = urllib.request.Request(
                url, data=b"" if method == "POST" else None, headers=headers, method=method
            )
            with urllib.request.urlopen(req, timeout=15) as resp:
                return True, json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            if exc.code in (429, 418):
                try:
                    raw_wait = float(exc.headers.get("Retry-After", 1) or 1)
                except (TypeError, ValueError):
                    raw_wait = 1.0
                wait = min(max(raw_wait, 0.0), 60.0)
                if exc.code == 429:
                    return False, f"HTTP 429: rate limit — {wait:.0f} sn beklenmeli"
                if _retry > 0 and exc.code == 429:
                    time.sleep(wait)
                    return self._request(path, params, signed=signed, method=method, _retry=_retry - 1)
                return False, f"HTTP {exc.code}: rate limit — {wait:.0f} sn beklenmeli"
            body = exc.read().decode()
            try:
                err = json.loads(body)
                code = int(err.get("code", 0) or 0)
                msg = str(err.get("msg", ""))[:120]
            except Exception:
                code, msg = 0, body[:120]
            if code == -1021:
                if not self._sync_clock() or _retry <= 0:
                    self._clock_blocked = True
                    return False, "API -1021: timestamp sapması — clock sync doğrulanamadı; emirler bloke"
                offset = self._get_clock_offset_ms()
                if offset is None:
                    self._clock_blocked = True
                    return False, "API -1021: timestamp sapması — sunucu saati okunamadı; emirler bloke"
                time.sleep(0.3)
                params["timestamp"] = int(time.time() * 1000) + offset
                return self._request(path, params, signed=signed, method=method, _retry=_retry - 1)
            if code == -1022:
                return False, "API -1022: geçersiz imza (retry YOK — key/secret kontrol et)"
            if code == -2015:
                return False, "API -2015: key/IP/izin hatası (retry YOK — sahibine haber ver)"
            if exc.code >= 500:
                return False, f"HTTP {exc.code}: execution status BELİRSİZ — clientId ile sorgula"
            return False, f"HTTP {exc.code}: {code} {msg}"
        except Exception as exc:
            return False, f"Bağlantı hatası ({type(exc).__name__})"
    
    # ==================== Account & Balance ====================
    
    async def get_balances(self, account_type: AccountType = AccountType.SPOT) -> list[Balance]:
        """Tüm bakiyeleri getir."""
        ok, data = self._request("/open/v1/account/spot", signed=True)
        if not ok:
            return []
        
        if isinstance(data, dict) and data.get("code") not in (0, None):
            return []
        
        body = (data or {}).get("data") or {}
        assets = body.get("accountAssets") or body.get("balances") or []
        balances = []
        for a in assets:
            free = float(a.get("free", 0) or 0)
            locked = float(a.get("locked", 0) or 0)
            if free > 0 or locked > 0:
                balances.append(Balance(
                    asset=a.get("asset"),
                    free=Decimal(str(free)),
                    locked=Decimal(str(locked)),
                ))
        return balances
    
    async def get_balance(self, asset: str, account_type: AccountType = AccountType.SPOT) -> Optional[Balance]:
        """Tek bir varlık için bakiye getir."""
        balances = await self.get_balances(account_type)
        for b in balances:
            if b.asset == asset.upper():
                return b
        return None
    
    async def get_account_info(self, account_type: AccountType = AccountType.SPOT) -> dict[str, Any]:
        """Hesap bilgisi getir."""
        ok, data = self._request("/open/v1/account/spot", signed=True)
        if not ok:
            return {"ok": False, "reason": str(data)}
        if isinstance(data, dict) and data.get("code") not in (0, None):
            return {"ok": False, "reason": f"API {data.get('code')}: {data.get('msg')}"}
        body = (data or {}).get("data") or {}
        assets = body.get("accountAssets") or body.get("balances") or []
        balances = [
            {"asset": a.get("asset"), "free": a.get("free"), "locked": a.get("locked")}
            for a in assets
            if float(a.get("free", 0) or 0) > 0 or float(a.get("locked", 0) or 0) > 0
        ]
        return {
            "ok": True,
            "balances": balances[:10],
            "can_trade": bool(body.get("canTrade")),
            "can_withdraw": bool(body.get("canWithdraw")),
            "fields": sorted(body.keys())[:12],
        }
    
    # ==================== Market Data ====================
    
    async def get_ticker(self, symbol: str) -> Ticker:
        """Anlık ticker getir."""
        # Binance TR klines endpoint'i 404 döndüğü için borsapy/BTCTurk kullan
        from ui import tr_candles
        
        frame = tr_candles.fetch(symbol, interval="1m", limit=1)
        if frame is None or frame.empty:
            raise ExchangeUnavailableError(f"{symbol}: fiyat verisi alınamadı")
        
        price = Decimal(str(float(frame["Close"].iloc[-1])))
        sym = self._symbol(symbol)
        return Ticker(
            symbol=sym,
            price=price,
            timestamp=datetime.now(timezone.utc),
            source="borsapy/BTCTurk"
        )
    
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
        """Order book (derinlik) getir."""
        import json
        sym = self._symbol(symbol)
        try:
            with urllib.request.urlopen(
                f"{self.DEPTH_BASE}/depth?symbol={sym}&limit={depth}", timeout=10
            ) as resp:
                data = json.loads(resp.read().decode())
            
            bids = [OrderBookEntry(Decimal(str(b[0])), Decimal(str(b[1]))) for b in data.get("bids", [])]
            asks = [OrderBookEntry(Decimal(str(a[0])), Decimal(str(a[1]))) for a in data.get("asks", [])]
            
            return OrderBook(
                symbol=sym,
                bids=bids,
                asks=asks,
                timestamp=datetime.now(timezone.utc),
                source="api.binance.me"
            )
        except Exception as exc:
            raise ExchangeUnavailableError(f"Order book alınamadı: {exc}")
    
    async def get_klines(
        self,
        symbol: str,
        interval: str,
        limit: int = 100,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[Kline]:
        """Mum (OHLCV) verisi getir."""
        from ui import tr_candles
        
        frame = tr_candles.fetch(symbol, interval=interval, limit=limit)
        if frame is None or frame.empty:
            return []
        
        klines = []
        for idx, row in frame.iterrows():
            klines.append(Kline(
                symbol=self._symbol(symbol),
                interval=interval,
                open_time=idx.to_pydatetime() if hasattr(idx, 'to_pydatetime') else datetime.fromtimestamp(idx.timestamp(), tz=timezone.utc),
                close_time=idx.to_pydatetime() if hasattr(idx, 'to_pydatetime') else datetime.fromtimestamp(idx.timestamp(), tz=timezone.utc),
                open=Decimal(str(row["Open"])),
                high=Decimal(str(row["High"])),
                low=Decimal(str(row["Low"])),
                close=Decimal(str(row["Close"])),
                volume=Decimal(str(row["Volume"])),
                source="borsapy/BTCTurk"
            ))
        return klines
    
    async def get_recent_trades(self, symbol: str, limit: int = 100) -> list[Trade]:
        """Son işlemleri getir - Binance TR'da desteklenmiyor."""
        return []
    
    async def get_exchange_info(self) -> dict[str, Any]:
        """Borsa kuralları getir."""
        import json
        try:
            with urllib.request.urlopen(f"{self.KLINES_BASE}/exchangeInfo", timeout=10) as resp:
                return json.loads(resp.read().decode())
        except Exception:
            return {}
    
    # ==================== Order Management ====================
    
    async def place_order(self, order: Order) -> OrderResult:
        """Emir gönder - mevcut order_gateway kullan."""
        try:
            from ui import order_gateway
            
            sym = self._symbol(order.symbol)
            side_code = 0 if order.side == OrderSide.BUY else 1
            
            payload = {
                "symbol": sym,
                "side": side_code,
                "type": 1,  # LIMIT
                "quantity": str(order.quantity),
                "price": str(order.price) if order.price else "0",
                "timeInForce": order.time_in_force.value,
            }
            
            success, data = order_gateway.send_payload(
                payload, path=order_gateway.ORDER_PATH,
                request_fn=self._request,
                strategy="binance_tr_adapter", symbol=sym,
            )
            
            if isinstance(data, dict) and data.get("code") not in (0, None):
                success = False
                data = f"API {data.get('code')}: {data.get('msg')}"
            
            if success:
                _order_id = (data or {}).get("data", {}).get("orderId") if isinstance(data, dict) else None
                return OrderResult(
                    success=True,
                    order=order,
                    raw_response=data
                )
            else:
                return OrderResult(
                    success=False,
                    error_message=str(data),
                    raw_response=data
                )
        except Exception as exc:
            return OrderResult(
                success=False,
                error_message=f"Emir hatası: {exc}",
            )
    
    def sinyal_yuku(self, sinyal: Any, *,
                    max_yas_sec: float | None = None) -> dict[str, Any]:
        """P0-19 — Emir yükü SÖZLEŞMEDEN üretilir (tek format, tek yer)."""
        from ui import sinyal_sozlesmesi as ss

        return ss.emir_yuku(ss.dogrula_ve_al(sinyal, max_yas_sec=max_yas_sec))

    async def submit_signal(self, sinyal: Any, *,
                            filters: Optional[dict[str, Any]] = None,
                            request_fn: Optional[Any] = None,
                            max_yas_sec: float | None = None,
                            ) -> OrderResult:
        """Sözleşmeli sinyali gönder — önce doğrula, sonra TEK kapıdan geçir.

        Sözleşmeye uymayan sinyal ``sozlesme_ihlali`` ile ve AĞA ÇIKMADAN
        reddedilir; yük doğrudan ``emir_niyetine()`` çıktısıdır.
        """
        from ui import order_gateway as gw
        from ui import sinyal_sozlesmesi as ss

        try:
            temiz = ss.dogrula_ve_al(sinyal, max_yas_sec=max_yas_sec)
        except ss.SozlesmeIhlali as exc:
            ss.denetime_yaz({**exc.as_dict(),
                             "symbol": str(getattr(sinyal, "symbol", "") or "")},
                            kaynak="binance_tr.submit_signal")
            return OrderResult(success=False,
                               error_message=f"{exc.kod}:{exc.alan}:{exc.mesaj}")
        yuk = ss.emir_yuku(temiz)
        _ref = float(temiz.price) if temiz.price is not None else None
        _age = 0.0
        if _ref is not None:
            try:
                from ui.tr_scalper import price_with_age
                _ref2, _age = price_with_age(temiz.symbol)
                if _ref2 and _ref2 > 0:
                    _ref = _ref2
            except Exception:
                _age = 3600.0
        else:
            _age = 3600.0
        ok, data = gw.send_payload(
            yuk, path=gw.ORDER_PATH,
            request_fn=request_fn or self._request,
            strategy=temiz.strategy, symbol=temiz.symbol, filters=filters,
            reference_price=_ref,
            reference_age_sec=_age,
        )
        if ok:
            return OrderResult(success=True, raw_response=data if isinstance(data, dict)
                               else {"data": data})
        reason = data.get("msg") if isinstance(data, dict) else str(data)
        return OrderResult(success=False, error_message=str(reason)[:200],
                           raw_response=data if isinstance(data, dict) else None)

    async def cancel_order(self, symbol: str, order_id: str, client_order_id: Optional[str] = None) -> OrderResult:
        """Emir iptal et."""
        # Binance TR cancel endpoint - order_gateway üzerinden
        try:
            ok, data = self._request(
                "/open/v1/order",
                params={"symbol": self._symbol(symbol), "orderId": order_id},
                signed=True,
                method="DELETE"
            )
            return OrderResult(success=ok, raw_response=data if not ok else None, error_message=str(data) if not ok else None)
        except Exception as exc:
            return OrderResult(success=False, error_message=str(exc))
    
    async def cancel_all_orders(self, symbol: Optional[str] = None) -> list[OrderResult]:
        """Tüm emirleri iptal et."""
        open_orders = await self.get_open_orders(symbol)
        results = []
        for order in open_orders:
            results.append(await self.cancel_order(order.symbol, order.id))
        return results
    
    async def place_oco_order(
        self,
        symbol: str,
        side: OrderSide,
        quantity: Decimal,
        price: Decimal,
        stop_price: Decimal,
        stop_limit_price: Optional[Decimal] = None,
        *,
        filters: Optional[dict[str, Any]] = None,
    ) -> tuple[OrderResult, OrderResult]:
        """Gerçek OCO: "hedef limit" + "stop-limit" TEK istekte (P0-17).

        Biri dolunca diğerini BORSA iptal eder; süreç çökse de koruma sürer.
        Emir tam P0 kapısından geçer (``order_gateway`` → ``guard_order`` →
        P0-16 niyet defteri); bacaklar risk AZALTAN olduğu için ``kapatma=True``.
        """
        from ui import order_gateway as gw

        sym = self._symbol(symbol)
        payload = {
            "symbol": sym,
            "side": 0 if side == OrderSide.BUY else 1,
            "quantity": str(quantity),
            "price": str(price),
            "stopPrice": str(stop_price),
            "stopLimitPrice": str(stop_limit_price
                                  if stop_limit_price is not None else stop_price),
        }
        ok, data = gw.send_payload(
            payload, path=self.OCO_PATH, request_fn=self._request,
            strategy="binance_tr_oco", symbol=sym, kapatma=True, koruma=True,
            filters=filters,
            reference_price=float(price) if price else None,
        )
        if not ok:
            hata = OrderResult(success=False, error_message=str(data)[:200],
                               raw_response=data if isinstance(data, dict) else None)
            return hata, hata
        govde = (data.get("data") if isinstance(data, dict) else None) or {}
        bacaklar = govde.get("orders") if isinstance(govde, dict) else None
        bacaklar = bacaklar if isinstance(bacaklar, list) else []
        list_id = govde.get("orderListId") if isinstance(govde, dict) else None
        sonuc: list[OrderResult] = []
        for bacak in bacaklar[:2]:
            sonuc.append(OrderResult(
                success=True,
                order=Order(symbol=sym, side=side, type=OrderType.LIMIT,
                            quantity=quantity, price=price,
                            stop_price=stop_price),
                raw_response={"orderListId": list_id,
                              "order": bacak if isinstance(bacak, dict) else {},
                              "oco": True},
            ))
        while len(sonuc) < 2:  # borsa bacakları ayrı döndürmediyse sözleşme bozulmaz
            sonuc.append(OrderResult(success=True, raw_response={
                "orderListId": list_id, "oco": True, "bacak": len(sonuc) + 1}))
        return sonuc[0], sonuc[1]

    async def cancel_oco_order(self, symbol: str, *, order_list_id: Any = None,
                               order_ids: list[Any] | None = None) -> list[OrderResult]:
        """OCO'nun HER İKİ bacağını iptal et (kill-switch/HALT dahil).

        Binance TR'de bacak iptali mevcut ``DELETE /open/v1/orders`` ucuyla
        yapılır; ``orderListId`` tek başına iptal edilebildiği belgelenmediği
        için her bacak KENDİ ``orderId``'siyle iptal edilir (kısmi iptal yok).
        """
        hedefler = [oid for oid in (order_ids or []) if oid not in (None, "")]
        if not hedefler and order_list_id not in (None, ""):
            return [OrderResult(success=False,
                                error_message="bacak orderId'leri verilmedi")]
        sonuclar: list[OrderResult] = []
        for oid in hedefler:
            sonuclar.append(await self.cancel_order(symbol, str(oid)))
        return sonuclar or [OrderResult(success=True)]

    async def get_order(self, symbol: str, order_id: str, client_order_id: Optional[str] = None) -> Optional[Order]:
        """Emir sorgula."""
        ok, data = self._request(
            "/open/v1/order",
            params={"symbol": self._symbol(symbol), "orderId": order_id},
            signed=True
        )
        if not ok:
            return None
        # Parse order data...
        return None  # Simplified
    
    async def get_open_orders(self, symbol: Optional[str] = None) -> list[Order]:
        """Açık emirleri getir."""
        params = {"symbol": self._symbol(symbol)} if symbol else {}
        ok, data = self._request("/open/v1/openOrders", params=params, signed=True)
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
ExchangeRegistry.register("binance_tr", BinanceTRExchange)
ExchangeRegistry.register("binancetr", BinanceTRExchange)
