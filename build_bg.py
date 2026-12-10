f = open('C:/Users/hakan/OneDrive/Desktop/al sat boto/borsa_bot/exchanges/binance_global.py', 'w')
f.write('#!/usr/bin/env python3\n')
f.write('\
\\\nBinance
Global
Exchange
Adapter
-
Spot
+
Futures
support.\n\\\\n\n')
f.write('from __future__ import annotations\n\n')
f.write('import time\nimport urllib.error\nimport urllib.parse\nimport urllib.request\n')
f.write('from datetime import datetime, timezone\n')
f.write('from decimal import Decimal\n')
f.write('from typing import TYPE_CHECKING, Any, Optional\n\n')
f.write('from borsa_bot.config import Config\n')
f.write('from borsa_bot.exchange_base import (\n')
f.write('    AccountType, Balance, ExchangeBase, ExchangeInfo, ExchangeRegistry,\n')
f.write('    ExchangeUnavailableError, Kline, Order, OrderBook, OrderBookEntry,\n')
f.write('    OrderResult, OrderSide, OrderType, Ticker, Trade,\n')
f.write(')\n\n')
f.write('if TYPE_CHECKING: pass\n\n\n')
f.write('class BinanceGlobalExchange(ExchangeBase):\n')
f.write('    BASE_URL = \
https://api.binance.com\\n')
f.write('    FUTURES_BASE = \
https://fapi.binance.com\\n')
f.write('    COIN_FUTURES_BASE = \
https://dapi.binance.com\\n')
f.write('    CLOCK_TOLERANCE_MS = 5000\n')
f.write('    _clock_blocked = False\n\n')
f.write('    def __init__(self, config, api_key=None, api_secret=None, testnet=False, **kwargs):\n')
f.write('        super().__init__(config, api_key, api_secret, testnet, **kwargs)\n')
f.write('        self._armed = False\n')
f.write('        if testnet:\n')
f.write('            self.BASE_URL = \
https://testnet.binance.vision\\n')
f.write('            self.FUTURES_BASE = \
https://testnet.binancefuture.com\\n')
f.write('            self.COIN_FUTURES_BASE = \
https://testnet.binancefuture.com\\n\n')
f.write('    @property\n')
f.write('    def exchange_info(self):\n')
f.write('        return ExchangeInfo(\n')
f.write('            name=\
binance_global\, display_name=\Binance
Global\, base_url=self.BASE_URL,\n')
f.write('            ws_url=\
wss://stream.binance.com:9443/ws\, supported_symbols=[],\n')
f.write('            supported_intervals=[\
1m\,\3m\,\5m\,\15m\,\30m\,\1h\,\2h\,\4h\,\6h\,\8h\,\12h\,\1d\,\3d\,\1w\,\1M\],\n')
f.write('            supported_order_types=[OrderType.MARKET,OrderType.LIMIT,OrderType.STOP_LOSS,OrderType.STOP_LOSS_LIMIT,OrderType.TAKE_PROFIT,OrderType.TAKE_PROFIT_LIMIT,OrderType.OCO],\n')
f.write('            supported_account_types=[AccountType.SPOT,AccountType.FUTURES],\n')
f.write('            rate_limits={\
weight\:1200,\orders\:50},\n')
f.write('            features={\
spot\:True,\margin\:True,\futures\:True,\options\:False,\oco\:True,\webSocket\:True},\n')
f.write('            is_testnet=self.testnet\n')
f.write('        )\n')
f.close()
print('Part 1 done')
"""
Binance
Global
Exchange
Adapter
-
Spot
+
Futures
support.
"""

from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Optional

from borsa_bot.config import Config
from borsa_bot.exchange_base import (
    AccountType, Balance, ExchangeBase, ExchangeInfo, ExchangeRegistry,
    ExchangeUnavailableError, Kline, Order, OrderBook, OrderBookEntry,
    OrderResult, OrderSide, OrderType, Ticker, Trade,
)

if TYPE_CHECKING: pass


class BinanceGlobalExchange(ExchangeBase):
    BASE_URL = "https://api.binance.com"
    FUTURES_BASE = "https://fapi.binance.com"
    COIN_FUTURES_BASE = "https://dapi.binance.com"
    CLOCK_TOLERANCE_MS = 5000
    _clock_blocked = False

    def __init__(self, config, api_key=None, api_secret=None, testnet=False, **kwargs):
        super().__init__(config, api_key, api_secret, testnet, **kwargs)
        self._armed = False
        if testnet:
            self.BASE_URL = "https://testnet.binance.vision"
            self.FUTURES_BASE = "https://testnet.binancefuture.com"
            self.COIN_FUTURES_BASE = "https://testnet.binancefuture.com"

    @property
    def exchange_info(self):
        return ExchangeInfo(
            name="binance_global", display_name="Binance Global", base_url=self.BASE_URL,
            ws_url="wss://stream.binance.com:9443/ws", supported_symbols=[],
            supported_intervals=["1m","3m","5m","15m","30m","1h","2h","4h","6h","8h","12h","1d","3d","1w","1M"],
            supported_order_types=[OrderType.MARKET,OrderType.LIMIT,OrderType.STOP_LOSS,OrderType.STOP_LOSS_LIMIT,OrderType.TAKE_PROFIT,OrderType.TAKE_PROFIT_LIMIT,OrderType.OCO],
            supported_account_types=[AccountType.SPOT,AccountType.FUTURES],
            rate_limits={"weight":1200,"orders":50},
            features={"spot":True,"margin":True,"futures":True,"options":False,"oco":True,"webSocket":True},
            is_testnet=self.testnet
        )
"""
Binance
Global
Exchange
Adapter
-
Spot
+
Futures
support.
"""

from __future__ import annotations

import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from decimal import Decimal
from typing import TYPE_CHECKING, Any, Optional

from borsa_bot.config import Config
from borsa_bot.exchange_base import (
    AccountType, Balance, ExchangeBase, ExchangeInfo, ExchangeRegistry,
    ExchangeUnavailableError, Kline, Order, OrderBook, OrderBookEntry,
    OrderResult, OrderSide, OrderType, Ticker, Trade,
)

if TYPE_CHECKING: pass


class BinanceGlobalExchange(ExchangeBase):
    BASE_URL = "https://api.binance.com"
    FUTURES_BASE = "https://fapi.binance.com"
    COIN_FUTURES_BASE = "https://dapi.binance.com"
    CLOCK_TOLERANCE_MS = 5000
    _clock_blocked = False

    def __init__(self, config, api_key=None, api_secret=None, testnet=False, **kwargs):
        super().__init__(config, api_key, api_secret, testnet, **kwargs)
        self._armed = False
        if testnet:
            self.BASE_URL = "https://testnet.binance.vision"
            self.FUTURES_BASE = "https://testnet.binancefuture.com"
            self.COIN_FUTURES_BASE = "https://testnet.binancefuture.com"

    @property
    def exchange_info(self):
        return ExchangeInfo(
            name="binance_global", display_name="Binance Global", base_url=self.BASE_URL,
            ws_url="wss://stream.binance.com:9443/ws", supported_symbols=[],
            supported_intervals=["1m","3m","5m","15m","30m","1h","2h","4h","6h","8h","12h","1d","3d","1w","1M"],
            supported_order_types=[OrderType.MARKET,OrderType.LIMIT,OrderType.STOP_LOSS,OrderType.STOP_LOSS_LIMIT,OrderType.TAKE_PROFIT,OrderType.TAKE_PROFIT_LIMIT,OrderType.OCO],
            supported_account_types=[AccountType.SPOT,AccountType.FUTURES],
            rate_limits={"weight":1200,"orders":50},
            features={"spot":True,"margin":True,"futures":True,"options":False,"oco":True,"webSocket":True},
            is_testnet=self.testnet
        )
