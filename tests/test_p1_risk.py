"""
MUST-HAVE P1 KABUL TESTLERİ — OTONOM-ALSAT-OLMADAN-ASLA.md Bölüm 6 (+8).

Tamamı ÇEVRİMDIŞI: ağ/emir/secret kullanılmaz. conftest tüm state yollarını
sandbox'a yönlendirir; kill_switch.halt burada monkeypatch ile taklit edilir.

Kapsam:
  - day_open_balance gün içinde ASLA yükselmez (para yatırma limiti genişletmez)
  - day_peak_balance her yeni günde sıfırlanır
  - limit=0 / okunamaz -> fail-closed (limits_unreadable)
  - günlük zarar ihlali -> kill_switch.halt('daily_loss')
  - history 50 kayda KIRPILMAZ, risk tüm geçmişi görür
  - veri yok/bayat -> crash_detected blocked=True (alım engelli)
  - risk NET gerçekleşen + gerçekleşmemiş K/Z kullanır; brüt "kazanmaz"
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parent.parent


def _write_rb_state(payload: dict) -> None:
    from ui import risk_brakes as rb

    rb.STATE.write_text(json.dumps(payload), encoding="utf-8")


# ---------------------------------------------------------------- 1) SABİT AÇILIŞ BAKİYESİ
def test_day_open_balance_does_not_rise_intraday(monkeypatch) -> None:
    """Bakiye 1000 -> 5000 sıçrasa bile günlük limit 30 TL'de kalır."""
    from ui import risk_brakes as rb

    day = "2026-11-24"
    monkeypatch.setattr(rb, "today", lambda: day)
    _write_rb_state({
        "day": day, "day_open_balance": 1000.0,
        "day_peak_balance": 1000.0, "day_realized_pnl": 0.0,
    })

    st = rb.reset_daily_if_needed(5000.0)

    assert st["day_open_balance"] == 1000.0, "gün içi yatırma açılış bakiyesini yükseltti"
    assert rb.daily_loss_limit() == pytest.approx(30.0), "limit genişledi"
    # Trailing zirve gün içinde yükselmeye devam edebilir (Bölüm 6'nın aksine DD referansı).
    assert st["day_peak_balance"] == 5000.0


# ---------------------------------------------------------------- 2) YENİ GÜNDE ZİRVE SIFIRLAMA
def test_new_day_resets_day_peak_balance(monkeypatch) -> None:
    """Yeni günde eski zirve (9500) taşınmaz; günün açılış bakiyesi baz alınır."""
    from ui import risk_brakes as rb

    day = "2026-11-24"
    monkeypatch.setattr(rb, "today", lambda: day)
    _write_rb_state({
        "day": "2026-11-23", "day_open_balance": 9000.0,
        "day_peak_balance": 9500.0, "peak_balance": 9500.0,
    })

    st = rb.reset_daily_if_needed(1000.0)

    assert st["day"] == day
    assert st["day_peak_balance"] == 1000.0
    assert st["day_open_balance"] == 1000.0
    assert "peak_balance" not in st, "eski legacy zirve hâlâ state'de"


# ---------------------------------------------------------------- 3) FAIL-CLOSED LİMİT
@pytest.mark.parametrize("state", [
    {},
    {"day_open_balance": 0},
    {"day_open_balance": 0.0},
    {"day_open_balance": "okunamadi"},
    {"day_open_balance": float("nan")},
])
def test_unreadable_or_zero_limit_fails_closed(state: dict) -> None:
    """Limit yok/sıfır/geçersiz -> breached=True ve reason=limits_unreadable."""
    from ui import risk_brakes as rb

    _write_rb_state({"day": rb.today(), **state})

    assert rb.daily_loss_limit() == rb.LIMITS_UNREADABLE
    blocked, msg = rb.daily_loss_breached()
    assert blocked is True, "limitsiz durum serbest sayıldı (fail-open)"
    assert "limits_unreadable" in msg


# ---------------------------------------------------------------- 4) HALT ENTEGRASYONU
def test_daily_loss_breach_calls_kill_switch_halt(monkeypatch) -> None:
    """Cap aşılınca gerçek emir yolundan kill_switch.halt('daily_loss') çağrılır."""
    from ui import kill_switch as ks
    from ui import risk_brakes as rb

    calls: list[str] = []

    def fake_halt(reason, *args, **kwargs):
        calls.append(reason)
        return {"halted": True, "reason": reason}

    monkeypatch.setattr(ks, "halt", fake_halt)
    _write_rb_state({
        "day": rb.today(), "day_open_balance": 1000.0,
        "day_realized_pnl": -30.0, "day_unrealized_pnl": 0.0,
    })

    blocked, msg = rb.daily_loss_breached()

    assert blocked is True and "%3" in msg
    assert calls == ["daily_loss"], f"halt çağrılmadı: {calls}"


# ---------------------------------------------------------------- 5) GEÇMİŞ KIRPILMASI
def test_full_history_used_no_50_truncation(monkeypatch) -> None:
    """60 eski işlem + yeni satış = 61 kayıt; risk hepsini görür."""
    from ui import autonomous_ops
    from ui import risk_brakes as rb
    from ui import tr_scalper as t

    old = [{"net_pnl": 1.0, "exit_time": "2026-01-01 00:00:00"} for _ in range(60)]
    state = {
        "history": list(old),
        "position": {"entry": 100.0, "qty": 1.0, "entry_ts": 0, "motor": "test"},
    }
    saved: dict = {}
    monkeypatch.setattr(t, "_load", lambda: state)
    monkeypatch.setattr(t, "_save", lambda d: saved.update(d))
    monkeypatch.setattr(t, "live_commission", lambda: 0.0)
    monkeypatch.setattr(t, "_write_trade_csv", lambda row: None)
    monkeypatch.setattr(t, "available_try", lambda: 1000.0)
    monkeypatch.setattr(autonomous_ops, "trade_notification", lambda *a, **k: None)

    res = t._record_sell("BTC_TRY", 1.0, 110.0, "test", False, 0.0)

    assert res["ok"] is True
    assert len(saved["history"]) == 61, "geçmiş 50 kayda kırpıldı"
    assert saved["history"][0]["net_pnl"] == 1.0, "en eski kayıt düştü"
    assert saved["realized_pnl"] == pytest.approx(70.0)
    # Risk hesabı tüm geçmişi görüyor (son 50 ile sınırlı değil).
    assert rb.net_realized_pnl(saved["history"]) == pytest.approx(70.0)

    src = (ROOT / "ui" / "tr_scalper.py").read_text(encoding="utf-8")
    assert "[-50:]" not in src, "kaynakta hâlâ 50-kayıt kırpması var"


def test_portfoy_yeni_coin_fiyat_fallback(monkeypatch):
    # ::DEV — ticker boş dönen yeni coinler portföyü eksik göstermesin.
    from ui import risk_brakes as _rb
    from ui import sembol_katalogu as _sk

    monkeypatch.setattr(_rb.tr_scalper, "available_try", lambda: 100.0)
    monkeypatch.setattr(_rb.tr_scalper, "_request", lambda *a, **k: (
        True, {"data": {"accountAssets": [
            {"asset": "TRY", "free": 100, "locked": 0},
            {"asset": "HEI", "free": 10, "locked": 0},
        ]}}))
    monkeypatch.setattr(_rb.tr_scalper, "price", lambda s: 0.0)
    monkeypatch.setattr(_sk, "guncel_fiyat", lambda s: {"fiyat": 4.0})
    bal = _rb.portfolio_balance()
    assert bal == pytest.approx(140.0)


def test_satis_giris_fiyati_gercek_pozisyondan_alinir(monkeypatch, tmp_path):
    # ::DEV — state boşken giriş=çıkış sanılır, K/Z yalnızca komisyon yazılırdı.
    import json as _json

    from ui import autonomous_ops as _ao
    from ui import kullanici_emir as _ke
    from ui import tr_scalper as _t

    state = {"history": []}
    saved: dict = {}
    monkeypatch.setattr(_t, "_load", lambda: state)
    monkeypatch.setattr(_t, "_save", lambda d: saved.update(d))
    monkeypatch.setattr(_t, "live_commission", lambda: 0.001)
    monkeypatch.setattr(_t, "_write_trade_csv", lambda row: None)
    monkeypatch.setattr(_t, "available_try", lambda: 1000.0)
    monkeypatch.setattr(_ao, "trade_notification", lambda *a, **k: None)
    monkeypatch.setattr(_ke, "REAL_POS_FILE", tmp_path / "pos.json")
    (tmp_path / "pos.json").write_text(
        _json.dumps({"XRP_TRY": {"entry": 100.0, "qty": 2.0}}), encoding="utf-8")

    r = _t._record_sell("XRP_TRY", 2.0, 110.0, "test", False, 0.0)
    assert r["entry"] == 100.0 and r["exit"] == 110.0
    # Brüt +20 TL, komisyon 0,42 TL → net +19,58 TL (yalnızca komisyon değil).
    assert r["net"] == pytest.approx(19.58)



# ---------------------------------------------------------------- 6) ÇÖKÜŞ FAIL-CLOSED
def test_crash_detected_with_no_data_is_blocked(monkeypatch) -> None:
    """Mum verisi yoksa 'çöküş yok' DENMEZ; alım engellenir."""
    from ui import risk_brakes as rb
    from ui import tr_scalper as t

    monkeypatch.setattr(t, "klines", lambda *a, **k: None)
    verdict = rb.crash_detected("BTC_TRY")
    blocked, msg = verdict  # eski 2'li API korunur

    assert blocked is True and verdict.blocked is True
    assert verdict.reason == "data_unavailable"
    assert "fail-closed" in msg


def test_crash_detected_with_stale_data_is_blocked(monkeypatch) -> None:
    """Veri trading.data_max_age_sec'ten eskiyse alım engellenir."""
    from ui import risk_brakes as rb
    from ui import tr_scalper as t

    frame = pd.DataFrame({"Close": [100.0, 100.0, 100.0]})
    frame.attrs["fetched_at"] = time.time() - (rb.DATA_MAX_AGE_SEC + 50)
    monkeypatch.setattr(t, "klines", lambda *a, **k: frame)

    verdict = rb.crash_detected("BTC_TRY")

    assert verdict.blocked is True
    assert verdict.reason == "stale_data"


def test_crash_detected_with_fresh_flat_data_is_not_blocked(monkeypatch) -> None:
    """Taze ve düşüşsüz veri gerçekten 'çöküş yok' dönebilir."""
    from ui import risk_brakes as rb
    from ui import tr_scalper as t

    frame = pd.DataFrame({"Close": [100.0, 100.0, 100.0]})
    frame.attrs["fetched_at"] = time.time()
    monkeypatch.setattr(t, "klines", lambda *a, **k: frame)

    verdict = rb.crash_detected("BTC_TRY")

    assert verdict.blocked is False
    assert verdict.reason == "ok"


# ---------------------------------------------------------------- 7) NET K/Z
def test_net_pnl_used_gross_winner_not_counted() -> None:
    """Brüt +500'lık kayıt kazanç sayılmaz; net -12.5 + gerçekleşmemiş -2.5."""
    from ui import risk_brakes as rb

    day = rb.today()
    _write_rb_state({
        "day": day, "day_open_balance": 1000.0, "day_realized_pnl": 0.0,
    })
    history = [
        {"gross_pnl": 500.0, "pnl_pct": 5.0, "exit_time": f"{day} 10:00:00"},
        {"net_pnl": -12.5, "exit_time": f"{day} 11:00:00"},
    ]

    st = rb.update_from_history(history, unrealized=-2.5)

    assert st["day_realized_pnl"] == pytest.approx(-12.5)
    assert st["day_unrealized_pnl"] == pytest.approx(-2.5)
    assert st["day_net_pnl"] == pytest.approx(-15.0)


def test_risk_engine_gross_winner_is_not_a_winner() -> None:
    """Maliyet sonrası zarara düşen brüt kazananlar Kelly'de kazanç değil."""
    from ui import risk_engine as re

    risk = {
        "commission_pct": 0.0015, "slippage_pct": 0.0010, "spread_pct": 0.0010,
        "initial_capital": 100000, "position_size_pct": 0.10,
        "stop_loss_pct": 0.05, "max_positions": 5,
    }
    bt = {"trades": [{"type": "EXIT", "pnl_pct": 0.5} for _ in range(8)]
                     + [{"type": "EXIT", "pnl_pct": -0.2} for _ in range(2)]}

    res = re.kelly_sizing(bt, risk)

    assert res["gross_winners_ignored"] == 8
    assert res["available"] is False or res.get("kelly_pct", 0) == 0
    assert res["return_basis"] == "net"
    # Gerçek net alan + gerçekleşmemiş K/Z toplama dahil edilir.
    one = {"trades": [{"type": "EXIT", "net_pnl_pct": 1.0}]}
    assert re.net_pnl_with_unrealized(one, risk, unrealized=50.0) == pytest.approx(1050.0)


# ---------------------------------------------------------------- 8) TEK KAYNAK KLINES URL
def test_klines_uses_binance_tr_bot_constant(monkeypatch) -> None:
    """klines artık tek TR kaynağı ui/tr_candles (borsapy/BTCTurk) üzerinden okur."""
    import pandas as pd

    from ui import tr_candles
    from ui import tr_scalper as t

    seen: list[tuple[str, str, int]] = []

    def fake_fetch(symbol, interval="15m", limit=100):
        seen.append((symbol, interval, limit))
        return pd.DataFrame({
            "Open": [1.0], "High": [2.0], "Low": [0.5],
            "Close": [1.5], "Volume": [10.0],
        })

    monkeypatch.setattr(tr_candles, "fetch", fake_fetch)
    frame = t.klines("BTC_TRY", "1m", 3)
    assert frame is not None and not frame.empty
    assert seen == [("BTC_TRY", "1m", 3)]
    assert "fetched_at" in frame.attrs


def test_sifir_bakiye_drawdown_ihlali_degildir():
    """Bakiye okunamayınca (0) zirveye karşı yanlış HALT üretilmez.

    Yaşandı: API bir an yanıt vermedi → bakiye 0 → dd_breached=True yanlış alarm.
    """
    from ui import risk_brakes as rb

    ihlal, mesaj = rb.drawdown_breached(0.0)
    assert ihlal is False
    assert "okunamad" in mesaj.lower()
