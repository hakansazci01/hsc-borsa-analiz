"""
Kalıcı Binance TR kâr odaklı çalışma döngüsü.

- Bilgisayar açık olduğu sürece çalışır; STOP dosyası oluşturulana kadar durmaz.
- Her turda beklenmeyen hata oluşsa bile loglar ve devam eder (self-healing).
- Kâr odaklı: TP'ye/zirve-stop'a/breakeven'e erişince satar, kârla pozisyon büyütür.
- Durdurma: ui.tr_scalper.STOP_FILE oluşturmak (paneldeki düğme).
"""

from __future__ import annotations

import contextlib
import os
import sys
import time

from ui import auth, tr_scalper

LOG = auth.USERS_DIR / "tr_scalper.log"
RUN_FLAG = auth.USERS_DIR / "TR_SCALPER_RUN"
LOCK = auth.USERS_DIR / "TR_SCALPER_LOCK"
INTERVAL = 5    # HSC-AMM: 5 sn tur (BTC/ETH, WS fiyat) — eski sistem 12. turda bir (60 sn)

# 1-dk scalper KAPALI: tüm döngü günlük EMA50 motorunu çağırır.
CYCLE = tr_scalper.cycle   # günlük EMA50 (1dk scalper kaldırıldı)


def _pid_alive(pid: int) -> bool:
    """PID yaşayan bir MOTOR mu? (wslhost.exe gibi PID yeniden kullanımını engelle)."""
    try:
        import psutil

        p = psutil.Process(pid)
        cmd = " ".join(p.cmdline() or [])
        exe = (p.exe() or "").lower()
        return "python" in exe and "ui.tr_runner" in cmd
    except Exception:
        return False


def _acquire_lock() -> bool:
    """Atomik kilit: aynı anda birden fazla motorun emir atmasını engelle."""
    for _attempt in range(2):
        try:
            fd = os.open(LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode("utf-8"))
            os.close(fd)
            return True
        except FileExistsError:
            try:
                old = int(LOCK.read_text(encoding="utf-8").strip() or 0)
            except Exception:
                old = 0
            if old and _pid_alive(old):
                return False
            try:
                LOCK.unlink(missing_ok=True)
            except OSError:
                return False
    return False


def _release_lock() -> None:
    try:
        if LOCK.exists() and int(LOCK.read_text(encoding="utf-8").strip() or 0) == os.getpid():
            LOCK.unlink(missing_ok=True)
    except (OSError, ValueError):
        pass


def _log(msg: str) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except OSError:
        pass


def _live_requested() -> bool:
    """P0-12 — canlı istek kararı TEK yetki okuyucusundan. Hata → KAPALI."""
    try:
        from ui import order_gate

        return bool(order_gate.canli_bayraklar().get("gateway"))
    except Exception:
        return False


def _startup_reconciliation() -> None:
    """Kapı 5 — motor başlarken mutabakat durumunu YEREL olarak doğrula.

    HARD RULES: AĞ ÇAĞRISI YOK, emir YOK. LIVE+env onayı bugün aslında asla
    oluşmamalı; oluşursa borsaya bağlanmak YERINE fail-closed davranılır ve
    gateway zaten `reconciliation_missing` RED verir. Paper modda yalnızca
    NOT_REQUIRED durumu yazılır (yine yerel, yine ağsız).
    """
    from ui import order_integrity as oi

    try:
        from ui import reconciliation as _rec

        _rs = _rec.check_and_record()
        _log(f"MUTABAKAT: {'temiz' if _rs.get('clean') else 'fark'} "
             f"(vuruş {_rs.get('strikes')}/{_rec.STRIKE_LIMIT}, "
             f"kilit={bool(_rs.get('blocked'))})")
    except Exception as exc:
        _log(f"MUTABAKAT: kontrol hatası ({type(exc).__name__})")

    if _live_requested():
        try:
            ok, reason = oi.require_reconciliation()
        except Exception:
            ok, reason = False, "reconciliation_unreadable"
        if ok:
            _log(f"KAPı5: mutabakat mevcut ({reason}) — ağ çağrısı YOK")
        else:
            # Borsadan okuma YAPMIYORUZ; eksik mutabakat emir kapısını kilitler.
            _log(f"KAPı5: mutabakat EKSİK ({reason}) — emir kapısı RED, ağ çağrısı YOK")
        return
    try:
        oi.mark_not_required()
        _log("KAPı5: paper mod — NOT_REQUIRED kaydedildi (ağ çağrısı YOK)")
    except Exception:
        _log("KAPı5: NOT_REQUIRED yazılamadı — fail-closed, emir kapısı RED kalır")


def run_forever() -> None:
    RUN_FLAG.parent.mkdir(parents=True, exist_ok=True)
    if not _acquire_lock():
        _log("ZATEN ÇALIŞAN MOTOR VAR — bu örnek çıkıyor (çift emir riski)")
        return
    RUN_FLAG.write_text("running", encoding="utf-8")
    # PAPER-ONLY: motor artık START sırasında STOP dosyasını SİLMEZ.
    # Bir önceki sürüm STOP'u silip acil durdurmayı 60 sn içinde geri alıyordu.
    _log("KALICI MOTOR BAŞLADI — paper-only (gerçek emir kapısı kapalı)")
    try:
        from ui import error_log as _el_start

        _el_start.ensure_store()
    except Exception:
        pass
    # Kapı 5 — döngüye girmeden ÖNCE yerel mutabakat durumu doğrulanır/kaydedilir.
    # Ağ çağrısı YOK; LIVE istense bile borsaya bağlanılmaz, fail-closed kalınır.
    _startup_reconciliation()
    # WS market + user data stream'i KALICI motor başlatır.
    # launch_all.py kısa ömürlü; oradaki daemon thread'ler süreç çıkınca ölüyordu.
    try:
        from ui import ws_feed
        ws_feed.start()
    except Exception as exc:
        _log(f"WS başlatılamadı (REST yedekte): {type(exc).__name__}")
    # TradingView webhook alıcısı — yalnızca sinyal kaydı, emir YOK.
    try:
        from ui import webhook_receiver as _whr

        _wh = _whr.start()
        _log(f"WEBHOOK alıcı: {_wh.get('host')}:{_wh.get('port')} "
             f"running={_wh.get('running')} "
             f"secret={'var' if _wh.get('secret_configured') else 'YOK — istekler reddedilir'}"
             " — sinyal kaydı, emir yok")
    except Exception as exc:
        _log(f"WEBHOOK alıcı başlatılamadı: {type(exc).__name__}")
    # Telegram kontrolü — yalnızca izinli sohbet; yapılandırma yoksa kapalı.
    try:
        from ui import telegram_control as _tgc

        _tg = _tgc.start()
        _log(f"TELEGRAM kontrol: running={_tg.get('running')} "
             f"configured={_tg.get('configured')} "
             f"izinli={_tg.get('allowlist_count')} — /bakiye /durum /durdur")
    except Exception as exc:
        _log(f"TELEGRAM kontrol başlatılamadı: {type(exc).__name__}")
    # BTC Akıllı Asistanı — sürekli gözlem/durum kaydı (emir YOK, NO-GO).
    try:
        from ui import btc_asistan_runner as _btcr

        _btc = _btcr.start()
        _log(f"BTC ASİSTAN: running={_btc.get('running')} "
             f"poll={_btc.get('poll_sec')}sn — yalnızca danışmanlık, emir yok")
    except Exception as exc:
        _log(f"BTC asistanı başlatılamadı: {type(exc).__name__}")
    try:
        while True:
            try:
                # Kilit baskasina gectiyse bu ornek cikar (cift emir riski).
                if int(LOCK.read_text(encoding="utf-8").strip() or 0) != os.getpid():
                    _log("Kilit baska PID'de — cift emir riski, çıkıyorum")
                    return
                # İki STOP dosyası da geçerli: eski kullanıcı dosyası "users/STOP"
                # ve motor dosyası "users/TR_SCALPER_STOP" (bkz. denetim K2).
                from ui import kill_switch as _ks

                _halted, _hreason = _ks.is_halted()
                if _ks.is_active() or tr_scalper.stop_requested() or _halted:
                    RUN_FLAG.unlink(missing_ok=True)
                    _log(f"KILL_SWITCH/HALT/STOP — durduruluyor ({_hreason or 'kill switch'})")
                    return
                # HSC-AMM — her 5 sn. Eski 30 coin taraması 12. turda bir (60 sn).
                lines: list[str] = []
                # Kalp her 5 sn turunda atılmalı — eski kod 60 sn'de bir atıyordu
                # ve watchdog motoru "ölü" sanıp gereksiz restart ediyordu.
                with contextlib.suppress(Exception):
                    tr_scalper._beat(int(tr_scalper._load().get("cycle_count", 0)) + 1)
                # PAPER-ONLY: doğrudan gerçek emir atan 5 sn döngüsü KAPALI.
                # Yalnızca İNSAN çift kilidi açıksa çalışır; otonom yetki
                # kendi kanıt kapısından (ui.otonom_yetki) yürür.
                from ui import order_gate
                if order_gate.insan_kilidi():
                    try:
                        from ui import net_profit_engine
                        lines += net_profit_engine.step()
                    except Exception as exc:
                        lines.append(f"NET_KAR hata: {type(exc).__name__}: {exc}")
                _fast_tick = globals().get("_fast_tick", 0) + 1
                globals()["_fast_tick"] = _fast_tick
                if _fast_tick % 12 == 0:
                    lines += CYCLE()
                try:
                    from ui import webhook_receiver as _whr2

                    lines += _whr2.poll_lines()
                except Exception:
                    pass
                for line in lines:
                    _log(line)
                try:
                    from ui import tr_journal

                    pos = tr_scalper._load().get("position")
                    kind = "emir" if any(
                        x.startswith(("AL ", "SAT ")) for x in lines
                    ) else "tarama"
                    tr_journal.append(lines, pos, kind)
                except Exception:
                    pass
            except Exception as exc:  # self-healing: tek hata tüm sistemi öldürmez
                _log(f"HATA ({type(exc).__name__}): {str(exc)[:150]} — devam ediliyor")
                try:
                    from ui import error_log as _el

                    _el.record_error(
                        "TR_RUNNER_LOOP",
                        type(exc).__name__,
                        what="tr_runner ana döngüsünde istisna",
                        why=str(exc)[:200],
                        action="self-healing: tur atlandı, döngü devam ediyor",
                    )
                except Exception:
                    pass
            time.sleep(INTERVAL)
    finally:
        _release_lock()


if __name__ == "__main__":
    # Sadece proje .venv python'u motor olabilir (çift emir riski).
    if ".venv" in sys.executable.lower():
        run_forever()
