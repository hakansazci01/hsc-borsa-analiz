"""Backtest–paper paritesi: TEK karar + TEK dolum/maliyet hattı.

- Karar: `ui.quant_lab.signal_series` / `signal_at` (tr_scalper.signal de bunu kullanır).
- Dolum + komisyon/kayma/makas: `borsa_bot.backtest` ortak fonksiyonları.
- Yürütme döngüsü: `borsa_bot.backtest.run_backtest` (tek motor).
- Paper yol: aynı motor `paper=` kancasıyla `paper_engine.calistir`'e gerçek
  dolum yazdırır; test iki trade listesini 1e-9 toleransla karşılaştırır.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from ui import quant_lab

ROOT = Path(__file__).resolve().parent.parent
VERI_DOSYASI = ROOT / "results" / "THYAO_IS_2y_1d_yfinance.csv"
SEMBOL = "THYAO.IS"


def veri_yukle(yol: Path | str | None = None) -> pd.DataFrame:
    """Sabit gerçek mum verisi (results/ altındaki dosya)."""
    p = Path(yol) if yol is not None else VERI_DOSYASI
    df = pd.read_csv(p)
    df["Date"] = pd.to_datetime(df["Date"], utc=True)
    return df.set_index("Date")


def _cfg(*, initial_capital: float, position_size_pct: float,
         commission_pct: float, slippage_pct: float, spread_pct: float,
         stop_loss_pct: float, take_profit_pct: float, symbol: str) -> dict[str, Any]:
    return {
        "symbol": symbol,
        "backtest": {"execution": "next_close"},
        "risk": {
            "initial_capital": float(initial_capital),
            "position_size_pct": float(position_size_pct),
            "commission_pct": float(commission_pct),
            "slippage_pct": float(slippage_pct),
            "spread_pct": float(spread_pct),
            "stop_loss_pct": float(stop_loss_pct),
            "take_profit_pct": float(take_profit_pct),
            "max_positions": 1,
        },
    }


def hazirla(frame: pd.DataFrame, *, kind: str = "pullback",
            p: tuple[Any, ...] = (50,), start_idx: int | None = 60,
            atr_mult: float = quant_lab.ATR_MULT,
            atr_stop: bool = True,
            maxhold: int = 30,
            commission_pct: float = quant_lab.FEE,
            slippage_pct: float = 0.0,
            spread_pct: float = 0.0,
            initial_capital: float = 1_000_000.0,
            position_size_pct: float = 0.9,
            stop_loss_pct: float = 0.0,
            take_profit_pct: float = 0.0,
            signals_override: list[Any] | None = None,
            symbol: str = SEMBOL) -> dict[str, Any]:
    """Tek ortak plan: sinyal serisi, stop fiyatları ve motor config'i."""
    n = len(frame)
    if signals_override is not None:
        override = []
        for x in signals_override:
            token = str(x).strip().upper()
            if token in ("BUY", "STRONG_BUY", "AL", "TRUE", "1") or x is True:
                override.append("BUY")
            elif token in ("SELL", "STRONG_SELL", "SAT") or x is False:
                # bool False = nötr; string SAT/SELL satış
                override.append("SELL" if isinstance(x, str) else "NEUTRAL")
            else:
                override.append("NEUTRAL")
        override += ["NEUTRAL"] * max(n - len(override), 0)
    else:
        override = quant_lab.signal_series(frame, kind, p)
    start = max(min(start_idx if start_idx is not None else 60, n - 1), 0)
    sigs = ["NEUTRAL" if i < start else override[i] for i in range(n)]
    stop_prices = None
    if atr_stop:
        atr = quant_lab.atr_series(frame)
        close = frame["Close"]
        stop_prices = []
        for k in range(n):
            val = float(atr.iloc[k]) if k < len(atr) else 0.0
            if val > 0:
                stop_prices.append(float(close.iloc[k]) - float(atr_mult) * val)
            else:
                stop_prices.append(0.0)
    cfg = _cfg(initial_capital=initial_capital,
               position_size_pct=position_size_pct,
               commission_pct=commission_pct,
               slippage_pct=slippage_pct, spread_pct=spread_pct,
               stop_loss_pct=stop_loss_pct,
               take_profit_pct=take_profit_pct, symbol=symbol)
    return {"cfg": cfg, "signals": sigs, "stop_prices": stop_prices,
            "max_hold": maxhold}


def _islemler(trades: list[dict[str, Any]], symbol: str) -> list[dict[str, Any]]:
    """ENTRY/EXIT kayıtlarını tur bazlı işlem listesine çevir (tam fiyat)."""
    entries = [t for t in trades if t.get("type") == "ENTRY"]
    exits = [t for t in trades if t.get("type") == "EXIT"]
    out = []
    for e, x in zip(entries, exits):
        ec = float(e.get("commission") or 0.0)
        xc = float(x.get("commission") or 0.0)
        out.append({
            "symbol": symbol,
            "side": "BUY",
            "entry_date": str(e.get("date")),
            "exit_date": str(x.get("date")),
            "entry_price": float(e.get("price_exact", e.get("price"))),
            "exit_price": float(x.get("price_exact", x.get("price"))),
            "qty": float(e.get("qty") or 0.0),
            "commission": ec + xc,
            "entry_commission": ec,
            "exit_commission": xc,
            "reason": str(x.get("reason") or ""),
        })
    return out


def backtest_yolu(frame: pd.DataFrame, plan: dict[str, Any],
                  symbol: str = SEMBOL) -> dict[str, Any]:
    """Backtest motoru yolu (paper kancası yok)."""
    from borsa_bot.backtest import run_backtest

    res = run_backtest(
        frame, plan["cfg"], signals_override=plan["signals"],
        stop_prices=plan["stop_prices"], max_hold=plan["max_hold"],
    )
    return {"trades": _islemler(res.get("trades", []), symbol),
            "result": res}


def paper_yolu(frame: pd.DataFrame, plan: dict[str, Any], *,
               username: str = "parite", symbol: str = SEMBOL) -> dict[str, Any]:
    """Paper/karar yolu: aynı motor + aynı sinyal, dolumlar paper_engine'de."""
    from borsa_bot.backtest import run_backtest
    try:
        from app.services import paper_engine as pe
    except Exception:
        from backend.app.services import paper_engine as pe

    res = run_backtest(
        frame, plan["cfg"], signals_override=plan["signals"],
        stop_prices=plan["stop_prices"], max_hold=plan["max_hold"],
        paper={"username": username, "symbol": symbol,
               "initial_capital": plan["cfg"]["risk"]["initial_capital"],
               "simdi": 1_800_000_000.0},
    )
    fills = pe.dolumlar(username)
    out: list[dict[str, Any]] = []
    acik: dict[str, Any] | None = None
    for f in fills:
        if str(f.get("side")) == "BUY":
            acik = f
            continue
        if acik is None:
            raise RuntimeError("paper satışı açık alış olmadan geldi")
        ec = float(acik.get("commission") or 0.0)
        xc = float(f.get("commission") or 0.0)
        out.append({
            "symbol": str(f.get("symbol") or symbol),
            "side": "BUY",
            "entry_date": str(acik.get("bar_time") or ""),
            "exit_date": str(f.get("bar_time") or ""),
            "entry_price": float(acik.get("price_exact", acik.get("price"))),
            "exit_price": float(f.get("price_exact", f.get("price"))),
            "qty": float(acik.get("qty") or 0.0),
            "commission": ec + xc,
            "entry_commission": ec,
            "exit_commission": xc,
            "reason": str(f.get("reason") or ""),
        })
        acik = None
    return {"trades": out, "fills": fills, "result": res,
            "kasa": pe.ozet(username)}


def karsilastir(backtest: list[dict[str, Any]],
                paper: list[dict[str, Any]], tol: float = 1e-9) -> dict[str, Any]:
    """İki işlem listesini karşılaştır; fark varsa alanı ve kaynağını raporla."""
    farklar: list[dict[str, Any]] = []
    if len(backtest) != len(paper):
        farklar.append({"alan": "islem_sayisi", "backtest": len(backtest),
                        "paper": len(paper), "kaynak": "sinyal/bar"})
    for i, (a, b) in enumerate(zip(backtest, paper)):
        for k in ("symbol", "side", "entry_date", "exit_date", "reason"):
            if a.get(k) != b.get(k):
                farklar.append({"islem": i, "alan": k, "backtest": a.get(k),
                                "paper": b.get(k),
                                "kaynak": "bar kapanışı/zaman dilimi"})
        for k in ("entry_price", "exit_price", "qty", "commission",
                  "entry_commission", "exit_commission"):
            av, bv = float(a.get(k) or 0), float(b.get(k) or 0)
            if abs(av - bv) > tol:
                kaynak = ("komisyon" if "commission" in k else
                          "emir fiyatı/yuvarlama" if "price" in k else
                          "yuvarlama")
                farklar.append({"islem": i, "alan": k, "backtest": av,
                                "paper": bv, "fark": av - bv,
                                "kaynak": kaynak})
    return {"esit": not farklar, "farklar": farklar,
            "backtest_islem": len(backtest), "paper_islem": len(paper)}
