import sys
sys.path.insert(0, r'C:/Users/hakan/OneDrive/Desktop/al sat boto')
path = r'C:/Users/hakan/OneDrive/Desktop/al sat boto/borsa_bot/exchanges/binance_global.py'
content = open(r'C:/Users/hakan/OneDrive/Desktop/al sat boto/borsa_bot/exchanges/binance_tr.py', 'r', encoding='utf-8').read()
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
futures_addition = '\n    FUTURES_BASE = \https://fapi.binance.com\\n    COIN_FUTURES_BASE = \https://dapi.binance.com\\n'
content = content.replace('CLOCK_TOLERANCE_MS = 5000', 'CLOCK_TOLERANCE_MS = 5000' + futures_addition)
content = content.replace('ExchangeRegistry.register(\binance_tr\, BinanceTRExchange)', '')
content = content.replace('ExchangeRegistry.register(\binancetr\, BinanceTRExchange)', '')
content = content.replace('# Register the exchange', '# Register the exchange\nExchangeRegistry.register(\binance_global\, BinanceGlobalExchange)\nExchangeRegistry.register(\binance\, BinanceGlobalExchange)')
with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Done')
