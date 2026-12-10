import sys
sys.path.insert(0, 'C:/Users/hakan/OneDrive/Desktop/al sat boto')

with open('C:/Users/hakan/OneDrive/Desktop/al sat boto/borsa_bot/exchanges/binance_tr.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Simple replacements
replacements = [
    ('BinanceTRExchange', 'BinanceGlobalExchange'),
    ('binance_tr', 'binance_global'),
    ('Binance TR', 'Binance Global'),
    ('www.binance.tr', 'api.binance.com'),
    ('api.binance.me', 'api.binance.com'),
    ('BASE_URL = \
https://www.binance.tr\', 'BASE_URL = \https://api.binance.com\'),
    ('KLINES_BASE = \https://www.binance.tr/open/v1\', 'KLINES_BASE = \https://api.binance.com/api/v3\'),
    ('DEPTH_BASE = \https://api.binance.me/api/v3\', 'DEPTH_BASE = \https://api.binance.com/api/v3\'),
]

for old, new in replacements:
    content = content.replace(old, new)

# Add futures methods before ExchangeRegistry
futures_code = '''
    async def get_futures_balances(self):
        ok, data = self._request(\/fapi/v2/balance\, signed=True, account_type=AccountType.FUTURES)
        if not ok:
            return []
        from decimal import Decimal
        from borsa_bot.exchange_base import Balance
        balances = []
        for a in data:
            free = float(a.get(\availableBalance\, 0) or 0)
            locked = float(a.get(\balance\, 0) or 0) - free
            if free > 0 or locked > 0:
                balances.append(Balance(
                    asset=a.get(\asset\),
                    free=Decimal(str(free)),
                    locked=Decimal(str(locked)),
                ))
        return balances

    async def get_futures_klines(self, symbol, interval, limit=100, start_time=None, end_time=None):
        sym = self._symbol(symbol)
        params = {\symbol\: sym, \interval\: interval, \limit\: limit}
        if start_time:
            params[\startTime\] = int(start_time.timestamp() * 1000)
        if end_time:
            params[\endTime\] = int(end_time.timestamp() * 1000)
        ok, data = self._request(\/fapi/v1/klines\, params=params, account_type=AccountType.FUTURES)
        if not ok:
            return []
        from borsa_bot.exchange_base import Kline
        from datetime import datetime, timezone
        from decimal import Decimal
        klines = []
        for row in data:
            klines.append(Kline(
                symbol=sym,
                interval=interval,
                open_time=datetime.fromtimestamp(row[0] / 1000, tz=timezone.utc),
                close_time=datetime.fromtimestamp(row[6] / 1000, tz=timezone.utc),
                open=Decimal(str(row[1])),
                high=Decimal(str(row[2])),
                low=Decimal(str(row[3])),
                close=Decimal(str(row[4])),
                volume=Decimal(str(row[5])),
                quote_volume=Decimal(str(row[7])),
                trades=row[8],
                taker_buy_volume=Decimal(str(row[9])),
                taker_buy_quote_volume=Decimal(str(row[10])),
                source=\binance_global_futures\
            ))
        return klines
'''

lines = content.split('\n')
for i, line in enumerate(lines):
    if 'ExchangeRegistry.register' in line:
        lines.insert(i, futures_code)
        break

content = '\n'.join(lines)

# Update register lines
content = content.replace('ExchangeRegistry.register(\binance_tr\, BinanceTRExchange)', '')
content = content.replace('ExchangeRegistry.register(\binancetr\, BinanceTRExchange)', '')
content = content.replace('# Register the exchange', '# Register the exchange\nExchangeRegistry.register(\binance_global\, BinanceGlobalExchange)\nExchangeRegistry.register(\binance\, BinanceGlobalExchange)')

with open('C:/Users/hakan/OneDrive/Desktop/al sat boto/borsa_bot/exchanges/binance_global.py', 'w', encoding='utf-8') as f:
    f.write(content)

print('binance_global.py created successfully')

