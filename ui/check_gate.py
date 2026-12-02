"""
20-CHECK GATE — her alım emrinden önce 20 kontrol, sırayla.

Biri bile başarısız olursa emir ATILMAZ ve hangi kontrolün engellediği loglanır.
Önceki 6 adımın (rejim, grid, ATR, ardışık zarar, MTF, korelasyon) tüm kontrolleri
buraya bağlanır. Limitler DEĞİŞMEZ.

Her sonuç kendi kontrol numarasını/metadata'sını açıkça taşır; bir kontrol
çalıştırılamazsa (ör. yedek kontrolü exception fırlatırsa) FAIL-CLOSED sayılır
ve sonraki kontrollerin etiketleri kaymaz.
"""

from __future__ import annotations

from typing import Any

from ui import (correlation_guard, market_regime, order_gate, risk_brakes,
                state_store, tr_scalper as t)

CHECKS = [
    "enabled = true",
    "confirmation phrase doğru",
    "STOP_FILE yok",
    "günlük zarar limiti",
    "trailing drawdown",
    "ani çöküş",
    "ardışık zarar < 3",
    "rejim AYI değil",
    "multi-timeframe onayı",
    "korelasyon < 0.85",
    "volatilite normal",
    "komisyon filtresi (3x)",
    "bakiye yeterli (%10)",
    "sembol işlem görüyor",
    "balina/haber koruması",
    "yedek sağlam mı (felaket kurtarma)",
    "OFI / L2 depth temiz",
    "skor güveni (%5-7)",
    "stale-data: tick yaşı < 60 sn",
    "edge kanıtı (DSR/PBO/OOS net)",
]


def run(symbol: str, price: float | None = None,
        expected_return: float | None = None,
        mode: str = "EMA50_PULLBACK") -> dict[str, Any]:
    """20 kontrolü sırayla çalıştır. SÜREKLİ KÜÇÜK KAR modunda 8/9 uyarlanır."""
    quick = str(mode).upper() == "QUICK_PROFIT"
    px = price if price is not None else t.price(symbol)
    results: list[dict[str, Any]] = []
    failed_at: int | None = None
    failed_msg = ""
    failed_check = ""

    def add(ok: bool, msg: str, ok_note: str = "OK", idx: int = 0) -> bool:
        """Kontrolü KENDİ numarasıyla kaydeder — atlanan kontrol sonrakileri kaydırmaz."""
        nonlocal failed_at, failed_msg, failed_check
        if idx <= 0:
            idx = len(results) + 1
        name = CHECKS[idx - 1] if 0 < idx <= len(CHECKS) else f"check {idx}"
        results.append({"no": idx, "check": name,
                        "ok": bool(ok), "note": msg if not ok else ok_note})
        if not ok and failed_at is None:
            failed_at = idx
            failed_msg = msg
            failed_check = name
        return ok

    # 1) enabled — merkezi kapı RED verirse de bu kontrol çalışmaya devam eder
    add(bool(t.cfg().get("enabled", False)), "enabled=false", "enabled=true ✅", idx=1)
    # 2) phrase
    add(t.is_phrase_confirmed(), "confirmation phrase doğrulanmadı", "phrase doğrulandı ✅", idx=2)
    # 3) STOP_FILE
    from ui import kill_switch as _ks

    _halted, _hreason = _ks.is_halted()
    _ks_ok = not (_ks.is_active() or _halted or t.stop_requested())
    add(_ks_ok,
        ("KILL_SWITCH aktif" if _ks.is_active() else
         f"HALT: {_hreason}" if _halted else "STOP_FILE var"),
        "kill-switch/HALT/STOP yok ✅", idx=3)
    # 4) günlük zarar
    st = t._load()
    risk_brakes.update_from_history(st.get("history", []))
    d, dmsg = risk_brakes.daily_loss_breached()
    w, wmsg = risk_brakes.weekly_loss_breached()
    add(not d and not w, dmsg or wmsg or "günlük/haftalık limit OK", idx=4)
    # 5) trailing drawdown
    dd, ddmsg = risk_brakes.drawdown_breached(risk_brakes.portfolio_balance())
    add(not dd, ddmsg or "drawdown OK", idx=5)
    # 6) ani çöküş
    cr, crmsg = risk_brakes.crash_detected(symbol)
    add(not cr, crmsg or "ani çöküş yok", idx=6)
    # 7) ardışık zarar
    ls, lsmsg = market_regime.loss_streak_block(st)
    add(not ls, lsmsg or "ardışık zarar < 3", idx=7)
    # 8) rejim — EMA50'de AYI alınmaz; SÜREKLİ KÜÇÜK KAR'da AYI'da %7 + RSI<25
    reg = market_regime.regime(symbol)
    if quick:
        add(True, "", ok_note=f"rejim={reg['name']} — AYI ise %7 pozisyon + RSI<25", idx=8)
    else:
        add(not reg["bear"], f"rejim={reg['name']} (AYI ise alınmaz)", idx=8)
    # 9) MTF — SÜREKLİ KÜÇÜK KAR 1s RSI+BB ile çalışır, günlük/4s MTF aranmaz
    if quick:
        results.append({"no": 9, "check": CHECKS[8], "ok": True,
                        "note": "SÜREKLİ KÜÇÜK KAR — MTF aranmaz (1s RSI + Bollinger)"})
    elif reg["range"]:
        results.append({"no": 9, "check": CHECKS[8], "ok": True,
                        "note": "GRID modu — MTF onayı aranmaz"})
    else:
        mtf = market_regime.mtf_confirm(symbol)
        add(mtf["ok"], f"günlük={'OK' if mtf['daily'] else 'NO'} / 4s={'OK' if mtf['h4'] else 'NO'}", idx=9)
    # 10) korelasyon
    open_sym = st.get("position", {}).get("symbol") if st.get("position") else None
    cg = correlation_guard.guard_entry(open_sym, symbol)
    add(cg["allowed"], cg["reason"], idx=10)
    # 11) volatilite + order book satış baskısı (aynı kontrol)
    vol, volmsg = t.volatility_block(symbol)
    bmsg = ""
    try:
        from ui import live_feed

        bmsg = live_feed.book_block()
    except Exception as exc:
        bmsg = f"order book kontrolü çalıştırılamadı ({type(exc).__name__}) — fail-closed"
    add(not vol and not bmsg, bmsg or volmsg or "volatilite normal",
        "volatilite normal, order book OK ✅", idx=11)
    # 12) komisyon filtresi
    qty_guess = (t.position_size_try() / px) if px and px > 0 else 0
    comm_ok, comm_msg = t.commission_gate(
        symbol, expected_return or t.TAKE_PROFIT_EXPECTED, qty_guess, px or 1)
    add(comm_ok, comm_msg or "komisyon OK", idx=12)
    # 13) bakiye
    bal = t.available_try()
    size = t.position_size_try(bal)
    add(bal > 0 and size <= bal * 0.10 + 0.01,
        f"bakiye {bal:.2f} TL, işlem {size:.2f} TL (≤%10)", idx=13)
    # 14) sembol
    tradable = t.tradeable_pairs()
    add(symbol in tradable, f"sembol {symbol} {'işlem görüyor' if symbol in tradable else 'listede yok'}", idx=14)
    # 15) balina/haber koruması (5 dk %3+ hareket -> 30 dk bekle)
    try:
        from ui import whale_guard

        wg = whale_guard.check(symbol)
        add(not wg["blocked"], wg["reason"],
            f"5dk hareket %{wg['move_pct']:.2f} — normal ✅", idx=15)
    except Exception as exc:
        add(False, f"balina kontrolü çalıştırılamadı ({type(exc).__name__}) — fail-closed", idx=15)
    # 16) yedek sağlam mı (felaket kurtarma) — exception = FAIL-CLOSED, asla sessizce atlanmaz
    try:
        from ui import disaster_recovery

        corrupt = disaster_recovery.block_on_corrupt()
        add(not corrupt, "YEDEK BOZUK — işlem yapılmıyor", "yedek sağlam ✅", idx=16)
    except Exception as exc:
        add(False, f"YEDEK KONTROLÜ ÇALIŞTIRILAMADI ({type(exc).__name__}) — fail-closed", idx=16)
    # 17) OFI / L2 depth — sadece Sürekli Küçük Kar modunda alım freni
    if quick:
        try:
            from ui import order_flow
            ofi = order_flow.check(symbol)
            add(ofi["ok"], f"OFI: {ofi['state']} — {ofi['reason']}",
                f"OFI Temiz ✅ (bid %{ofi['bid_pct']}, spread %{ofi['spread_pct']:.2f})", idx=17)
        except Exception as exc:
            add(False, f"OFI kontrolü çalıştırılamadı ({type(exc).__name__}) — fail-closed", idx=17)
    else:
        results.append({"no": 17, "check": CHECKS[16], "ok": True,
                        "note": "EMA50 modu — OFI freni uygulanmaz"})
    # 18) Skor güveniyle boyutlandırma — üst limit %7
    if quick:
        add(True, "", "Skor 35-50: %5 · 50-70: %6 · 70+: %7 · üst limit %7 ✅", idx=18)
    else:
        results.append({"no": 18, "check": CHECKS[17], "ok": True,
                        "note": "EMA50 modu — sabit pozisyon"})
    # 19) Stale-data — tick yaşı < 60 sn (WS/REST en tazesi)
    try:
        from ui import safety_guards
        fresh, msg = safety_guards.stale_check()
        add(fresh, msg, f"tick taze ✅ ({msg})", idx=19)
    except Exception as exc:
        add(False, f"stale kontrolü çalıştırılamadı ({type(exc).__name__}) — fail-closed", idx=19)
    # 20) EDGE KANITI — maliyet sonrası, çoklu-test düzeltmesinden geçmiş
    # kanıt yoksa emir YOK. Fail-closed: dosya yoksa/bozuksa RED.
    edge_ok, edge_msg = order_gate.edge_gate()
    add(edge_ok, edge_msg, "edge kanıtı var ✅", idx=20)

    passed = sum(1 for r in results if r["ok"])
    # Bölüm 11: her gateway kararı eklemeli denetim kaydına (fiyat/tutar yok).
    state_store.audit("GATE_DECISION", {
        "symbol": symbol, "decision": "PASS" if failed_at is None else "BLOCK",
        "source": "check_gate", "failed_check": failed_check or "—",
    })
    return {
        "symbol": symbol,
        "passed": passed,
        "total": len(results),
        "ok": failed_at is None,
        "failed_at": failed_at,
        "failed_msg": failed_msg,
        "failed_check": failed_check,
        "results": results,
        "summary": (f"{passed}/{len(results)} GEÇTİ" if failed_at is None
                    else f"{passed}/{len(results)} GEÇTİ — Başarısız: {failed_at}. "
                         f"{failed_check or (CHECKS[failed_at-1] if 0 < failed_at <= len(CHECKS) else '?')}: {failed_msg}"),
    }


def _last_path():
    return t.ROOT / "users" / "last_gate.json"


def last() -> dict[str, Any]:
    """Panel için son gate sonucu."""
    d = state_store.read_json(_last_path(), default={})
    return d if isinstance(d, dict) else {}


def save(result: dict[str, Any]) -> None:
    # Bölüm 11: son gate kararı atomik yazılır (yarım JSON paneli bozmasın).
    state_store.atomic_write_json(_last_path(), result)
