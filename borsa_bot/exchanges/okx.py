"""OKX Exchange Adapter — iskelet (P1).

OKX v5 REST API. Ağ çağrıları şu an NotImplemented; yapı ve meta bilgisi
tam. Gerçek implementasyon CCXT/HTTP ile eklenecek.

HARD RULES: emir YOK varsayılan; canli izin yok.
"""

from __future__ import annotations

from borsa_bot.exchange_base import ExchangeBase, ExchangeInfo, ExchangeUnavailableError


class OKXExchange(ExchangeBase):
    BASE_URL = "https://www.okx.com"
    TESTNET_BASE_URL = "https://www.okx.com"  # OKX demo trading ayrı hesap
    WS_URL = "wss://ws.okx.com:8443/ws/v5/public"

    @property
    def exchange_info(self) -> ExchangeInfo:
        return ExchangeInfo(
            name="okx", display_name="OKX",
            base_url=self.BASE_URL, ws_url=self.WS_URL,
            supported_account_types=[],
            features={"spot": True, "futures": True, "options": True},
        )

    async def connect(self) -> bool:
        raise ExchangeUnavailableError("OKX connector: ag cagrisi henuz implement edilmedi")

    async def disconnect(self) -> None:
        self._connected = False

    async def ping(self) -> bool:
        raise ExchangeUnavailableError("OKX connector: ping implement edilmedi")

    async def verify_credentials(self) -> bool:
        raise ExchangeUnavailableError("OKX connector: kimlik dogrulama implement edilmedi")

    async def get_balances(self, account_type=None):
        raise ExchangeUnavailableError("OKX connector: bakiye implement edilmedi")

    async def get_balance(self, asset, account_type=None):
        raise ExchangeUnavailableError("OKX connector: bakiye implement edilmedi")

    async def get_account_info(self, account_type=None):
        raise ExchangeUnavailableError("OKX connector: hesap bilgisi implement edilmedi")

    async def get_ticker(self, symbol):
        raise ExchangeUnavailableError("OKX connector: ticker implement edilmedi")

    async def get_tickers(self, symbols=None):
        raise ExchangeUnavailableError("OKX connector: tickers implement edilmedi")

    async def get_order_book(self, symbol, depth=100):
        raise ExchangeUnavailableError("OKX connector: order book implement edilmedi")

    async def get_klines(self, symbol, interval, limit=100, start_time=None, end_time=None):
        raise ExchangeUnavailableError("OKX connector: klines implement edilmedi")

    async def get_recent_trades(self, symbol, limit=100):
        raise ExchangeUnavailableError("OKX connector: trades implement edilmedi")

    async def get_exchange_info(self):
        raise ExchangeUnavailableError("OKX connector: exchange info implement edilmedi")

    async def place_order(self, order):
        raise ExchangeUnavailableError("OKX connector: emir implement edilmedi")

    async def cancel_order(self, symbol, order_id, client_order_id=None):
        raise ExchangeUnavailableError("OKX connector: iptal implement edilmedi")

    async def cancel_all_orders(self, symbol=None):
        raise ExchangeUnavailableError("OKX connector: toplu iptal implement edilmedi")

    async def get_order(self, symbol, order_id, client_order_id=None):
        raise ExchangeUnavailableError("OKX connector: emir sorgu implement edilmedi")

    async def get_open_orders(self, symbol=None):
        raise ExchangeUnavailableError("OKX connector: acik emirler implement edilmedi")

    async def get_order_history(self, symbol=None, limit=100, start_time=None, end_time=None):
        raise ExchangeUnavailableError("OKX connector: emir gecmisi implement edilmedi")

    async def get_trade_history(self, symbol=None, limit=100, start_time=None, end_time=None):
        raise ExchangeUnavailableError("OKX connector: islem gecmisi implement edilmedi")

from borsa_bot.exchange_base import ExchangeRegistry
ExchangeRegistry.register("okx", OKXExchange)
