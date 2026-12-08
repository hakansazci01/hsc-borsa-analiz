"""Deterministik, ağ kullanmayan veri/endpoint taklitleri.

pytest çalıştırması HİÇBİR gerçek borsa/WS/ntfy isteği yapmamalı. Bu modül
sadece testlerde kullanılır; üretim koduna asla import edilmez.
"""

from __future__ import annotations

import hashlib
import importlib
from typing import TYPE_CHECKING, Any

import numpy as np
import pandas as pd

if TYPE_CHECKING:
    from collections.abc import Callable


def _symbol_noise(symbol: str, n: int) -> np.ndarray:
    """Sembol başına sabit, tekrarlanabilir idiyosinkratik gürültü."""
    seed = int.from_bytes(hashlib.md5(str(symbol).encode("utf-8")).digest()[:4], "big")
    return np.random.default_rng(seed).normal(0.0, 1.0, n)


def fake_ohlcv(symbol: str, tf: str, limit: int) -> pd.DataFrame:
    """Gerçekçi OHLCV benzeri, tamamen deterministik bar serisi.

    - Her sembol için aynı piyasa faktörü + sembole özel gürültü.
    - ETH, BTC ile yüksek korelasyonlu (korelasyon koruması testi bunu bekler).
    - Diğer coin'ler düşük korelasyonlu.
    - Salınımlı yapı sayesinde RSI/BB tabanlı stratejiler işlem üretir.
    """
    n = max(int(limit), 2)
    # Ortak piyasa faktörü + sembole özel şok. İki kez integre etmek yerine
    # beyaz gürültü kullanıyoruz; böylece EMA50/Fiyat kesişimleri sık olur ve
    # pullback/RSI stratejileri deterministik olarak işlem üretir.
    market = np.random.default_rng(20240101 + n).normal(0.0, 1.0, n)
    wave = np.sin(np.arange(n) / 6.0)
    symbol = str(symbol).upper()
    noise_scale = 0.05 if symbol.startswith("ETH") else 3.0
    if symbol.startswith("BTC"):
        noise_scale = 0.35
    shock = _symbol_noise(symbol, n) * noise_scale
    log_return = market * 0.006 + wave * 0.004 + shock * 0.004
    close = 100.0 * np.exp(np.cumsum(log_return))
    spread = 0.004 + np.abs(shock) * 0.0008
    high = close * (1.0 + spread)
    low = close * (1.0 - spread)
    open_ = np.concatenate(([close[0]], close[:-1]))
    volume = 1_000_000.0 + np.abs(shock) * 100_000.0
    return pd.DataFrame(
        {
            "Open": open_,
            "High": high,
            "Low": low,
            "Close": close,
            "Volume": volume,
        },
        index=pd.RangeIndex(n),
    )


def fake_fetch(symbol: str, tf: str, limit: int = 1000, **_: Any):
    """quant_lab.fetch yerine geçer — asla ağa çıkmaz."""
    return fake_ohlcv(symbol, tf, limit)


def clean_read(path: str, params: Any = None, **kwargs: Any):
    """Okuma isteği taklidi: funding verisi yok, boş veri zarfı."""
    return True, {"code": 0, "data": {}}


def _offline_takvim(setattr):
    """P0-11 — ekonomik takvim ağa çıkmasın: boş + OKUNMUŞ kabul edilir."""
    try:
        from ui import economic_calendar as ec

        setattr(ec, "today_events_checked", lambda: ([], None))
    except Exception:
        pass


def apply_offline_patches(setattr_fn: Callable[[Any, str, Any], None]) -> None:
    """Tüm ağ bağımlılıklarını taklitlerle değiştirir.

    ``setattr_fn`` pytest.monkeypatch.setattr veya run_all._Monkeypatch.setattr
    olabilir; ikisi de geri alma kaydı tutar. Böylece pytest ve bağımsız
    runner aynı offline davranışını kullanır.
    """

    def patch(mod_name: str, attr: str, value: Any) -> None:
        try:
            mod = importlib.import_module(mod_name)
        except Exception:
            return
        if hasattr(mod, attr):
            setattr_fn(mod, attr, value)

    # P0-11 — ekonomik takvim ağa çıkmasın (boş + "okundu" kabul edilir).
    _offline_takvim(setattr_fn)

    patch("ui.quant_lab", "fetch", fake_fetch)

    patch("ui.tr_scalper", "_request", clean_read)
    patch("ui.tr_scalper", "price", lambda symbol: 100.0)
    patch("ui.tr_scalper", "tradeable_pairs", lambda: tuple(
        getattr(importlib.import_module("ui.tr_scalper"), "SYMBOLS", ())))
    patch("ui.tr_scalper", "available_try", lambda: 506.26)

    def _connect(self, max_attempts: int = 3) -> bool:
        import ui.live_feed as lf
        lf.update(connected=True, price=100.0)
        return True

    def _reconnect(self) -> bool:
        import ui.live_feed as lf
        first = self.connect(max_attempts=1)
        lf.update(connected=False)
        second = self.connect(max_attempts=1)
        return bool(first and second)

    try:
        feed = importlib.import_module("ui.live_feed").Feed
        setattr_fn(feed, "connect", _connect)
        setattr_fn(feed, "reconnect_test", _reconnect)
    except Exception:
        pass

    patch("ui.order_flow", "check", lambda s: {"ok": True, "state": "Temiz",
                                               "bid_pct": 55, "spread_pct": 0.02,
                                               "reason": ""})
    patch("ui.whale_guard", "move_5m", lambda s: 0.001)
    patch("ui.safety_guards", "stale_check", lambda sell=False: (True, "Taze (2 sn)"))

    patch("ui.autonomous_ops", "_send", lambda *a, **k: True)
    patch("ui.notify", "send_ntfy", lambda *a, **k: (False, "offline test"))
    patch("ui.broker", "place_live_order",
          lambda *a, **k: {"ok": False, "reason": "offline test"})
