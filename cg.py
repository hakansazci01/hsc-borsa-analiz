import sys
path = r'C:/Users/hakan/OneDrive/Desktop/al sat boto/borsa_bot/exchanges/binance_global.py'
content = open(path, 'r', encoding='utf-8').read()
content = content.replace('BinanceTRExchange', 'BinanceGlobalExchange')
content = content.replace('binance_tr', 'binance_global')
content = content.replace('Binance TR', 'Binance Global')
content = content.replace('www.binance.tr', 'api.binance.com')
content = content.replace('api.binance.me', 'api.binance.com')
content = content.replace('BASE_URL = \
https://www.binance.tr\', 'BASE_URL = \https://api.binance.com\')
content = content.replace('KLINES_BASE = \https://www.binance.tr/open/v1\', 'KLINES_BASE = \https://api.binance.com/api/v3\')
content = content.replace('DEPTH_BASE = \https://api.binance.me/api/v3\', 'DEPTH_BASE = \https://api.binance.com/api/v3\')
content = content.replace('self.BASE_URL = \https://www.binance.tr\', 'self.BASE_URL = \https://api.binance.com\')
content = content.replace('self.KLINES_BASE = \https://www.binance.tr/open/v1\', 'self.KLINES_BASE = \https://api.binance.com/api/v3\')
content = content.replace('self.DEPTH_BASE = \https://api.binance.me/api/v3\', 'self.DEPTH_BASE = \https://api.binance.com/api/v3\')
open(path, 'w', encoding='utf-8').write(content)
print('Done 1')
