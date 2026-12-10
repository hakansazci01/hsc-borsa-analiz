#!/usr/bin/env python3

"""
Exchange Abstraction Layer - Coklu borsa destegi icin temel arayuzler.

Bu modul, farkli borsalar (Binance TR, Binance Global, Bybit, OKX, Kraken, vb.)
icin ortak bir arayuz tanimlar. Her borsa bu arayuzu implement etmeli.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum
from typing import TYPE_CHECKING, Any, Optional
from uuid import uuid4


if TYPE_CHECKING:
    from borsa_bot.config import Config


class OrderSide(str, Enum):
    """Emir yonu."""
    BUY = "BUY"
    SELL = "SELL"


class OrderType(str, Enum):
    """Emir tipi."""
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP_LOSS = "STOP_LOSS"
    STOP_LOSS_LIMIT = "STOP_LOSS_LIMIT"
    TAKE_PROFIT = "TAKE_PROFIT"
    TAKE_PROFIT_LIMIT = "TAKE_PROFIT_LIMIT"
    OCO = "OCO"


class OrderStatus(str, Enum):
    """Emir durumu."""
    NEW = "NEW"
    PARTIALLY_FILLED = "PARTIALLY_FILLED"
    FILLED = "FILLED"
    CANCELED = "CANCELED"
    REJECTED = "REJECTED"
    EXPIRED = "EXPIRED"


class TimeInForce(str, Enum):
    """Emir gecerlilik suresi."""
    GTC = "GTC"
    IOC = "IOC"
    FOK = "FOK"
    GTX = "GTX"


class AccountType(str, Enum):
    """Hesap tipi."""
    SPOT = "SPOT"
    MARGIN = "MARGIN"
    FUTURES = "FUTURES"
    OPTIONS = "OPTIONS"


@dataclass
class Balance:
    """Bakiye bilgisi."""
    asset: str
    free: Decimal
    locked: Decimal
    
    @property
    def total(self) -> Decimal:
        return self.free + self.locked


@dataclass
class Ticker:
    """Anlik fiyat bilgisi."""
    symbol: str
    price: Decimal
    bid: Optional[Decimal] = None
    ask: Optional[Decimal] = None
    bid_qty: Optional[Decimal] = None
    ask_qty: Optional[Decimal] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = "unknown"


@dataclass
class OrderBookEntry:
    """Order book seviyesi."""
    price: Decimal
    quantity: Decimal


@dataclass
class OrderBook:
    """Order book (derinlik)."""
    symbol: str
    bids: list[OrderBookEntry]
    asks: list[OrderBookEntry]
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source: str = "unknown"


@dataclass
class Order:
    """Emir nesnesi."""
    id: str = field(default_factory=lambda: str(uuid4()))
    client_order_id: Optional[str] = None
    symbol: str = ""
    side: OrderSide = OrderSide.BUY
    type: OrderType = OrderType.LIMIT
    quantity: Decimal = Decimal("0")
    price: Optional[Decimal] = None
    stop_price: Optional[Decimal] = None
    time_in_force: TimeInForce = TimeInForce.GTC
    status: OrderStatus = OrderStatus.NEW
    filled_quantity: Decimal = Decimal("0")
    avg_fill_price: Optional[Decimal] = None
    commission: Decimal = Decimal("0")
    commission_asset: Optional[str] = None
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    exchange: str = ""
    account_type: AccountType = AccountType.SPOT
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class OrderResult:
    """Emir sonucu."""
    success: bool
    order: Optional[Order] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    raw_response: Optional[dict[str, Any]] = None


@dataclass
class Trade:
    """Gerceklesen islem (fill)."""
    id: str
    order_id: str
    symbol: str
    side: OrderSide
    quantity: Decimal
    price: Decimal
    commission: Decimal
    commission_asset: str
    timestamp: datetime
    is_maker: bool
    exchange: str


@dataclass
class Kline:
    """Mum (OHLCV) verisi."""
    symbol: str
    interval: str
    open_time: datetime
    close_time: datetime
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: Decimal
    quote_volume: Decimal = Decimal("0")
    trades: int = 0
    taker_buy_volume: Decimal = Decimal("0")
    taker_buy_quote_volume: Decimal = Decimal("0")
    source: str = "unknown"


@dataclass
class ExchangeInfo:
    """Borsa bilgisi."""
    name: str
    display_name: str
    base_url: str
    ws_url: Optional[str] = None
    supported_symbols: list[str] = field(default_factory=list)
    supported_intervals: list[str] = field(default_factory=list)
    supported_order_types: list[OrderType] = field(default_factory=list)
    supported_account_types: list[AccountType] = field(default_factory=list)
    rate_limits: dict[str, int] = field(default_factory=dict)
    features: dict[str, bool] = field(default_factory=dict)
    is_testnet: bool = False


class ExchangeError(Exception):
    """Borsa hatasi baz sinifi."""
    def __init__(self, message: str, code: Optional[str] = None, raw: Optional[dict] = None):
        super().__init__(message)
        self.code = code
        self.raw = raw


class AuthenticationError(ExchangeError):
    """Kimlik dogrulama hatasi."""
    pass


class RateLimitError(ExchangeError):
    """Rate limit hatasi."""
    def __init__(self, message: str, retry_after: Optional[float] = None, **kwargs):
        super().__init__(message, **kwargs)
        self.retry_after = retry_after


class InsufficientBalanceError(ExchangeError):
    """Yetersiz bakiye hatasi."""
    pass


class InvalidOrderError(ExchangeError):
    """Gecersiz emir hatasi."""
    pass


class ExchangeUnavailableError(ExchangeError):
    """Borsa erisilemez hatasi."""
    pass


class ExchangeBase(ABC):
    """
    Borsa baz sinifi - Tum borsa adaptorleri bu sinifi extend etmeli.
    
    Bu sinif, borsa-agnostik bir arayuz saglar. Alt siniflar:
    - BinanceTRExchange
    - BinanceGlobalExchange  
    - BybitExchange
    - OKXExchange
    - KrakenExchange
    vb.
    """
    
    def __init__(
        self,
        config: "Config",
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        testnet: bool = False,
        **kwargs
    ):
        self.config = config
        self.api_key = api_key
        self.api_secret = api_secret
        self.testnet = testnet
        self._connected = False
        self._last_ping = None
        
    @property
    @abstractmethod
    def exchange_info(self) -> ExchangeInfo:
        """Borsa meta bilgisi."""
        pass
    
    @property
    def name(self) -> str:
        return self.exchange_info.name
    
    @property
    def is_connected(self) -> bool:
        return self._connected
    
    @abstractmethod
    async def connect(self) -> bool:
        """Borsa ile baglanti kur ve kimlik dogrula."""
        pass
    
    @abstractmethod
    async def disconnect(self) -> None:
        """Baglantiyi kapat."""
        pass
    
    @abstractmethod
    async def ping(self) -> bool:
        """Baglanti kontrolu."""
        pass
    
    @abstractmethod
    async def verify_credentials(self) -> bool:
        """API anahtarlarinin gecerliligini kontrol et."""
        pass
    
    @abstractmethod
    async def get_balances(self, account_type: AccountType = AccountType.SPOT) -> list[Balance]:
        """Tum bakiyeleri getir."""
        pass
    
    @abstractmethod
    async def get_balance(self, asset: str, account_type: AccountType = AccountType.SPOT) -> Optional[Balance]:
        """Tek bir varlik icin bakiye getir."""
        pass
    
    @abstractmethod
    async def get_account_info(self, account_type: AccountType = AccountType.SPOT) -> dict[str, Any]:
        """Hesap bilgisi (izinler, komison oranlari, vb.)."""
        pass
    
    @abstractmethod
    async def get_ticker(self, symbol: str) -> Ticker:
        """Anlik ticker (fiyat) getir."""
        pass
    
    @abstractmethod
    async def get_tickers(self, symbols: Optional[list[str]] = None) -> dict[str, Ticker]:
        """Birden fazla sembol icin ticker getir."""
        pass
    
    @abstractmethod
    async def get_order_book(self, symbol: str, depth: int = 100) -> OrderBook:
        """Order book (derinlik) getir."""
        pass
    
    @abstractmethod
    async def get_klines(
        self,
        symbol: str,
        interval: str,
        limit: int = 100,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[Kline]:
        """Mum (OHLCV) verisi getir."""
        pass
    
    @abstractmethod
    async def get_recent_trades(self, symbol: str, limit: int = 100) -> list[Trade]:
        """Son islemleri getir."""
        pass
    
    @abstractmethod
    async def get_exchange_info(self) -> dict[str, Any]:
        """Borsa kurallari (semboller, filtreler, limitler)."""
        pass
    
    @abstractmethod
    async def place_order(self, order: Order) -> OrderResult:
        """Emir gonder."""
        pass
    
    @abstractmethod
    async def cancel_order(self, symbol: str, order_id: str, client_order_id: Optional[str] = None) -> OrderResult:
        """Emir iptal et."""
        pass
    
    @abstractmethod
    async def cancel_all_orders(self, symbol: Optional[str] = None) -> list[OrderResult]:
        """Tum emirleri iptal et (opsiyonel sembol filtresi ile)."""
        pass
    
    @abstractmethod
    async def get_order(self, symbol: str, order_id: str, client_order_id: Optional[str] = None) -> Optional[Order]:
        """Emir sorgula."""
        pass
    
    @abstractmethod
    async def get_open_orders(self, symbol: Optional[str] = None) -> list[Order]:
        """Acik emirleri getir."""
        pass
    
    @abstractmethod
    async def get_order_history(
        self,
        symbol: Optional[str] = None,
        limit: int = 100,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[Order]:
        """Emir gecmisi getir."""
        pass
    
    @abstractmethod
    async def get_trade_history(
        self,
        symbol: Optional[str] = None,
        limit: int = 100,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None
    ) -> list[Trade]:
        """Islem gecmisi (fill) getir."""
        pass
    
    async def place_oco_order(
        self,
        symbol: str,
        side: OrderSide,
        quantity: Decimal,
        price: Decimal,
        stop_price: Decimal,
        stop_limit_price: Optional[Decimal] = None
    ) -> tuple[OrderResult, OrderResult]:
        """OCO (One-Cancels-Other) emri yerlestir. Varsayilan: desteklenmiyor."""
        raise NotImplementedError(f"{self.name}: OCO orders not supported")
    
    async def subscribe_ticker(self, symbols: list[str], callback) -> str:
        """Ticker stream abonesi ol. Donus: subscription_id."""
        raise NotImplementedError(f"{self.name}: WebSocket not implemented")
    
    async def subscribe_order_book(self, symbol: str, depth: int, callback) -> str:
        """Order book stream abonesi ol."""
        raise NotImplementedError(f"{self.name}: WebSocket not implemented")
    
    async def subscribe_orders(self, callback) -> str:
        """Emir guncelleme stream'i abonesi ol."""
        raise NotImplementedError(f"{self.name}: WebSocket not implemented")
    
    async def unsubscribe(self, subscription_id: str) -> bool:
        """Abone olma iptal."""
        raise NotImplementedError(f"{self.name}: WebSocket not implemented")
    
    def normalize_symbol(self, symbol: str) -> str:
        """Sembolü borsa formatina normalize et."""
        return symbol.upper().replace("/", "").replace("-", "").replace("_", "")
    
    def denormalize_symbol(self, symbol: str) -> str:
        """Borsa formatindan standart formata cevir (orn: BTCUSDT -> BTC/USDT)."""
        return symbol
    
    def normalize_interval(self, interval: str) -> str:
        """Zaman dilimini borsa formatina normalize et."""
        return interval.lower()
    
    def get_server_time(self) -> datetime:
        """Sunucu zamanini getir (senkronizasyon icin)."""
        return datetime.now(timezone.utc)
    
    async def __aenter__(self) -> "ExchangeBase":
        await self.connect()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.disconnect()


class ExchangeRegistry:
    """Borsa adaptorlerini kaydet ve yonet."""
    
    _exchanges: dict[str, type[ExchangeBase]] = {}
    _instances: dict[str, ExchangeBase] = {}
    
    @classmethod
    def register(cls, name: str, exchange_class: type[ExchangeBase]) -> None:
        """Borsa sinifini kaydet."""
        cls._exchanges[name.lower()] = exchange_class
    
    @classmethod
    def get_class(cls, name: str) -> Optional[type[ExchangeBase]]:
        """Kayitli borsa sinifini getir."""
        return cls._exchanges.get(name.lower())
    
    @classmethod
    def create(
        cls,
        name: str,
        config: "Config",
        api_key: Optional[str] = None,
        api_secret: Optional[str] = None,
        testnet: bool = False,
        **kwargs
    ) -> ExchangeBase:
        """Borsa ornegi olustur."""
        exchange_class = cls.get_class(name)
        if not exchange_class:
            raise ValueError(f"Unknown exchange: {name}. Available: {list(cls._exchanges.keys())}")
        instance = exchange_class(config, api_key, api_secret, testnet, **kwargs)
        cls._instances[f"{name}_{id(instance)}"] = instance
        return instance
    
    @classmethod
    def get_instance(cls, key: str) -> Optional[ExchangeBase]:
        """Olusturulan ornek getir."""
        return cls._instances.get(key)
    
    @classmethod
    def list_registered(cls) -> list[str]:
        """Kayitli borsalari listele."""
        return list(cls._exchanges.keys())
    
    @classmethod
    def clear_instances(cls) -> None:
        """Tum ornekleri temizle."""
        cls._instances.clear()


def create_exchange_from_config(config: "Config", exchange_name: str) -> ExchangeBase:
    """Config'den borsa ornegi olustur."""
    from ui.secrets_access import get as get_secret
    
    api_key = get_secret(exchange_name, "api_key")
    api_secret = get_secret(exchange_name, "secret_key")
    testnet = config.get(f"{exchange_name}.testnet", default=False)
    
    return ExchangeRegistry.create(
        exchange_name, config, api_key, api_secret, testnet
    )
