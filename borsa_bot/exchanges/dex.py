"""DEX Connector iskeleti — Uniswap/PancakeSwap via 1inch (P2)."""

from __future__ import annotations

from borsa_bot.exchange_base import ExchangeBase, ExchangeInfo, ExchangeUnavailableError


class DEXExchange(ExchangeBase):
    BASE_URL = "https://api.1inch.dev"

    @property
    def exchange_info(self) -> ExchangeInfo:
        return ExchangeInfo(
            name="dex", display_name="DEX (1inch)",
            base_url=self.BASE_URL,
            features={"spot": True, "swap": True},
        )

    async def connect(self) -> bool:
        raise ExchangeUnavailableError("DEX connector: ag cagrisi henuz implement edilmedi")

    async def disconnect(self) -> None:
        self._connected = False

    async def ping(self) -> bool:
        raise ExchangeUnavailableError("DEX connector: ping implement edilmedi")

    async def verify_credentials(self) -> bool:
        return True

    async def get_balances(self, account_type=None):
        raise ExchangeUnavailableError("DEX connector: bakiye implement edilmedi")

    async def get_balance(self, asset, account_type=None):
        raise ExchangeUnavailableError("DEX connector: bakiye implement edilmedi")

    async def get_account_info(self, account_type=None):
        raise ExchangeUnavailableError("DEX connector: hesap bilgisi implement edilmedi")

    async def get_ticker(self, symbol):
        raise ExchangeUnavailableError("DEX connector: ticker implement edilmedi")

    async def get_tickers(self, symbols=None):
        raise ExchangeUnavailableError("DEX connector: tickers implement edilmedi")

    async def get_order_book(self, symbol, depth=100):
        raise ExchangeUnavailableError("DEX connector: order book implement edilmedi")

    async def get_klines(self, symbol, interval, limit=100, start_time=None, end_time=None):
        raise ExchangeUnavailableError("DEX connector: klines implement edilmedi")

    async def get_recent_trades(self, symbol, limit=100):
        raise ExchangeUnavailableError("DEX connector: trades implement edilmedi")

    async def get_exchange_info(self):
        raise ExchangeUnavailableError("DEX connector: exchange info implement edilmedi")

    async def place_order(self, order):
        raise ExchangeUnavailableError("DEX connector: swap implement edilmedi")

    async def cancel_order(self, symbol, order_id, client_order_id=None):
        raise ExchangeUnavailableError("DEX connector: iptal implement edilmedi")

    async def cancel_all_orders(self, symbol=None):
        raise ExchangeUnavailableError("DEX connector: toplu iptal implement edilmedi")

    async def get_order(self, symbol, order_id, client_order_id=None):
        raise ExchangeUnavailableError("DEX connector: emir sorgu implement edilmedi")

    async def get_open_orders(self, symbol=None):
        return []

    async def get_order_history(self, symbol=None, limit=100, start_time=None, end_time=None):
        return []

    async def get_trade_history(self, symbol=None, limit=100, start_time=None, end_time=None):
        return []

from borsa_bot.exchange_base import ExchangeRegistry
ExchangeRegistry.register("dex", DEXExchange)
