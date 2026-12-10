import sys
p = r'C:/Users/hakan/OneDrive/Desktop/al sat boto/borsa_bot/exchanges/binance_global.py'
c = open(p, 'r', encoding='utf-8').read()
c = c.replace('BinanceTRExchange', 'BinanceGlobalExchange')
c = c.replace('binance_tr', 'binance_global')
c = c.replace('Binance TR', 'Binance Global')
c = c.replace('www.binance.tr', 'api.binance.com')
c = c.replace('api.binance.me', 'api.binance.com')
c = c.replace('BASE_URL = \
https://www.binance.tr\', 'BASE_URL = \https://api.binance.com\')
c = c.replace('KLINES_BASE = \https://www.binance.tr/open/v1\', 'KLINES_BASE = \https://api.binance.com/api/v3\')
c = c.replace('DEPTH_BASE = \https://api.binance.me/api/v3\', 'DEPTH_BASE = \https://api.binance.com/api/v3\')
c = c.replace('self.BASE_URL = \https://www.binance.tr\', 'self.BASE_URL = \https://api.binance.com\')
c = c.replace('self.KLINES_BASE = \https://www.binance.tr/open/v1\', 'self.KLINES_BASE = \https://api.binance.com/api/v3\')
c = c.replace('self.DEPTH_BASE = \https://api.binance.me/api/v3\', 'self.DEPTH_BASE = \https://api.binance.com/api/v3\')
open(p, 'w', encoding='utf-8').write(c)
print('Done 1')
