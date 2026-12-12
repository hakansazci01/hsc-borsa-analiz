"""Kraken Exchange Adapter — iskelet (P1)."""

from __future__ import annotations

from borsa_bot.exchange_base import ExchangeBase, ExchangeInfo, ExchangeUnavailableError


class KrakenExchange(ExchangeBase):
    BASE_URL = "https://api.kraken.com"
    TESTNET_BASE_URL = "https://api.kraken.com"
    WS_URL = "wss://ws.kraken.com"

    @property
    def exchange_info(self) -> ExchangeInfo:
        return ExchangeInfo(
            name="kraken", display_name="Kraken",
            base_url=self.BASE_URL, ws_url=self.WS_URL,
            features={"spot": True, "futures": True},
        )

    async def connect(self) -> bool:
        raise ExchangeUnavailableError("Kraken connector: ag cagrisi henuz implement edilmedi")

    async def disconnect(self) -> None:
        self._connected = False

    async def ping(self) -> bool:
        raise ExchangeUnavailableError("Kraken connector: ping implement edilmedi")

    async def verify_credentials(self) -> bool:
        raise ExchangeUnavailableError("Kraken connector: kimlik dogrulama implement edilmedi")

    async def get_balances(self, account_type=None):
        raise ExchangeUnavailableError("Kraken connector: bakiye implement edilmedi")

    async def get_balance(self, asset, account_type=None):
        raise ExchangeUnavailableError("Kraken connector: bakiye implement edilmedi")

    async def get_account_info(self, account_type=None):
        raise ExchangeUnavailableError("Kraken connector: hesap bilgisi implement edilmedi")

    async def get_ticker(self, symbol):
        raise ExchangeUnavailableError("Kraken connector: ticker implement edilmedi")

    async def get_tickers(self, symbols=None):
        raise ExchangeUnavailableError("Kraken connector: tickers implement edilmedi")

    async def get_order_book(self, symbol, depth=100):
        raise ExchangeUnavailableError("Kraken connector: order book implement edilmedi")

    async def get_klines(self, symbol, interval, limit=100, start_time=None, end_time=None):
        raise ExchangeUnavailableError("Kraken connector: klines implement edilmedi")

    async def get_recent_trades(self, symbol, limit=100):
        raise ExchangeUnavailableError("Kraken connector: trades implement edilmedi")

    async def get_exchange_info(self):
        raise ExchangeUnavailableError("Kraken connector: exchange info implement edilmedi")

    async def place_order(self, order):
        raise ExchangeUnavailableError("Kraken connector: emir implement edilmedi")

    async def cancel_order(self, symbol, order_id, client_order_id=None):
        raise ExchangeUnavailableError("Kraken connector: iptal implement edilmedi")

    async def cancel_all_orders(self, symbol=None):
        raise ExchangeUnavailableError("Kraken connector: toplu iptal implement edilmedi")

    async def get_order(self, symbol, order_id, client_order_id=None):
        raise ExchangeUnavailableError("Kraken connector: emir sorgu implement edilmedi")

    async def get_open_orders(self, symbol=None):
        raise ExchangeUnavailableError("Kraken connector: acik emirler implement edilmedi")

    async def get_order_history(self, symbol=None, limit=100, start_time=None, end_time=None):
        raise ExchangeUnavailableError("Kraken connector: emir gecmisi implement edilmedi")

    async def get_trade_history(self, symbol=None, limit=100, start_time=None, end_time=None):
        raise ExchangeUnavailableError("Kraken connector: islem gecmisi implement edilmedi")

from borsa_bot.exchange_base import ExchangeRegistry
ExchangeRegistry.register("kraken", KrakenExchange)
