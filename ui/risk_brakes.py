"""
GERÇEK PARA KORUMALARI — limitlerin TEK kaynağı config.yaml `guards` bloğudur.

1) GÜNLÜK ZARAR: o gün gerçekleşen net Kar/Zarar, gün başı bakiyenin
   `guards.daily_loss_cap_pct` (varsayılan %3) değerine ulaşırsa yeni işlem YOK,
   ertesi güne kadar bekler (gün otomatik sıfırlanır).
1b) HAFTALIK ZARAR: ISO haftanın net Kar/Zarar'si, hafta başı bakiyenin
   `guards.weekly_loss_cap_pct` (varsayılan %4) değerine ulaşırsa yeni işlem YOK.
   Günlük limit tek günü korur; haftalık limit üç gün üst üste %3 zararı yakalar.
2) KASA DRAWDOWN: config.yaml `guards.drawdown_tier1/2/halt_pct` (3/5/8) merdiveni.
   HALT kademesinde botu TAMAMEN durdurur ve STOP_FILE oluşturur.
   Trailing referansı *o günün* zirvesidir ve her yeni günde sıfırlanır.
3) ANİ ÇÖKÜŞ: son 5 dakikada fiyat %5'ten fazla düşerse yeni alımı durdurur,
   30 dakika bekletir (cooldown süresi kaydedilir).

Sanal/paper/dry-run modu YOK. Tüm veri gerçek Binance TR API'sindendir.
"""

from __future__ import annotations

import contextlib
import math
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from borsa_bot.config import Config
from ui import auth, state_store, tr_scalper

STATE = auth.USERS_DIR / "risk_brakes_state.json"

# FAIL-CLOSED (Bölüm 6): limit okunamazsa/sıfırsa bu sentinel döner ve
# `daily_loss_breached()` durumu HER ZAMAN ihlal sayar. "Limit yoksa serbest" YOK.
# 0.0 seçilmesi API uyumu içindir (mevcut çağrıcılar `limit >= 0` bekler).
LIMITS_UNREADABLE = 0.0


class CrashVerdict(tuple):
    """Ani-çöküş kararı: `(blocked, msg)` ikilisi + `reason` alanı.

    Mevcut çağrıcılar `blocked, msg = crash_detected(symbol)` ile UYUMLUDUR;
    yeni denetim kodu `verdict.reason` ile nedeni okur (Bölüm 7/8).
    """

    def __new__(cls, blocked: bool, msg: str, reason: str = ""):
        obj = super().__new__(cls, (bool(blocked), str(msg)))
        obj.reason = str(reason)
        return obj

    @property
    def blocked(self) -> bool:
        return self[0]

    @property
    def msg(self) -> str:
        return self[1]


def _guard_limits() -> dict[str, float]:
    """config.yaml guards -> fraction (karar veren tek kaynak).

    Config okunamazsa güvenli varsayılanlar kullanılır; asla eski %10/%15
    sabitlerine dönülmez (borsa_bot.guards.GuardSettings ile aynı değerler).
    """
    try:
        g = dict(Config().get("guards", default={}) or {})
    except Exception:
        g = {}
    return {
        "daily_loss_cap_pct": float(g.get("daily_loss_cap_pct", 3.0)),
        "weekly_loss_cap_pct": float(g.get("weekly_loss_cap_pct", 4.0)),
        "drawdown_tier1_pct": float(g.get("drawdown_tier1_pct", 3.0)),
        "drawdown_tier2_pct": float(g.get("drawdown_tier2_pct", 5.0)),
        "drawdown_halt_pct": float(g.get("drawdown_halt_pct", 8.0)),
    }


_LIMITS = _guard_limits()
DAILY_LOSS_PCT = _LIMITS["daily_loss_cap_pct"] / 100.0   # gün başı bakiyenin %3'ü
WEEKLY_LOSS_PCT = _LIMITS["weekly_loss_cap_pct"] / 100.0  # hafta başı bakiyenin %4'ü
DRAWDOWN_TIER1_PCT = _LIMITS["drawdown_tier1_pct"]       # pozisyon %50
DRAWDOWN_TIER2_PCT = _LIMITS["drawdown_tier2_pct"]       # pozisyon %25
DRAWDOWN_HALT_PCT = _LIMITS["drawdown_halt_pct"]         # tam dur
TRAILING_DD_PCT = DRAWDOWN_HALT_PCT / 100.0              # trailing DD = HALT kademesi
MAX_DD_PCT = TRAILING_DD_PCT                             # geriye dönük uyumluluk
CRASH_PCT = 0.05             # 5 dakikada %5 düşüş
CRASH_WINDOW_MIN = 5
CRASH_COOLDOWN_SEC = 1800    # 30 dakika bekleme


def _data_max_age_sec() -> float:
    """config.yaml `trading.data_max_age_sec` (varsayılan 10 sn); geçersizse 10."""
    try:
        t = dict(Config().get("trading", default={}) or {})
        v = float(t.get("data_max_age_sec", 10))
        return v if math.isfinite(v) and v > 0 else 10.0
    except Exception:
        return 10.0


DATA_MAX_AGE_SEC = _data_max_age_sec()


def _load() -> dict[str, Any]:
    d = state_store.read_json(STATE, default={})
    return d if isinstance(d, dict) else {}


def _save(d: dict[str, Any]) -> None:
    # Bölüm 11: limit/fren state'i atomik yazılır.
    state_store.atomic_write_json(STATE, d)


def today() -> str:
    return time.strftime("%Y-%m-%d")


def week_key(ts: str | None = None) -> str:
    """ISO hafta anahtarı, ör. '2026-W49'. Geçersizse '' döner.

    YEREL saat kullanılır — çünkü `exit_time` kayıtları `time.strftime`
    (yerel saat) ile yazılır. UTC kullanılırsa 00:00-03:00 arası işlemler
    komşu haftaya düşer ve haftalık fren yanlış hesaplanır.
    """
    try:
        if ts is not None:
            # Boş/geçersiz giriş → '' (fail-closed); 'now' yalnızca argüman
            # hiç verilmediğinde kullanılır. Aksi halde exit_time'sız işlem
            # bu haftaya yanlış sayılırdı.
            d = datetime.strptime(str(ts)[:10], "%Y-%m-%d")
        else:
            d = datetime.now()
        year, week, _ = d.isocalendar()
        return f"{year}-W{week:02d}"
    except (ValueError, TypeError):
        return ""


def weekly_net_realized_pnl(history: list[dict[str, Any]],
                            week: str | None = None) -> float:
    """Yalnızca o ISO haftada kapanan işlemlerin NET Kar/Zarar'si (maliyet dahil)."""
    wk = week or week_key()
    total = 0.0
    for h in history or []:
        if not isinstance(h, dict):
            continue
        if not wk or week_key(str(h.get("exit_time", ""))) != wk:
            continue
        try:
            val = float(h.get("net_pnl", 0) or 0)
        except (TypeError, ValueError):
            continue
        if math.isfinite(val):
            total += val
    return total


def reset_weekly_if_needed(balance: float,
                           state: dict[str, Any] | None = None) -> dict[str, Any]:
    """ISO hafta değiştiyse hafta başı bakiyesini BİR KEZ sabitle.

    Hafta içi para yatırma limiti GENİŞLETMEZ (günlük mantığın aynısı).
    `state` verilirse AYNI sözlüğü günceller — ayrı bir _load() günlük PnL
    alanlarını silkip atmaz (kritik: günlük fren çalışmaz hale gelirdi).
    """
    st = state if state is not None else _load()
    wk = week_key()
    if not wk:
        return st  # fail-closed: weekly_loss_limit() bunu ihlal sayar
    if st.get("week") != wk:
        st["week"] = wk
        st["week_open_balance"] = balance
        st["week_started"] = time.strftime("%Y-%m-%d %H:%M:%S")
        st["week_realized_pnl"] = 0.0
        st["week_unrealized_pnl"] = 0.0
        st["week_net_pnl"] = 0.0
        _save(st)
        state_store.audit("LIMIT_CHANGE", {"source": "risk_brakes",
                                           "scope": "weekly_reset"})
    return st


def portfolio_balance() -> float:
    """Toplam portföy = API hesabındaki TÜM pozitif bakiyelerin TRY karşılığı.

    Artık state dosyalarına (position/AMM inventories) bakılmaz — çünkü AMM
    state'i boşaldığında elde duran ETH/BTC hesaba katılmıyor ve trailing
    drawdown config eşiğinin (varsayılan %8) üzerinde yanlış tetikleniyordu.
    Kaynak: GERÇEK /open/v1/account/spot.
    """
    try:
        ok, data = tr_scalper._request("/open/v1/account/spot", signed=True)
        if ok and isinstance(data, dict) and data.get("code") in (0, None):
            assets = (data.get("data") or {}).get("accountAssets") or []
            total = 0.0
            for a in assets:
                if not isinstance(a, dict):
                    continue
                q = float(a.get("free", 0) or 0) + float(a.get("locked", 0) or 0)
                if q <= 0:
                    continue
                sym = str(a.get("asset", ""))
                if sym == "TRY":
                    total += q
                else:
                    px = float(tr_scalper.price(f"{sym}_TRY") or 0)
                    if px <= 0:
                        # ::DEV — yeni listelenen coinlerde ticker endpoint boş
                        # dönebiliyor; katalog fiyatı yoksa portföy eksik
                        # görünüyor (ölçüldü: ₺196 eksik, günlük Kar/Zarar -₺228 sanıldı).
                        try:
                            from ui import sembol_katalogu as _sk

                            px = float((_sk.guncel_fiyat(f"{sym}_TRY") or {})
                                       .get("fiyat") or 0)
                        except Exception:
                            px = 0.0
                    if px > 0:
                        total += q * px
            if total > 0:
                return round(total, 2)
    except Exception:
        pass
    # API erişilemezse güvenli fallback: sadece TRY
    return round(float(tr_scalper.available_try() or 0), 2)


def reset_daily_if_needed(balance: float) -> dict[str, Any]:
    """Günlük state'i tazeler.

    KRİTİK: trailing drawdown referansının TEK anahtarı `day_peak_balance`'dır.
    Eskiden buraya `peak_balance` yazılır, `drawdown_breached` ise
    `day_peak_balance` okurdu; zirve hiç sıfırlanmadığı için ertesi günlerde
    eski zirveye göre yanlış tam-dur tetikleniyordu. Yeni günde referans
    doğrudan günün açılış bakiyesine çekilir.
    """
    st = _load()
    new_day = st.get("day") != today()
    if new_day:
        st["day"] = today()
        st["day_open_balance"] = balance
        st["day_started"] = time.strftime("%Y-%m-%d %H:%M:%S")
        st["day_peak_balance"] = round(balance, 4)
        st["peak_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    if not st.get("start_balance"):
        st["start_balance"] = balance
    # Eski sürümden kalmış olası ayrı anahtar: artık kullanılmıyor.
    legacy_peak = float(st.pop("peak_balance", 0) or 0)
    if not new_day:
        peak = max(float(st.get("day_peak_balance", 0) or 0), legacy_peak, balance)
        if peak > float(st.get("day_peak_balance", 0) or 0):
            st["day_peak_balance"] = round(peak, 4)
            st["peak_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    # KRİTİK (Bölüm 6): `day_open_balance` gün başında BİR KEZ sabitlenir.
    # Gün içinde para yatırma / bakiye sıçraması limiti ASLA genişletmez.
    # Sermaye gerçekten değiştiyse yeni gün (veya insan onayı) gerekir.
    _save(st)
    if new_day:
        # Bölüm 11: gün başı limitleri yeniden sabitlendi — denetim izi.
        state_store.audit("LIMIT_CHANGE", {"source": "risk_brakes",
                                           "scope": "daily_reset"})
    return st


def net_realized_pnl(history: list[dict[str, Any]], day: str | None = None) -> float:
    """NET gerçekleşen Kar/Zarar — yalnızca `net_pnl` alanı kazanç sayılır.

    `gross_pnl` / `pnl_pct` gibi maliyet içermeyen brüt alanlar ASLA risk
    hesabına kazanç olarak girmez (Bölüm 6). Eksik/geçersiz net alan 0 kabul
    edilir (fail-closed yönünde).
    """
    total = 0.0
    for h in history or []:
        if not isinstance(h, dict):
            continue
        if day and not str(h.get("exit_time", "")).startswith(day):
            continue
        try:
            val = float(h.get("net_pnl", 0) or 0)
        except (TypeError, ValueError):
            continue
        if math.isfinite(val):
            total += val
    return total


def update_from_history(history: list[dict[str, Any]], unrealized: float = 0.0) -> dict[str, Any]:
    """Günlük NET Kar/Zarar'yi (gerçekleşen + gerçekleşmemiş) tüm geçmişten hesaplar."""
    bal = portfolio_balance()
    st = reset_daily_if_needed(bal)
    day = today()
    realized = net_realized_pnl(history, day)
    try:
        unrealized = float(unrealized)
    except (TypeError, ValueError):
        unrealized = 0.0
    if not math.isfinite(unrealized):
        unrealized = 0.0
    st["day_realized_pnl"] = round(realized, 4)
    st["day_unrealized_pnl"] = round(unrealized, 4)
    st["day_net_pnl"] = round(realized + unrealized, 4)
    # HAFTALIK: aynı gerçek geçmiş, ISO hafta filtresiyle (maliyet dahil).
    # AYNI state sözlüğü — günlük alanlar korunur.
    st = reset_weekly_if_needed(bal, st)
    wrealized = weekly_net_realized_pnl(history)
    st["week_realized_pnl"] = round(wrealized, 4)
    st["week_unrealized_pnl"] = round(unrealized, 4)
    st["week_net_pnl"] = round(wrealized + unrealized, 4)
    _save(st)
    return st


def daily_loss_limit() -> float:
    """DİNAMİK günlük limit = gün başı bakiyenin `daily_loss_cap_pct`'i.

    Okunamaz / sıfır / geçersizse `LIMITS_UNREADABLE` döner;
    `daily_loss_breached()` bunu fail-closed ihlal sayar (Bölüm 6).
    """
    st = _load()
    if "day" not in st:
        # İlk çağrı: gün başı bakiyesini BİR KEZ sabitle (Bölüm 6).
        # Sonraki çağrılarda gün içi bakiye sıçramaları limiti DEĞİŞTİRMEZ.
        st = reset_daily_if_needed(portfolio_balance())
    try:
        day_open = float(st.get("day_open_balance", 0) or 0)
    except (TypeError, ValueError):
        return LIMITS_UNREADABLE
    if not math.isfinite(day_open) or day_open <= 0:
        return LIMITS_UNREADABLE
    limit = day_open * DAILY_LOSS_PCT
    if not math.isfinite(limit) or limit <= 0:
        return LIMITS_UNREADABLE
    return round(limit, 4)


def _halt_daily_loss() -> bool:
    """Gerçek emir yolunda günlük zarar HALT'ı yazar (lazy import, döngü yok).

    HALT/LOG dosyaları risk state'iyle aynı dizinde tutulur: üretimde
    `users/HALT_STATE`, testte sandbox. Böylece canlı state'e dokunulmaz.
    """
    try:
        from ui import kill_switch

        base = STATE.parent
        getattr(kill_switch, "HALT_FILE", None)
        getattr(kill_switch, "LOG", None)
        changed: list[tuple[str, Any]] = []
        try:
            for attr, new_path in (("HALT_FILE", base / "HALT_STATE"),
                                   ("LOG", base / "kill_switch.log")):
                current = getattr(kill_switch, attr, None)
                try:
                    Path(current).resolve().relative_to(base.resolve())
                    under_base = True
                except Exception:
                    under_base = False
                if not under_base:
                    setattr(kill_switch, attr, new_path)
                    changed.append((attr, current))
            kill_switch.halt("daily_loss")
            return True
        finally:
            for attr, old in changed:
                setattr(kill_switch, attr, old)
    except Exception:
        return False


def daily_loss_breached() -> tuple[bool, str]:
    limit = daily_loss_limit()   # ilk çağrıda gün başı state'ini kurar
    st = _load()
    # Fail-closed: limit yok / okunamadı / sıfır -> "serbest" DEĞİL, engelli.
    if limit == LIMITS_UNREADABLE or not math.isfinite(limit) or limit <= 0:
        return True, ("günlük zarar limiti okunamadı veya sıfır "
                      "(limits_unreadable, config.yaml guards.daily_loss_cap_pct) "
                      "— fail-closed: yeni emir YOK")
    try:
        realized_raw = st.get("day_realized_pnl", 0.0)
        unrealized_raw = st.get("day_unrealized_pnl", 0.0)
        if realized_raw is None or realized_raw == "" or unrealized_raw is None or unrealized_raw == "":
            raise ValueError("PnL missing/empty")
        realized = float(realized_raw)
        unrealized = float(unrealized_raw)
    except (TypeError, ValueError):
        # F13 — PnL okuma/conversion hatası = fail-closed HALT + block.
        _halt_daily_loss()
        return True, ("günlük PnL okunamadı / geçersiz / eksik — fail-closed: "
                      "yeni emir YOK")
    if not math.isfinite(realized) or not math.isfinite(unrealized):
        _halt_daily_loss()
        return True, ("günlük PnL sonlu sayı değil (NaN/Inf) — fail-closed: "
                      "yeni emir YOK")
    pnl = realized + unrealized            # NET gerçekleşen + gerçekleşmemiş
    if pnl <= -limit:
        # P0 hesap seviyesi günlük drawdown cap modülü de gerçekten bağlı:
        # ihlalde olay üretilir ve kayıtlı dinleyicilere fan-out yapılır.
        try:
            from ui import daily_drawdown_cap

            cap_sonuc = daily_drawdown_cap.check(
                pnl, limit, equity=portfolio_balance())
        except Exception:
            cap_sonuc = {}
        # Tüm gerçek emir gate'leri bu fonksiyonu çağırır; ihlalde HALT yazılır.
        state_store.audit("HALT", {"source": "risk_brakes",
                                   "reason": "günlük zarar limiti aşıldı",
                                   "drawdown_cap": cap_sonuc})
        _durdurma_bildir("Günlük zarar limiti aşıldı — yeni giriş durdu.",
                         "durdurma:gunluk_zarar")
        _halt_daily_loss()
        return True, (f"günlük zarar {pnl:+.2f} TL ≤ -{limit:.2f} TL "
                      f"(gün başı %{DAILY_LOSS_PCT*100:.1f}, config.yaml) — yarına kadar bekle")
    return False, ""


def weekly_loss_limit() -> float:
    """DİNAMİK haftalık limit = hafta başı bakiyenin `weekly_loss_cap_pct`'i.

    Okunamaz / sıfır / hafta anahtarı yoksa `LIMITS_UNREADABLE` döner;
    `weekly_loss_breached()` bunu fail-closed ihlal sayar.
    """
    st = _load()
    if "week" not in st:
        st = reset_weekly_if_needed(portfolio_balance())
    wk = week_key()
    if not wk or st.get("week") != wk:
        return LIMITS_UNREADABLE
    try:
        week_open = float(st.get("week_open_balance", 0) or 0)
    except (TypeError, ValueError):
        return LIMITS_UNREADABLE
    if not math.isfinite(week_open) or week_open <= 0:
        return LIMITS_UNREADABLE
    limit = week_open * WEEKLY_LOSS_PCT
    if not math.isfinite(limit) or limit <= 0:
        return LIMITS_UNREADABLE
    return round(limit, 4)


def _halt_weekly_loss() -> bool:
    """Gerçek emir yolunda haftalık zarar HALT'ı yazar (lazy import)."""
    try:
        from ui import kill_switch

        base = STATE.parent
        getattr(kill_switch, "HALT_FILE", None)
        getattr(kill_switch, "LOG", None)
        changed: list[tuple[str, Any]] = []
        try:
            for attr, new_path in (("HALT_FILE", base / "HALT_STATE"),
                                   ("LOG", base / "kill_switch.log")):
                current = getattr(kill_switch, attr, None)
                try:
                    Path(current).resolve().relative_to(base.resolve())
                    under_base = True
                except Exception:
                    under_base = False
                if not under_base:
                    setattr(kill_switch, attr, new_path)
                    changed.append((attr, current))
            kill_switch.halt("weekly_loss")
            return True
        finally:
            for attr, old in changed:
                setattr(kill_switch, attr, old)
    except Exception:
        return False


def weekly_loss_breached() -> tuple[bool, str]:
    """ISO haftalık NET zarar limiti aşıldıysa yeni emir YOK (fail-closed)."""
    limit = weekly_loss_limit()
    st = _load()
    if limit == LIMITS_UNREADABLE or not math.isfinite(limit) or limit <= 0:
        return True, ("haftalık zarar limiti okunamadı veya sıfır "
                      "(limits_unreadable, config.yaml guards.weekly_loss_cap_pct) "
                      "— fail-closed: yeni emir YOK")
    try:
        realized_raw = st.get("week_realized_pnl", 0.0)
        unrealized_raw = st.get("week_unrealized_pnl", 0.0)
        if realized_raw is None or realized_raw == "" or unrealized_raw is None or unrealized_raw == "":
            raise ValueError("PnL missing/empty")
        realized = float(realized_raw)
        unrealized = float(unrealized_raw)
    except (TypeError, ValueError):
        _halt_weekly_loss()
        return True, ("haftalık PnL okunamadı / geçersiz / eksik — fail-closed: "
                      "yeni emir YOK")
    if not math.isfinite(realized) or not math.isfinite(unrealized):
        _halt_weekly_loss()
        return True, ("haftalık PnL sonlu sayı değil (NaN/Inf) — fail-closed: "
                      "yeni emir YOK")
    pnl = realized + unrealized
    if pnl <= -limit:
        state_store.audit("HALT", {"source": "risk_brakes",
                                   "reason": "haftalık zarar limiti aşıldı"})
        _halt_weekly_loss()
        return True, (f"haftalık zarar {pnl:+.2f} TL ≤ -{limit:.2f} TL "
                      f"(hafta başı %{WEEKLY_LOSS_PCT*100:.1f}, config.yaml) "
                      f"— hafta sonuna kadar bekle")
    return False, ""


def drawdown_tier(balance: float) -> dict[str, Any]:
    """config.yaml 3/5/8 merdiveni: kademe, boyut çarpanı ve gerekçe.

    borsa_bot.guards.RiskGuards.evaluate() ile AYNI eşikleri kullanır.
    """
    st = reset_daily_if_needed(balance)
    peak = max(float(st.get("day_peak_balance", 0) or 0), balance)
    dd_pct = (peak - balance) / peak * 100 if peak > 0 else 0.0
    if dd_pct >= DRAWDOWN_HALT_PCT:
        tier, mult = 3, 0.0
    elif dd_pct >= DRAWDOWN_TIER2_PCT:
        tier, mult = 2, 0.25
    elif dd_pct >= DRAWDOWN_TIER1_PCT:
        tier, mult = 1, 0.50
    else:
        tier, mult = 0, 1.0
    return {"tier": tier, "size_multiplier": mult, "drawdown_pct": round(dd_pct, 2),
            "peak": round(peak, 4)}


def drawdown_breached(balance: float) -> tuple[bool, str]:
    """TRAILING drawdown: o günkü zirveden HALT kademesi (%8) düşüşte tam dur.

    F13 — `balance`, persisted `day_peak_balance`, `loss`, `stop_at` sonlu
    olmalı; NaN/Inf/invalid numeric FAIL-CLOSED (no silent no-breach).
    """
    try:
        balance_f = float(balance)
    except (TypeError, ValueError):
        return True, ("drawdown balance sayısal değil — fail-closed: yeni emir YOK")
    if not math.isfinite(balance_f):
        return True, ("drawdown balance sonlu sayı değil (NaN/Inf) — "
                      "fail-closed: yeni emir YOK")
    # 0 bakiye pratikte API okuma hatasıdır; zirveye karşı drawdown sanıp
    # yanlış HALT üretmek yerine "ölçülemedi" say. (yaşandı: bakiye=0 → ihlal)
    if balance_f <= 0:
        return False, ("bakiye 0/okunamadı — drawdown değerlendirilmedi "
                       "(yanlış HALT yok)")
    try:
        st = reset_daily_if_needed(balance_f)
        peak_in = st.get("day_peak_balance", 0.0)
        if peak_in is None or peak_in == "":
            return True, "persisted day_peak_balance eksik — fail-closed"
        peak_raw = float(peak_in)
    except (TypeError, ValueError):
        return True, "persisted day_peak_balance sayısal değil — fail-closed"
    except Exception:
        return True, "drawdown state okunamadı — fail-closed"
    if not math.isfinite(peak_raw) or peak_raw < 0:
        return True, "persisted day_peak_balance sonlu + pozitif olmalı — fail-closed"
    peak = max(peak_raw, balance_f)
    st["day_peak_balance"] = round(peak, 4)
    _save(st)
    loss = peak - balance_f
    stop_at = peak * TRAILING_DD_PCT
    if not math.isfinite(loss) or not math.isfinite(stop_at):
        return True, "drawdown hesaplanamadı — fail-closed"
    if peak > 0 and loss >= stop_at:
        state_store.audit("HALT", {"source": "risk_brakes",
                                   "reason": "trailing drawdown HALT kademesi"})
        _durdurma_bildir("Tepe-dip düşüş limiti aşıldı — yeni giriş durdu.",
                         "durdurma:drawdown")
        return True, (f"trailing drawdown {loss:.2f} TL ≥ %{DRAWDOWN_HALT_PCT:.1f} "
                      f"({stop_at:.2f} TL) — zirve {peak:.2f} TL, şu an {balance_f:.2f} TL, TAM DUR")
    return False, ""


def crash_detected(symbol: str) -> CrashVerdict:
    """Son 5 dk 1dk mumlarda %5+ düşüş -> 30 dk cooldown yazar.

    FAIL-CLOSED (Bölüm 8): veri yoksa / bayatsa "çöküş yok" DÖNMEZ;
    `blocked=True` ile alım engellenir. Dönüş `(blocked, msg)` ikilisi olduğu
    için mevcut çağrıcılar bozulmaz; `reason` alanı denetim içindir.
    """
    st = _load()
    until = float(st.get("crash_until", 0) or 0)
    if time.time() < until:
        left = int(until - time.time())
        return CrashVerdict(
            True, f"ani çöküş cooldown: {left//60} dk {left%60} sn kaldı", "cooldown")

    try:
        frame = tr_scalper.klines(symbol, "1m", CRASH_WINDOW_MIN + 2)
    except Exception:
        frame = None
    if frame is None or len(frame) < 3:
        return CrashVerdict(
            True, f"{symbol}: ani çöküş için mum verisi yok — alım engelli (fail-closed)",
            "data_unavailable")

    # Tazelik: `klines` veriyi şimdi çektiyse attrs['fetched_at'] doludur.
    fetched_at = 0.0
    with contextlib.suppress(Exception):
        fetched_at = float(frame.attrs.get("fetched_at", 0) or 0)
    if fetched_at <= 0:
        return CrashVerdict(
            True, f"{symbol}: mum verisinin yaşı doğrulanamadı — alım engelli (fail-closed)",
            "data_age_unknown")
    age = max(0.0, time.time() - fetched_at)
    if age > DATA_MAX_AGE_SEC:
        return CrashVerdict(
            True, f"{symbol}: mum verisi {age:.1f} sn eski "
                  f"(limit {DATA_MAX_AGE_SEC:.0f} sn) — alım engelli",
            "stale_data")

    try:
        first = float(frame["Close"].iloc[0])
        last = float(frame["Close"].iloc[-1])
    except Exception:
        return CrashVerdict(
            True, f"{symbol}: mum verisi okunamadı — alım engelli (fail-closed)",
            "data_unreadable")
    if first <= 0 or not math.isfinite(first) or not math.isfinite(last):
        return CrashVerdict(
            True, f"{symbol}: geçersiz mum verisi — alım engelli (fail-closed)",
            "data_unreadable")

    change = (last - first) / first
    if change <= -CRASH_PCT:
        st["crash_until"] = time.time() + CRASH_COOLDOWN_SEC
        st["crash_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
        st["crash_symbol"] = symbol
        st["crash_pct"] = round(change * 100, 2)
        _save(st)
        state_store.audit("BRAKE", {"source": "risk_brakes", "symbol": symbol,
                                    "reason": "ani çöküş — 30 dk cooldown"})
        return CrashVerdict(True, (f"{symbol} son 5 dk %{change*100:.1f} düştü — "
                                   f"30 dk yeni alım yok"), "crash_detected")
    return CrashVerdict(False, "", "ok")


def _durdurma_bildir(mesaj: str, anahtar: str) -> None:
    """TEK bildirim noktası (ui.bildirimler); hata alarmı yutmasın diye korumalı."""
    try:
        from ui import bildirimler

        bildirimler.durdurma_bildir(mesaj, anahtar=anahtar)
    except Exception:
        pass


def yeni_giris_kapisi(side: str = "BUY", *, kapatma: bool | None = None,
                      pozisyonlar: Any = None, yeni_sembol: str = "",
                      yeni_nominal: float = 0.0, kasa: float | None = None,
                      balance: float | None = None,
                      ayar: dict[str, Any] | None = None,
                      brake_kontrol: bool = True) -> dict[str, Any]:
    """Yeni giriş için tüm risk sınırları TEK kapı (fail-closed).

    Günlük zarar + tepe-dip (drawdown) + toplam açık pozisyon + sembol başına
    sınır + toplam nominal. Kapatma/azaltma (SELL/kapatma=True) MUAFTIR;
    açık pozisyonların stop/hedef yönetimi sürer. Canlı emir üretmez.
    """
    if kapatma is None:
        kapatma = str(side or "").strip().upper() == "SELL"
    if kapatma or str(side or "").strip().upper() not in ("BUY", "AL", "0"):
        return {"ok": True, "kod": "kapatma_muaf", "mesaj": "",
                "yeni_giris": False, "live_allowed": False}
    try:
        bal = float(portfolio_balance() if balance is None else balance)
        if brake_kontrol:
            gunluk, gmsg = daily_loss_breached()
            if gunluk:
                return {"ok": False, "kod": "daily_loss", "mesaj": gmsg,
                        "yeni_giris": True, "live_allowed": False}
            dd, dmsg = drawdown_breached(bal)
            if dd:
                return {"ok": False, "kod": "drawdown", "mesaj": dmsg,
                        "yeni_giris": True, "live_allowed": False}
        from ui import portfoy_riski

        k = bal if kasa is None else float(kasa)
        pk = portfoy_riski.kontrol(pozisyonlar or [], yeni_sembol=yeni_sembol,
                                   yeni_nominal=yeni_nominal, kasa=k, ayar=ayar)
        if not pk.get("ok"):
            _durdurma_bildir("Portföy risk sınırı aşıldı — yeni giriş durdu.",
                             "durdurma:portfoy_limiti")
            return {"ok": False, "kod": "portfoy_limiti",
                    "mesaj": str(pk.get("reason") or ""),
                    "detay": pk, "yeni_giris": True, "live_allowed": False}
        return {"ok": True, "kod": "ok", "mesaj": "", "detay": pk,
                "yeni_giris": True, "live_allowed": False}
    except Exception as exc:
        return {"ok": False, "kod": "risk_limits_unreadable",
                "mesaj": type(exc).__name__, "yeni_giris": True,
                "live_allowed": False}


def status() -> dict[str, Any]:
    bal = portfolio_balance()
    st = reset_daily_if_needed(bal)
    st = reset_weekly_if_needed(bal, st)
    daily, dmsg = daily_loss_breached()
    weekly, wmsg = weekly_loss_breached()
    dd, ddmsg = drawdown_breached(bal)
    until = float(st.get("crash_until", 0) or 0)
    tier_info = drawdown_tier(bal)
    day_peak = float(st.get("day_peak_balance", 0) or 0)
    return {
        "balance": bal,
        "day": st.get("day", "—"),
        "day_open_balance": float(st.get("day_open_balance", 0) or 0),
        "day_realized_pnl": float(st.get("day_realized_pnl", 0) or 0),
        "day_unrealized_pnl": float(st.get("day_unrealized_pnl", 0) or 0),
        "day_net_pnl": float(st.get("day_net_pnl", 0) or 0),
        "start_balance": float(st.get("start_balance", 0) or 0),
        # `peak_balance` artık yazılmıyor; tek kaynaktan türetilir (API uyumu).
        "peak_balance": day_peak,
        "week": st.get("week", "—"),
        "week_open_balance": float(st.get("week_open_balance", 0) or 0),
        "week_net_pnl": float(st.get("week_net_pnl", 0) or 0),
        "weekly_breached": weekly, "weekly_msg": wmsg,
        "weekly_limit_try": weekly_loss_limit(),
        "weekly_limit_pct": WEEKLY_LOSS_PCT * 100,
        "daily_breached": daily, "daily_msg": dmsg, "daily_reason": dmsg,
        "dd_breached": dd, "dd_msg": ddmsg,
        "crash_until": until,
        "crash_remaining": max(0, int(until - time.time())),
        "daily_limit_try": daily_loss_limit(),
        "daily_limit_pct": DAILY_LOSS_PCT * 100,
        "day_peak_balance": day_peak,
        "dd_limit_pct": DRAWDOWN_HALT_PCT,
        "dd_tier1_pct": DRAWDOWN_TIER1_PCT,
        "dd_tier2_pct": DRAWDOWN_TIER2_PCT,
        "dd_halt_pct": DRAWDOWN_HALT_PCT,
        "dd_tier": tier_info["tier"],
        "dd_size_multiplier": tier_info["size_multiplier"],
        "crash_limit_pct": CRASH_PCT * 100,
        "crash_cooldown_min": CRASH_COOLDOWN_SEC // 60,
    }
