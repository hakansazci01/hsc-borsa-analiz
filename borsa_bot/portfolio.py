"""
Kagit para (paper trading) portfoy durumu takibi.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Position:
    symbol: str
    qty: float
    entry_price: float
    stop_price: float
    target_price: float


@dataclass
class Portfolio:
    initial_capital: float
    cash: float = field(init=False)
    positions: dict[str, Position] = field(default_factory=dict)
    trades: list[dict[str, Any]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.cash = self.initial_capital

    def equity(self, current_prices: dict[str, float]) -> float:
        pos_value = sum(
            p.qty * current_prices.get(p.symbol, p.entry_price)
            for p in self.positions.values()
        )
        return self.cash + pos_value

    def can_open(self, symbol: Any, max_positions: int) -> bool:
        """Yeni pozisyon açılabilir mi? ``Sinyal`` verilirse sözleşme doğrulanır."""
        if not isinstance(symbol, str):
            from ui import sinyal_sozlesmesi as ss

            symbol = ss.dogrula_ve_al(symbol).symbol   # P0-19: tipli giriş
        if symbol in self.positions:
            return False
        return len(self.positions) < max_positions

    def niyet_kontrol(self, sinyal: Any, max_positions: int, *,
                      max_yas_sec: float | None = None,
                      simdi: float | None = None) -> dict[str, Any]:
        """P0-19 — Zincirin PORTFÖY adımı: sözleşmeyi doğrula, sonra karar ver.

        Sözleşmeye uymayan sinyal alanının ret koduyla RED; karar sırasında
        sinyalin hiçbir alanı DEĞİŞTİRİLMEZ. Ret denetime yazılır.
        """
        from ui import sinyal_sozlesmesi as ss

        try:
            temiz = ss.dogrula_ve_al(sinyal, max_yas_sec=max_yas_sec,
                                     simdi=simdi)
        except ss.SozlesmeIhlali as exc:
            karar = {**exc.as_dict(), "symbol": ""}
            ss.denetime_yaz(karar, kaynak="portfolio.niyet_kontrol")
            return karar
        if not self.can_open(temiz.symbol, max_positions):
            karar = {"ok": False, "reason_code": "pozisyon_limiti",
                     "kategori": "portfoy", "alan": "symbol",
                     "mesaj": f"{temiz.symbol} zaten açık ya da limit dolu",
                     "symbol": temiz.symbol, "sinyal": temiz}
            ss.denetime_yaz(karar, kaynak="portfolio.niyet_kontrol")
            return karar
        return {"ok": True, "reason_code": "gecerli", "kategori": "",
                "alan": "", "mesaj": "", "symbol": temiz.symbol,
                "sinyal": temiz}
