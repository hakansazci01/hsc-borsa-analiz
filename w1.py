import sys
sys.path.insert(0, r'C:/Users/hakan/OneDrive/Desktop/al sat boto')
path = r'C:/Users/hakan/OneDrive/Desktop/al sat boto/borsa_bot/exchanges/binance_global.py'
with open(path, 'w', encoding='utf-8') as f:
    f.write('#!/usr/bin/env python3\n')
    f.write('class BinanceGlobalExchange:\n pass\n')
print('ok')
