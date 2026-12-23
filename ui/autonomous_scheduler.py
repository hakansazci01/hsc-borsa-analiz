"""Zamanlı otonom görevler: 23:00 özet, 00:00 yedek, saatlik sağlık, Pazar strateji."""

from __future__ import annotations

import sys
import time
from pathlib import Path

from ui import autonomous_ops as ops
from ui import state_store

LAST: dict[str, str] = {}
_STATE_FILE = Path(__file__).resolve().parent.parent / "users" / "scheduler_last.json"


def _state() -> dict[str, str]:
    """Kalıcı 'son çalışma' kaydı — süreç yeniden başlasa da görev kaçmaz."""
    d = state_store.read_json(_STATE_FILE, default={})
    return d if isinstance(d, dict) else {}


def _mark(key: str, period: str) -> None:
    LAST[key] = period
    state = _state()
    state[key] = period
    try:
        state_store.atomic_write_json(_STATE_FILE, state)
        state_store.audit("SCHEDULER_MARK", {"task": key, "source": "autonomous_scheduler"})
    except Exception:
        pass


def _seen(key: str, period: str) -> bool:
    return LAST.get(key) == period or _state().get(key) == period


def _due(key: str, when: str) -> bool:
    """'HH:MM' veya 'HH:MM@weekday' için günde/haftada bir tetiklenir.

    Eski mantık yalnızca 'o dakika' içinde tetikleniyordu; süreç o sırada
    meşgulse/ölüyse görev hiç çalışmıyordu. Yeni mantık hedef saatin
    GEÇMESİNİ yeterli sayar ve görevi ilk fırsatta bir kez çalıştırır.
    """
    parts = when.split("@")
    target_hm = parts[0]
    day_map = {"sun": "sunday", "mon": "monday"}
    tag = parts[-1]
    if tag in day_map and time.strftime("%A").lower() != day_map[tag]:
        return False

    try:
        hh, mm = (int(x) for x in target_hm.split(":"))
    except Exception:
        return False
    now = time.localtime()
    target = now[:3] + (hh, mm, 0)
    if now <= target:          # henüz vakti gelmedi
        return False

    # Günlük görevler tarih bazlı, haftalık görevler hafta bazlı kilitlenir.
    if tag in day_map:
        period = time.strftime("%G-W%V", now)
    else:
        period = time.strftime("%Y-%m-%d", now)
    if _seen(key, period):
        return False
    # ::DEV87 — işaretleme işin BAŞARISI SONRASINA bırakılır (_done).
    return period


def _due_hourly(key: str) -> str | bool:
    """Saatlik görev — saat içinde ilk fırsatta, kaçırılmadan çalışır."""
    period = time.strftime("%Y-%m-%d %H")
    if _seen(key, period):
        return False
    return period


def _due_interval(key: str, seconds: int) -> str | bool:
    """Aralıklı görev — süreç belleğinde değil kalıcı durumda tekilleşir."""
    period = str(int(time.time() // max(int(seconds), 1)))
    if _seen(key, period):
        return False
    return period


def reconciliation_tick(interval_sec: int = 300) -> dict | None:
    """Periyodik mutabakat: açılış + 5 dk arayla defter/borsa farkı denetimi."""
    p = _due_interval("reconciliation", interval_sec)
    if not p:
        return None
    from ui import reconciliation

    sonuc = reconciliation.check_and_record()
    _done("reconciliation", p)
    return sonuc


def _done(key: str, period: str | bool) -> None:
    """Görev başarıyla tamamlandıysa periyodu kalıcı olarak işaretler."""
    if period:
        _mark(key, str(period))


def fast_maker_tick() -> bool:
    """Hızlı maker alternatifini yalnız config kapısı açıksa çağırır.

    ``trading.fast_maker_enabled`` varsayılanı false; kapı kapalıyken emir/veri
    çağrısı yapılmaz. Açılsa bile emir yolu merkezi order_gate'ten geçer
    (allow_real_orders=false iken gerçek emir gitmez).
    """
    try:
        from ui import fast_maker
        if not fast_maker.etkin():
            return False
        fast_maker.step()
        return True
    except Exception as exc:
        ops._log(f"fast_maker tur hatası: {type(exc).__name__}")
        return False


def weekly_audit_due() -> bool:
    """Haftalık İNSAN denetimini kontrol eder ve HATIRLATMA loglar — asla imzalamaz.

    ``weekly_audit.status()`` çağrılır; imzalı/taze kayıt yoksa go gate kapalı
    olduğu operatöre bildirilir. İmza/yeniden imza bu fonksiyondan yapılmaz.
    Dönen değer: hatırlatma gönderildiyse True (yani denetim eksik/ bayat).
    """
    from ui import weekly_audit

    period = _due("weekly_audit", "09:00@mon")
    if not period:
        return False
    try:
        signed = weekly_audit.status() is True
    except Exception:
        return False  # işaretlenmez; sonraki turda tekrar hatırlatılır
    if signed:
        ops._log("HAFTALIK İNSAN DENETİMİ: imzalı ve taze kayıt mevcut — hatırlatma yok")
    else:
        ops._log("HAFTALIK İNSAN DENETİMİ HATIRLATMA: imzalı/taze denetim yok — "
                 "GO kapalı, insan onayı bekleniyor (otomatik imza YOK)")
    _done("weekly_audit", period)
    return not signed


def run_forever(check_every: int = 30) -> None:
    ops._log("ZAMANLAYICI BAŞLADI — 23:00 özet, 00:00 yedek, saatlik sağlık, "
             "Pazar 00:00 strateji, Pazartesi haftalık insan denetimi hatırlatması")
    while True:
        try:
            p = _due_hourly("alive")
            if p:
                ops.alive_signal()
                _done("alive", p)
            fast_maker_tick()
            try:
                reconciliation_tick()
            except Exception as exc:
                ops._log(f"mutabakat turu hatası: {type(exc).__name__}")
            p = _due("summary", "23:00")
            if p:
                try:
                    ops.daily_summary()
                    _done("summary", p)  # yalnızca başarı işaretlenir
                except Exception as exc:
                    ops._log(f"günlük özet başarısız, tekrar denenecek: {type(exc).__name__}")
            # F2.3 — günlük ÖZ SERMAYE raporu (nakit + açık pozisyon güncel değeri).
            # Yalnızca YEREL veri kullanılır; ağ/emir çağrısı YOK.
            try:
                from ui import equity_report, risk_brakes
                from ui import tr_scalper as _ts

                if equity_report.due_daily():
                    _state = _ts._load()
                    _balance = risk_brakes.portfolio_balance()
                    _positions = _state.get("positions", [])
                    _trades = _state.get("history", [])
                    _prices: dict[str, float] = {}
                    try:
                        from ui import live_feed

                        _feed = live_feed.status()
                        if _feed.get("fresh") and _feed.get("price"):
                            for _p in _positions:
                                _prices[str(_p.get("symbol", ""))] = float(_feed["price"])
                    except Exception:
                        pass
                    equity_report.daily_report(_balance, _positions, _prices, _trades)
                    ops._log("GÜNLÜK ÖZ SERMAYE RAPORU üretildi (yerel veri)")
            except Exception as exc:
                ops._log(f"günlük öz sermaye hatası: {type(exc).__name__}: {str(exc)[:120]}")
            try:
                from ui import health_report

                p = _due("health_report", "23:00")
                if p:
                    try:
                        health_report.send()
                        _done("health_report", p)
                    except Exception as exc:
                        ops._log(f"sağlık raporu başarısız, tekrar denenecek: {type(exc).__name__}")
            except Exception as exc:
                ops._log(f"zamanlı görev hatası: {type(exc).__name__}: {str(exc)[:120]}")
            p = _due("backup", "00:00")
            if p:
                from ui import disaster_recovery

                try:
                    disaster_recovery.backup("günlük 00:00")
                    # Kasa dahil şifreli yedek + 7'lik döndürme (parola env'de).
                    try:
                        from ui import yedek_otomasyonu as _yo

                        _yo.gunluk_al()
                    except Exception as _yexc:
                        ops._log("otomatik şifreli yedek hatası: "
                                 f"{type(_yexc).__name__}")
                    _done("backup", p)
                except Exception as exc:
                    ops._log(f"yedek başarısız, tekrar denenecek: {type(exc).__name__}")
            p = _due("strategy", "00:00@sun")
            if p:
                try:
                    ops.weekly_strategy_review()
                    _done("strategy", p)
                except Exception as exc:
                    ops._log(f"strateji incelemesi başarısız, tekrar denenecek: {type(exc).__name__}")
            p = _due("perf_export", "23:00@sun")
            if p:
                try:
                    from ui import performance_export

                    performance_export.export()
                    _done("perf_export", p)
                except Exception as exc:
                    ops._log(f"zamanlı görev hatası (perf_export): {type(exc).__name__}: {str(exc)[:120]}")
            p = _due("weekly_report", "09:00@mon")
            if p:
                try:
                    ops.weekly_report()
                    _done("weekly_report", p)
                except Exception as exc:
                    ops._log(f"haftalık rapor başarısız, tekrar denenecek: {type(exc).__name__}")
            try:
                if weekly_audit_due():
                    ops._log("HAFTALIK DENETİM: operatör hatırlatması kuyruğa alındı")
            except Exception as exc:
                ops._log(f"zamanlı görev hatası (weekly_audit): {type(exc).__name__}: {str(exc)[:120]}")
            try:
                from ui import auto_optimize

                if auto_optimize.due():
                    auto_optimize.optimize()
            except Exception as exc:
                ops._log(f"zamanlı görev hatası: {type(exc).__name__}: {str(exc)[:120]}")
            try:
                from ui import monthly_backtest

                if monthly_backtest.due():
                    monthly_backtest.run()
            except Exception as exc:
                ops._log(f"zamanlı görev hatası: {type(exc).__name__}: {str(exc)[:120]}")
            # Gece hiperparametre taraması — öneri üretir, config'e UYGULAMAZ.
            p = _due("hyperopt", "03:00")
            if p:
                try:
                    from ui import nightly_hyperopt

                    _rep = nightly_hyperopt.run_nightly()
                    _best = _rep.get("best") or {}
                    ops._log(
                        f"gece hiperparametre taraması: en iyi "
                        f"{_best.get('ad', '?')} net %{float(_best.get('net_pct') or 0):.2f} "
                        f"({int(_rep.get('evaluated') or len(_rep.get('ranked') or []))} kombinasyon) — öneri, uygulanmadı · NO-GO")
                    _done("hyperopt", p)
                except Exception as exc:
                    ops._log(f"zamanlı görev hatası (hyperopt): {type(exc).__name__}: {str(exc)[:120]}")
            # Gece strateji taraması — gerçek veri, maliyet sonrası, BTC tutma
            # karşılaştırmalı. Yalnızca ÖNERİ; config'e UYGULANMAZ.
            p2 = _due("strateji_tarama", "03:30")
            if p2:
                try:
                    from ui import nightly_strategy_scan

                    _sr = nightly_strategy_scan.run_nightly()
                    _alfa = _sr.get("en_iyi_alfa") or {}
                    ops._log(
                        f"gece strateji taraması: en iyi alfa "
                        f"%{float(_alfa.get('excess_vs_bh_pct') or 0):.2f} "
                        f"({_alfa.get('symbol')} {_alfa.get('strategy')}) "
                        "— yalnızca öneri, uygulanmadı · NO-GO"
                    )
                    _bist = _sr.get("bist") or {}
                    if _bist.get("ok"):
                        _bal = _bist.get("en_iyi_al") or {}
                        _tab = _bist.get("taban_oos_10bar") or {}
                        ops._log(
                            f"gece BIST taraması: {_bist.get('evren')} hisse, "
                            f"en iyi AL {_bal.get('ad', '?')} "
                            f"ort %{float(_bal.get('ort') or 0):.2f} "
                            f"(taban %{float(_tab.get('ort') or 0):.2f}) "
                            "— yalnızca öneri, uygulanmadı · NO-GO"
                        )
                    _done("strateji_tarama", p2)
                except Exception as exc:
                    ops._log(f"zamanlı görev hatası (strateji tarama): {type(exc).__name__}: {str(exc)[:120]}")
            p = _due_hourly("health")
            if p:
                try:
                    ops.health_check()
                    try:
                        from ui import otonom_kontrol

                        _ok = otonom_kontrol.run()
                        _say = sum(
                            1 for v in _ok["surecler"].values()
                            if v.get("calisiyor")
                        )
                        ops._log(
                            f"otonom kontrol: {_say}/{len(_ok['surecler'])} süreç "
                            "canlı, durum dosyaları envanterlendi "
                            "(users/otonom_kontrol.json) — NO-GO korunur"
                        )
                    except Exception as exc:
                        ops._log(f"otonom kontrol hatası: {type(exc).__name__}")
                    # Ön yetki: insan gitmeden önce bıraktıysa ve kanıt eşikleri
                    # geçilirse arm et. Token yoksa hiçbir şey olmaz (kendi kendine
                    # yetkilendirme YOK).
                    try:
                        from ui import otonom_yetki as _oy_on

                        _on = _oy_on.on_yetki_durum()
                        if _on.get("var") and _on.get("gecerli"):
                            _r_on = _oy_on.on_yetki_arm()
                            ops._log(
                                "ön yetki: " + ("ARM edildi (kanıt geçti)"
                                                if _r_on.get("ok") else
                                                f"bekliyor — {str(_r_on.get('reason'))[:120]}")
                            )
                    except Exception as exc:
                        ops._log(f"ön yetki hatası: {type(exc).__name__}")
                    _done("health", p)
                except Exception as exc:
                    ops._log(f"sağlık kontrolü başarısız, tekrar denenecek: {type(exc).__name__}")
        except Exception as exc:
            ops._log(f"scheduler hata: {type(exc).__name__}: {str(exc)[:100]}")
        time.sleep(check_every)


if __name__ == "__main__":
    # Sadece proje .venv python'u scheduler olabilir (çift rapor/çalışma riski).
    if ".venv" in sys.executable.lower():
        run_forever()
