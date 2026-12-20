"""
Tam otonom operasyon katmanı — watchdog, bildirim, yedekleme, sağlık, strateji denetimi.

GÜVENLİK KİLİTLERİNE DOKUNMAZ: enabled, confirmation_phrase, STOP_FILE,
dinamik %10 işlem, dinamik günlük limit, trailing DD %8, kâr kilidi +50.
Sanal mod / all-in mod YOK. Sadece gerçek Binance TR.
"""

from __future__ import annotations

import contextlib
import csv
import json
import shutil
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from ui import auth, notify, state_store, tr_scalper

ROOT = Path(__file__).resolve().parent.parent
LOG = auth.USERS_DIR / "autonomous_ops.log"
MAX_LOG_BYTES = 10 * 1024 * 1024
BACKUPS = ROOT / "backups"
HEALTH = auth.USERS_DIR / "health_state.json"


def _log(msg: str) -> None:
    # Bölüm 7: loglara anahtar/token benzeri değerler asla yazılmaz.
    line = notify.scrub_secrets(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}")
    print(line, flush=True)
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        if LOG.exists() and LOG.stat().st_size > MAX_LOG_BYTES:
            archive = LOG.with_name(f"autonomous_ops_{time.strftime('%Y%m%d_%H%M%S')}.log")
            shutil.move(str(LOG), str(archive))
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(line + "\n")
    except Exception:
        pass


def _runtime_settings(settings: dict[str, Any] | None = None) -> dict[str, Any]:
    """Bildirim ayarlarını tek yerden oku. `settings` verilirse test override'ıdır."""
    if settings is not None:
        return settings
    try:
        import streamlit as st

        runtime = st.session_state.get("settings")
        if runtime:
            return runtime
    except Exception:
        pass
    try:
        from ui.core import default_settings

        return default_settings()
    except Exception:
        return {}


def _notifications_enabled(settings: dict[str, Any] | None = None) -> bool:
    """GİZLİLİK KİLİDİ: hiçbir dış kanal açık değilse dışa hiç çıkılmaz."""
    alerts = (_runtime_settings(settings).get("alerts") or {})
    return any(
        bool(alerts.get(key, False))
        for key in ("ntfy_enabled", "telegram_enabled", "email_enabled")
    )


def _safe_payload(title: str, msg: str) -> str:
    """Bildirim yükünü yalnızca durum satırlarına indirger (Bölüm 7).

    Bakiye / K-Z / emir no / adet / pozisyon satırları burada düşer;
    'BOT YAŞIYOR', 'Bot: AÇIK', 'HALT oldu' gibi durumlar korunur.
    """
    return notify.status_only(f"{title}\n{msg}")


def _send(title: str, msg: str, settings: dict[str, Any] | None = None) -> bool:
    """TÜM dış bildirimlerin tek çıkış noktası.

    Eskiden `notify.send_ntfy` doğrudan çağrılır ve `alerts.ntfy_enabled`
    yok sayılırdı. Artık önce kilit kontrol edilir, yük `_safe_payload` ile
    durum metnine indirgenir, sonra etkin kanallara `notify.send_notification`
    üzerinden gönderilir (kanal başına bayraklar yine notify.py'de doğrulanır).
    Testler `settings=` ile enjekte edebilir.
    """
    return send_explain(title, msg, settings)[0]


def send_explain(title: str, msg: str,
                 settings: dict[str, Any] | None = None) -> tuple[bool, str]:
    """`_send` ile aynı davranış + denetim için NEDEN kodu (#29).

    Bildirim kanalı kapalıyken "hata" yerine "kanal_kapalı" döner; gerçek
    gönderim istisnası tipiyle kaydedilir. Yeni dış çağrı YOK, emir YOK.
    """
    settings = _runtime_settings(settings)
    if not _notifications_enabled(settings):
        return False, "kanal_kapalı"
    try:
        results = notify.send_notification(_safe_payload(title, msg), settings)
        ok = any(sent for _channel, sent, _detail in results)
        return ok, "ok" if ok else "kanal_yok"
    except Exception as exc:
        return False, f"gönderim_hatası:{type(exc).__name__}"


# --------------------------------------------------------- trade bildirimi
def trade_notification(symbol: str, side: str, qty: float, buy_px: float,
                       sell_px: float, net_pnl: float, balance: float) -> bool:
    """İşlem DURUMU bildirilir; tutar/adet/bakiye dışa asla çıkmaz (Bölüm 7).

    Parametreler çağrı uyumluluğu için korunur; değerleri bildirime girmez.
    """
    state_store.audit("ORDER_RESULT", {"symbol": symbol, "side": side,
                                       "source": "autonomous_ops"})
    return _send("HSC GERÇEK İŞLEM", "İŞLEM TAMAMLANDI")


def alive_signal() -> str:
    """Saatlik 'BOT YAŞIYOR' sinyali — 2 saat gelmezse bot durdu anlaşılır.

    Döndürülen yerel metin panel/teşhis içindir; dışa gönderilen yük `_send`
    içinde `_safe_payload` ile süzülür: yalnızca 'BOT YAŞIYOR', 'Bot: AÇIK',
    'Son cycle' gibi durum satırları kalır; bakiye/pozisyon satırları düşer.
    """
    from ui import tr_monitor

    bal = tr_scalper.available_try()
    pos = tr_monitor.live_metrics()["position"]
    gate = tr_scalper.config_gate()
    try:
        # Doğru kaynak motor nabzıdır (tr_scalper.MOTOR_HEARTBEAT).
        # Eski kod tanımsız `autonomous.HEARTBEAT` kullanıyor, NameError
        # yutulup yaş=999999 (16666 dk) yanlış mesajı gönderiliyordu.
        hb = state_store.read_json(tr_scalper.MOTOR_HEARTBEAT, default={})
        age = int(time.time() - float(hb.get("ts", 0)))
    except Exception:
        age = 999999
    open_txt = "AÇIK" if not gate and not tr_scalper.STOP_FILE.exists() else "KAPALI"
    pos_txt = (f"{pos['symbol']} · ₺{pos['cost']:.2f} · {age//60} dk"
               if pos else "yok")
    msg = (
        f"BOT YAŞIYOR\n"
        f"Saat: {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"Bot: {open_txt}\n"
        f"Bakiye: {bal:,.2f} TL\n"
        f"Son cycle: {age//60} dk {age%60} sn önce\n"
        f"Açık pozisyon: {pos_txt}"
    )
    _send("HSC BOT YAŞIYOR", msg)
    _log("yaşam sinyali gönderildi")
    return msg


# ------------------------------------------------------- Kapı 9: haftalık denetim
WEEKLY_REPORT_NAME = "weekly_report.json"  # dosya ADI; yol her çağrıda türetilir


def _weekly_report_path() -> Path:
    """Yol HER ÇAĞRIDA auth.USERS_DIR'den türetilir (canlı/test izolasyonu)."""
    return auth.USERS_DIR / WEEKLY_REPORT_NAME


def _as_datetime(value: Any) -> datetime | None:
    """Yerel kayıt zamanını datetime'a çevir; bozuksa None (uydurma yok)."""
    if isinstance(value, datetime):
        out = value
    else:
        text = str(value or "").strip()[:19]
        if not text:
            return None
        try:
            out = datetime.fromisoformat(text)
        except ValueError:
            try:
                out = datetime.strptime(text[:10], "%Y-%m-%d")
            except ValueError:
                return None
    return out.replace(tzinfo=None) if out.tzinfo is not None else out


def _to_float(value: Any) -> float:
    try:
        number = float(value or 0)
    except (TypeError, ValueError):
        return 0.0
    return number if number == number and abs(number) != float("inf") else 0.0


def _is_reject_event(event: Any) -> bool:
    name = str(event or "").upper()
    return ("REJECT" in name or "REDD" in name or name.startswith(("RED", "RET")))


def _local_rejects(since: datetime) -> list[dict[str, Any]]:
    """Yerel append-only denetim kaydındaki ret olaylarını oku (AĞ YOK)."""
    path = auth.USERS_DIR / state_store.AUDIT_FILE
    rows: list[dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if isinstance(row, dict) and _is_reject_event(row.get("event")):
                rows.append(row)
    except OSError:
        pass
    return [r for r in rows
            if (ts := _as_datetime(r.get("at") or r.get("time"))) is not None
            and ts >= since]


def _local_trade_rows() -> list[dict[str, Any]]:
    p = ROOT / "trades.csv"
    if not p.exists():
        return []
    try:
        with p.open(encoding="utf-8-sig", newline="") as fh:
            return list(csv.DictReader(fh))
    except OSError:
        return []


def weekly_metrics(
    trades: list[dict[str, Any]] | None = None,
    rejects: list[dict[str, Any]] | None = None,
    *,
    days: int = 7,
    now: datetime | None = None,
    equity_curve: list[Any] | None = None,
) -> dict[str, Any]:
    """Kapı 9 ölçümleri — işlem/ret sayısı, net Kar/Zarar, komisyon, max düşüş.

    Tüm veri YERELdir: trades.csv + append-only denetim kaydı. Parametreler
    test/enjeksiyon içindir; hiçbiri ağ çağrısı yapmaz, emir üretmez.
    Eski ``weekly_report`` anahtarları (trades/win_rate/net_pnl/best/worst/fees)
    korunur; yenileri eklenir.
    """
    from ui.equity_report import max_drawdown as _max_drawdown

    now_dt = now or datetime.now()
    since = now_dt - timedelta(days=max(1, int(days)))

    def _in_window(row: dict[str, Any]) -> bool:
        ts = _as_datetime(row.get("tarih") or row.get("date") or row.get("at"))
        return ts is not None and ts >= since

    trade_rows = [r for r in (trades if trades is not None else _local_trade_rows())
                  if isinstance(r, dict) and _in_window(r)]
    reject_rows = [r for r in (rejects if rejects is not None else _local_rejects(since))
                   if isinstance(r, dict) and _in_window(r)]

    pnls = [_to_float(r.get("net_kar_zarar", r.get("net_pnl", 0))) for r in trade_rows]
    fees = [_to_float(r.get("komisyon", r.get("commission", r.get("fee", 0))))
            for r in trade_rows]
    wins = sum(1 for x in pnls if x > 0)

    if equity_curve is not None:
        curve = list(equity_curve)
    else:
        curve = [0.0]
        running = 0.0
        for value in pnls:
            running += value
            curve.append(running)

    return {
        "at": now_dt.strftime("%Y-%m-%d %H:%M:%S"),
        "week": now_dt.strftime("%Y-%m-%d"),
        "period_days": days,
        "from": since.strftime("%Y-%m-%d"),
        "to": now_dt.strftime("%Y-%m-%d"),
        # eski anahtarlar (geriye uyumluluk)
        "trades": len(trade_rows),
        "win_rate": round(wins / len(pnls) * 100, 1) if pnls else 0.0,
        "net_pnl": round(sum(pnls), 2),
        "best": round(max(pnls), 2) if pnls else 0.0,
        "worst": round(min(pnls), 2) if pnls else 0.0,
        "fees": round(sum(fees), 4),
        # Kapı 9 — yeni zorunlu alanlar
        "trade_count": len(trade_rows),
        "reject_count": len(reject_rows),
        "total_commission": round(sum(fees), 4),
        "max_drawdown": _max_drawdown(curve),
    }


def weekly_report(notify: bool = True) -> dict[str, Any]:
    """Pazartesi 09:00 — haftalık özet YEREL dosyaya yazılır, durum bildirilir.

    Sayısal içerik yalnızca ``users/weekly_report.json`` dosyasındadır;
    bildirim status-only kalır (P1 gizliliği). Denetim kaydı maskelenir.
    """
    metrics = weekly_metrics()
    path = _weekly_report_path()
    written = True
    try:
        # Geçici dosya + fsync + atomic replace — yarım JSON asla görünmez.
        state_store.atomic_write_json(path, metrics)
    except Exception:
        written = False
        _log("haftalık rapor yazılamadı")

    # Tutarlar denetim kaydına ham girmez: mask_payload maskeler (net_pnl,
    # total_commission -> [REDACTED]); max_drawdown baştan REDACTED gönderilir.
    state_store.audit("WEEKLY_REPORT", {
        "source": "autonomous_ops",
        "status": "WRITTEN" if written else "WRITE_FAILED",
        "period_days": metrics["period_days"],
        "trades": metrics["trades"],
        "reject_count": metrics["reject_count"],
        "net_pnl": metrics["net_pnl"],
        "total_commission": metrics["total_commission"],
        "max_drawdown": state_store.REDACTED,
    })

    # Bölüm 7: raporun sayısal içeriği yerel raporda kalır;
    # bildirim yalnızca hazır durumunu taşır.
    msg = "HAFTALIK RAPOR HAZIR — detaylar yerel raporda"
    if notify:
        _send("HSC HAFTALIK RAPOR", msg)
        _log("haftalık rapor gönderildi")
    else:
        _log("haftalık rapor hazırlandı")
    return metrics


def api_resilience() -> dict[str, Any]:
    """Binance TR API bakım koruması: 5 dk arayla 3 deneme, sonra bildir."""
    bal = None
    failures = 0
    for attempt in range(3):
        try:
            bal = tr_scalper.available_try()
            if bal and bal > 0:
                return {"ok": True, "attempts": attempt + 1, "balance": bal}
            raise ValueError("bakiye okunamadı")
        except Exception as exc:
            failures += 1
            _log(f"API deneme {attempt+1}/3 başarısız: {type(exc).__name__}")
            if failures < 3:
                time.sleep(300)  # 5 dakika bekle
    _send("HSC BİNANCE TR BAKIMDA",
          "BINANCE TR API 3 denemede cevap vermedi — bot bekliyor, "
          "yeni alım yok. Lütfen kontrol et.")
    return {"ok": False, "attempts": 3, "balance": None}


def _brake_status(reason: str) -> str:
    """Fren gerekçesini finansal değer taşımayan duruma çevirir (Bölüm 7).

    Gerekçe metnindeki tutar/yüzde/adet bilgileri ASLA dışarı aktarılmaz;
    yalnızca eşleşen durum cümlesi gönderilir.
    """
    value = (reason or "").lower()
    if "halt" in value or "durdur" in value:
        return "HALT oldu"
    if "kill" in value or "öldür" in value:
        return "Kill-switch aktif"
    if "fren" in value or "zarar" in value or "limit" in value or "dd" in value:
        return "Fren devreye girdi"
    if "dur" in value or "stop" in value or "ayi" in value or "rejim" in value:
        return "Bot durdu"
    return "Bot durdu"


def brake_notification(reason: str) -> bool:
    """Fren olayını yalnızca durum cümlesiyle bildirir; sebep metni sızmaz."""
    state_store.audit("BRAKE", {"source": "autonomous_ops",
                                "reason": _brake_status(reason)})
    return _send("HSC FREN", _brake_status(reason))


# --------------------------------------------------------- günlük özet
DAILY_REPORT = ROOT / "users" / "daily_report.json"


def daily_report_data() -> dict[str, Any]:
    """23:00 net rakam — vaat değil, gerçek kayıtlar."""
    import csv

    from ui import motor_ledger, risk_brakes, tp_proof, trade_stats

    today = time.strftime("%Y-%m-%d")
    rows: list[dict[str, Any]] = []
    p = ROOT / "trades.csv"
    if p.exists():
        with p.open(encoding="utf-8-sig", newline="") as fh:
            rows = [r for r in csv.DictReader(fh)
                    if str(r.get("tarih", "")).startswith(today)]
    pnls = [float(r.get("net_kar_zarar", 0) or 0) for r in rows]
    wins = sum(1 for x in pnls if x > 0)
    losses = sum(1 for x in pnls if x < 0)
    st = tr_scalper._load()
    pos_list = st.get("positions") or []
    pos = st.get("position") or (pos_list[0] if pos_list else None)
    pos_txt = ("Yok" if not pos else
               f"{pos.get('symbol')} · {pos.get('qty')} adet @ {float(pos.get('avg_entry', 0)):.8f} "
               f"· ₺{float(pos.get('cost', 0)):.2f}")
    br = risk_brakes.status()
    stt = trade_stats.stats()
    return {
        "at": time.strftime("%Y-%m-%d %H:%M:%S"), "day": today,
        "trades": len(pnls), "wins": wins, "losses": losses,
        "win_rate": round(wins / len(pnls) * 100, 1) if pnls else 0.0,
        "today_net": round(sum(pnls), 2),
        "week_net": stt["week_net"],
        "balance": br["balance"], "open_position": pos_txt,
        "tp_proof": tp_proof.count(),
        "motor_ledger": motor_ledger.summary_text(),
        "bot": "AÇIK" if not tr_scalper.STOP_FILE.exists() else "KAPALI (STOP)",
    }


def daily_summary(notify: bool = True) -> str:
    d = daily_report_data()
    msg = (
        f"GÜNLÜK ÖZET / GÜNLÜK RAPOR — {d['day']}\n"
        f"Bugün işlem: {d['trades']} (kârlı {d['wins']} / zararlı {d['losses']})\n"
        f"Win rate: %{d['win_rate']}\n"
        f"Bugün net Kar/Zarar: {d['today_net']:+.2f} TL\n"
        f"Son 7 gün net: {d['week_net']:+.2f} TL\n"
        f"Güncel kasa / Bakiye: ₺{d['balance']:,.2f}\n"
        f"Açık pozisyon: {d['open_position']}\n"
        f"Gerçek TP kanıtı: {d['tp_proof']}\n"
        f"Motor defteri: {d['motor_ledger']}\n"
        f"Bot: {d['bot']}"
    )
    with contextlib.suppress(Exception):
        state_store.atomic_write_json(DAILY_REPORT, d)
    # Bölüm 7: log yalnızca durum yazar; sayısal özet yerel JSON'da kalır.
    _log("günlük rapor hazırlandı")
    # İş 3 — günlük Kar/Zarar özeti TEK bildirim noktasından, günde bir kez.
    with contextlib.suppress(Exception):
        from ui import bildirimler

        bildirimler.gunluk_ozet_bildir(d["day"], net=d["today_net"],
                                      islem=d["trades"])
    if notify:
        _send("HSC GÜNLÜK RAPOR", "GÜNLÜK RAPOR HAZIR")
    return msg


# --------------------------------------------------------- yedekleme
# Yedekleme TEK yerde: ui.disaster_recovery.backup()
# (günlük 00:00 ve işlem sonrası aynı fonksiyonu çağırır)


# --------------------------------------------------------- sağlık kontrolü
def health_check() -> dict[str, Any]:
    failed = 0
    errors: list[str] = []
    bal = None
    for _attempt in range(10):
        try:
            bal = tr_scalper.available_try()
            if bal and bal > 0:
                failed = 0
                break
            raise ValueError("bakiye okunamadı")
        except Exception as exc:
            failed += 1
            errors.append(f"{type(exc).__name__}: {str(exc)[:60]}")
            if failed >= 10:
                break
            time.sleep(30)
    tr_monitor_history() if False else []
    st = state_store.read_json(HEALTH, default={})
    if not isinstance(st, dict):
        st = {}
    last_ok = st.get("last_ok_at", "—")
    result = {
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "api_ok": bal is not None and bal > 0,
        "balance": bal,
        "failures": failed,
        "errors": errors[-3:],
        "last_ok_at": last_ok,
        "stop_file": tr_scalper.STOP_FILE.exists(),
    }
    state_store.atomic_write_json(HEALTH, result)
    if failed >= 10:
        _send("HSC SAĞLIK UYARISI", "10 üst üste API başarısızlığı — bot duruyor, kontrol et")
    elif failed:
        _log("sağlık kontrolü uyarı: API hatası")
    else:
        _log("sağlık kontrolü OK")
    return result


def tr_monitor_history() -> list[dict[str, Any]]:
    return []


# --------------------------------------------------------- strateji değerlendirme
def weekly_strategy_review() -> dict[str, Any]:
    """Pazar 00:00 — son 7 gün trades.csv, win rate < %40 ve zarar > -50 TL ise DUR."""
    p = ROOT / "trades.csv"
    rows: list[dict[str, Any]] = []
    if p.exists():
        with p.open(encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh):
                try:
                    d = datetime.strptime(str(r.get("tarih", ""))[:10], "%Y-%m-%d")
                except Exception:
                    continue
                if d >= datetime.now() - timedelta(days=7):
                    rows.append(r)
    wins = sum(1 for r in rows if float(r.get("net_kar_zarar", 0) or 0) > 0)
    win_rate = round(wins / len(rows) * 100, 1) if rows else 0.0
    total = round(sum(float(r.get("net_kar_zarar", 0) or 0) for r in rows), 2)
    bad = bool(rows) and win_rate < 40 and total < -50
    report = {
        "week": time.strftime("%Y-%m-%d"),
        "trades": len(rows), "win_rate": win_rate, "net_pnl": total,
        "degraded": bad,
    }
    msg = (f"HAFTALIK STRATEJİ RAPORU\nSon 7 gün işlem: {len(rows)}\n"
           f"Win rate: %{win_rate}\nNet Kar/Zarar: {total:+.2f} TL\n"
           + ("STRATEJİ BOZULDU — yeni işlem durduruldu, kontrol et" if bad
              else "Strateji doğrulama aralığında"))
    _send("HSC HAFTALIK STRATEJİ", msg)
    if bad:
        tr_scalper.STOP_FILE.parent.mkdir(parents=True, exist_ok=True)
        tr_scalper.STOP_FILE.write_text("strateji bozuldu: win<40 ve zarar<-50", encoding="utf-8")
        state_store.audit("HALT", {"source": "autonomous_ops",
                                   "reason": "strateji bozuldu — STOP_FILE yazıldı"})
        _log("strateji bozuldu — STOP_FILE yazıldı")
    return report


# --------------------------------------------------------- watchdog
def process_state(pattern: str) -> tuple[bool, int | None, str]:
    """GERÇEK süreç listesinden (psutil) kontrol — dosya kilidine güvenmez."""

    import psutil

    me = __import__("os").getpid()
    for p in psutil.process_iter(["pid", "cmdline", "create_time", "exe"]):
        cmd = " ".join(p.info.get("cmdline") or [])
        pexe = (p.info.get("exe") or "").lower()
        # .venv YA DA global python — ikisini de gör (kaçan süreç kalmasın)
        args = p.info.get("cmdline") or []
        # Sadece gerçek `-m <modul>` süreci say — sorgu/-c komutlarındaki
        # modül metni sahte "canlı" sonucu vermesin.
        if ("-m" not in args or args[args.index("-m") + 1] not in
                (pattern, pattern.split(".")[-1])):
            continue
        # .venv\python.exe bu sistemde launcher: gerçek interpreter global
        # yoldan child olarak çalışıyor. İKİSİNİ DE say — sadece `-m <modul>`
        # şartı yeterli (sorgu/-c komutları filtreleniyor). .venv filtresi
        # gerçek işçiyi gizleyip motorun her dakika yeniden doğmasına yol açtı.
        if p.info["pid"] != me and pattern in cmd and "python" in pexe:
            args[args.index("-m") + 1]
            if True:
                start = datetime.fromtimestamp(p.info["create_time"]).strftime("%H:%M:%S")
                return True, p.info["pid"], start
    return False, None, "—"


#: Yeniden başlatma fırtınası eşiği: aynı modül bu pencere içinde bu kadar
#: kez başlatıldıysa watchdog bir tur bekler (başlat-düş kısır döngüsünü kırar).
RESTART_PENCERE_SN = 600.0
RESTART_ESIK = 3
RESTART_DOSYA = auth.USERS_DIR / "watchdog_restarts.json"


def _restart_izleri() -> dict[str, Any]:
    """Modül → son başlatma zaman damgaları (okunamazsa boş sözlük)."""
    try:
        veri = json.loads(RESTART_DOSYA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return veri if isinstance(veri, dict) else {}


def _restart_izle(module: str) -> None:
    """Bir başlatmayı kaydet; pencere dışı kayıtları at."""
    an = time.time()
    veri = _restart_izleri()
    izler = [float(x) for x in (veri.get(module) or [])
             if isinstance(x, (int, float)) and an - float(x) < RESTART_PENCERE_SN]
    izler.append(an)
    veri[module] = izler[-10:]
    try:
        RESTART_DOSYA.parent.mkdir(parents=True, exist_ok=True)
        RESTART_DOSYA.write_text(json.dumps(veri), encoding="utf-8")
    except OSError:
        return


def _restart_engelledi(module: str) -> bool:
    """Bu modül kısa sürede çok kez başladı mı? Evetse bu tur başlatma."""
    an = time.time()
    izler = [float(x) for x in (_restart_izleri().get(module) or [])
             if isinstance(x, (int, float)) and an - float(x) < RESTART_PENCERE_SN]
    return len(izler) >= RESTART_ESIK


def _start_module(module: str) -> int | None:
    """Bir modülü detached süreç olarak başlatır, PID döndürür."""
    import subprocess
    import sys

    if _restart_engelledi(module):
        _log(f"RESTART FIRTINASI — {module} {int(RESTART_PENCERE_SN)} sn içinde "
             f"{RESTART_ESIK} kez başladı; bu tur başlatma ertelendi")
        return None

    # pythonw: pencereresiz başlatma (venv python.exe başlatıcısı görünür
    # konsol açıyordu; watchdog yeniden başlatmalarında pencereler birikiyordu).
    exe = str(ROOT / ".venv" / "Scripts" / "pythonw.exe")
    if not Path(exe).exists():
        exe = str(ROOT / ".venv" / "Scripts" / "python.exe")
    if not Path(exe).exists():
        raise RuntimeError("proje .venv python'u yok — global python ile kalıcı süreç başlatılamaz")
    # Global python'dan çağrılsa bile ÇALIŞAN executable'ı .venv'e çevir.
    # (Kilit dosyasını global süreç tutarsa zincirleme kopyalar doğuyordu.)
    sys.executable = exe
    proc = subprocess.Popen(
        [exe, "-m", module], cwd=str(ROOT),
        creationflags=0x00000008 | 0x00000200,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    _restart_izle(module)
    return proc.pid


def watchdog_once() -> dict[str, Any]:
    """Tek tur: MOTOR + SCHEDULER'ı gerçek süreç listesinden kontrol et,
    durmuş olanları 60 sn içinde yeniden başlat."""
    motor = process_state("ui.tr_runner")
    sched = process_state("ui.autonomous_scheduler")
    gov = process_state("ui.autonomous")
    olasilik = process_state("ui.olasilik_motor")  # gerçek emir üreten motor
    # P0-27 — süreçten bağımsız koruma sürücüsü (stop/hedef izlemesi).
    koruma = process_state("backend.app.services.koruma_surucusu")
    watch = process_state("ui.watchdog_runner")
    # KRİTİK: process_state kendi PID'ini hariç tutar. Bu fonksiyon zaten
    # watchdog sürecinin içinde çalışıyorsa kendisi "yok" sanılır ve her 60 sn
    # yeni bir watchdog doğar (sonsuz çoğalma). Kendi PID'imizi say.
    try:
        _self_cmd = " ".join(__import__("psutil").Process(__import__("os").getpid()).cmdline() or [])
        if "ui.watchdog_runner" in _self_cmd:
            watch = (True, __import__("os").getpid(),
                     time.strftime("%H:%M:%S"))
    except Exception:
        pass
    try:                       # WS sessizse 60 sn içinde yeniden bağlan
        from ui import ws_feed
        ws_feed.health_check()
    except Exception:
        pass
    actions: list[str] = []
    # Watchdog'u BURADA BAŞLATMA — bu fonksiyon zaten watchdog'un içinden
    # çağrılıyor. Kendini başlatmaya çalışınca zincirleme kopyalar doğuyordu.
    # Watchdog'u yalnızca launch_all.py başlatır (bkz. _start_module çağrısı).
    # PAPER-ONLY / STOP saygısı: STOP dosyası varken motoru ASLA yeniden
    # başlatma (eski kod STOP'u silip acil durdurmayı geri alıyordu).
    from ui import kill_switch as _ks

    _halted_now, _ = _ks.is_halted()
    _stop_now = (_ks.is_active() or _halted_now or
                 tr_scalper.stop_requested())
    if not motor[0] and not _stop_now:
        pid = _start_module("ui.tr_runner")
        actions.append(f"MOTOR yeniden başlatıldı (PID {pid})")
    elif not motor[0] and _stop_now:
        actions.append("MOTOR yeniden BAŞLATILMADI — STOP_FILE mevcut")
    # MUST-HAVE Bölüm 4: kill-switch/HALT varken HİÇBİR süreç yeniden başlatılmaz.
    if not sched[0] and not _stop_now:
        pid = _start_module("ui.autonomous_scheduler")
        actions.append(f"SCHEDULER yeniden başlatıldı (PID {pid})")
    elif not sched[0] and _stop_now:
        actions.append("SCHEDULER yeniden BAŞLATILMADI — kill-switch/HALT")
    if not gov[0] and not _stop_now:
        pid = _start_module("ui.autonomous")
        actions.append(f"YÖNETİCİ yeniden başlatıldı (PID {pid})")
    elif not gov[0] and _stop_now:
        actions.append("YÖNETİCİ yeniden BAŞLATILMADI — kill-switch/HALT")
    # ::DEV — otonom gerçek alım/satım yapan motor da izlenir; düşerse
    # gece boyunca emir akışı durmasın. Kill-switch yine üstünlük sağlar.
    if not olasilik[0] and not _stop_now:
        pid = _start_module("ui.olasilik_motor")
        actions.append(f"OLASILIK MOTORU yeniden başlatıldı (PID {pid})")
    elif not olasilik[0] and _stop_now:
        actions.append("OLASILIK MOTORU yeniden BAŞLATILMADI — kill-switch/HALT")
    # P0-27 — koruma sürücüsü kill-switch/HALT'tan BAĞIMSIZ izlenir: kill-switch
    # yalnız yeni girişi engeller, açık pozisyonun stop/hedef izlemesini durdurmaz.
    if not koruma[0]:
        pid = _start_module("backend.app.services.koruma_surucusu")
        actions.append(f"KORUMA SÜRÜCÜSÜ yeniden başlatıldı (PID {pid}) — "
                       "emir mutabakatı çalışmıyordu")
    if actions:
        msg = "WATCHDOG AKSİYON: " + "; ".join(actions)
        _log(msg)
        _send("HSC WATCHDOG", msg)
    else:
        _log(f"watchdog OK — motor PID {motor[1]}, scheduler PID {sched[1]}")
    return {
        "motor_alive": motor[0], "motor_pid": motor[1], "motor_start": motor[2],
        "sched_alive": sched[0], "sched_pid": sched[1], "sched_start": sched[2],
        "watch_alive": watch[0], "watch_pid": watch[1],
        "gov_alive": gov[0], "gov_pid": gov[1],
        "olasilik_alive": olasilik[0], "olasilik_pid": olasilik[1],
        "koruma_alive": koruma[0], "koruma_pid": koruma[1],
        "actions": actions,
        "at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def watchdog(interval: int = 60, claim_fn=None) -> None:
    """60 saniyede bir motoru ve scheduler'ı gerçekten başlatır/izler.

    claim_fn verilirse HER TURDA tek-instance kilidini doğrular; kilidi başkası
    aldıysa bu örnek hemen çıkar (çift watchdog birbirini başlatmasın).
    """
    _log(f"WATCHDOG BAŞLADI — {interval} sn ctrl, MOTOR + SCHEDULER")
    while True:
        if claim_fn is not None and not claim_fn():
            _log("BAŞKA WATCHDOG VAR — tek-instance kilidi bu örneği durdurdu")
            return
        try:
            watchdog_once()
        except Exception as exc:
            # İstisna metninde gizli değer olabileceği için yalnızca tip yazılır.
            _log(f"watchdog hata: {type(exc).__name__}")
        time.sleep(interval)


if __name__ == "__main__":
    watchdog()
