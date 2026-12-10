import sys
sys.path.insert(0, r'C:/Users/hakan/OneDrive/Desktop/al sat boto')
path = r'C:/Users/hakan/OneDrive/Desktop/al sat boto/borsa_bot/exchanges/binance_global.py'
with open(path, 'w', encoding='utf-8') as f:
    f.write('#!/usr/bin/env python3\n')
    f.write('\
\\\n)
    f.write(Binance
Global
Exchange
Adapter
-
Spot
+
Futures
support.\n)
    f.write(\\\\n\n')
    f.write('from __future__ import annotations\n\n')
    f.write('import time\nimport urllib.error\nimport urllib.parse\nimport urllib.request\n')
    f.write('from datetime import datetime, timezone\nfrom decimal import Decimal\n')
    f.write('from typing import TYPE_CHECKING, Any, Optional\n\n')
    f.write('from borsa_bot.config import Config\n')
    f.write('from borsa_bot.exchange_base import (\n')
    f.write('    AccountType, Balance, ExchangeBase, ExchangeInfo, ExchangeRegistry,\n')
    f.write('    ExchangeUnavailableError, Kline, Order, OrderBook, OrderBookEntry,\n')
    f.write('    OrderResult, OrderSide, OrderType, Ticker, Trade,\n')
    f.write(')\n\n')
    f.write('if TYPE_CHECKING: pass\n\n\n')
    f.write('class BinanceGlobalExchange(ExchangeBase):\n')
    f.write('    BASE_URL = \https://api.binance.com\\n')
    f.write('    FUTURES_BASE = \https://fapi.binance.com\\n')
    f.write('    COIN_FUTURES_BASE = \https://dapi.binance.com\\n')
    f.write('    CLOCK_TOLERANCE_MS = 5000\n')
    f.write('    _clock_blocked = False\n\n')
    f.write('    def __init__(self, config, api_key=None, api_secret=None, testnet=False, **kwargs):\n')
    f.write('        super().__init__(config, api_key, api_secret, testnet, **kwargs)\n')
    f.write('        self._armed = False\n')
    f.write('        if testnet:\n')
    f.write('            self.BASE_URL = \https://testnet.binance.vision\\n')
    f.write('            self.FUTURES_BASE = \https://testnet.binancefuture.com\\n')
    f.write('            self.COIN_FUTURES_BASE = \https://testnet.binancefuture.com\\n\n')
    f.write('    @property\n')
    f.write('    def exchange_info(self):\n')
    f.write('        return ExchangeInfo(\n')
    f.write('            name=\binance_global\, display_name=\Binance
Global\, base_url=self.BASE_URL,\n')
    f.write('            ws_url=\wss://stream.binance.com:9443/ws\, supported_symbols=[],\n')
    f.write('            supported_intervals=[\1m\,\3m\,\5m\,\15m\,\30m\,\1h\,\2h\,\4h\,\6h\,\8h\,\12h\,\1d\,\3d\,\1w\,\1M\],\n')
    f.write('            supported_order_types=[OrderType.MARKET,OrderType.LIMIT,OrderType.STOP_LOSS,OrderType.STOP_LOSS_LIMIT,OrderType.TAKE_PROFIT,OrderType.TAKE_PROFIT_LIMIT,OrderType.OCO],\n')
    f.write('            supported_account_types=[AccountType.SPOT,AccountType.FUTURES],\n')
    f.write('            rate_limits={\weight\:1200,\orders\:50},\n')
    f.write('            features={\spot\:True,\margin\:True,\futures\:True,\options\:False,\oco\:True,\webSocket\:True},\n')
    f.write('            is_testnet=self.testnet\n')
    f.write('        )\n')
print('Part 1 done')
