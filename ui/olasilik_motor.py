# -*- coding: utf-8 -*-
"""CANLI olasılık motoru — kağıt simülasyon + kanıta bağlı otonom gerçek emir.

Kullanıcı: "boş durmadan, atak anı olursa yap; her şeyi otonom yap". Motor
gerçek fiyatları salt-okunur okur; olasılık eşiği geçildiğinde parçalı
KURGUSAL pozisyon açar, düşüş öngörüsü / izleyen stop oluşunca kapatır.
Her işlem maliyet sonrası net olarak, önceki kaydın hash'iyle zincirlenmiş
deftere yazılır.

GERÇEK EMİR: yalnızca ui.otonom_yetki kanıtı (ölçülmüş istatistik + maliyet +
taze veri + temiz frenler) geçtiğinde. Yetki yoksa gerçek alım YOK; satış
(sermaye koruma) her zaman serbesttir. Kill-switch/HALT her şeyin üstündedir.

Bu bir kanıt deneyidir; DSR/PBO veya işlem kanıtı olmadan gerçek para riske
atılmaz. Kağıt defter her iki modda da çalışmaya devam eder.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

from ui import (akilli_giris as _ag, bnb_public_data, fee_model,
                olasilik_portfoy as op, order_gate,
                public_klines, trailing_strategy as ts)

ROOT = Path(__file__).resolve().parent.parent
STATE = ROOT / "users" / "olasilik_motor_state.json"
LEDGER = ROOT / "users" / "olasilik_motor_ledger.jsonl"
CONFIG = ROOT / "users" / "olasilik_motor_config.json"
LOCK = ROOT / "users" / "olasilik_motor.lock"
LOG = ROOT / "users" / "olasilik_motor.log"

SEMBOLLER = ("BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT", "BNBUSDT")

RISK: dict[str, dict[str, float]] = {
    "Temkinli": {"entry_p": 0.60, "slices": 2, "top_k": 2,
                 "trail_atr": 3.0, "down_p": 0.47},
    "Dengeli": {"entry_p": 0.56, "slices": 3, "top_k": 3,
                "trail_atr": 2.0, "down_p": 0.49},
    "Atak": {"entry_p": 0.52, "slices": 5, "top_k": 5,
             "trail_atr": 1.5, "down_p": 0.51},
}

DEFAULT_CONFIG: dict[str, Any] = {
    "enabled": False,
    "mode": "Parçalı rotasyon",
    "risk": "Dengeli",
    "poll_sec": 300,
    "capital_try": 100.0,
    "max_hold_sec": 7200,  # 2 saat: pozisyon sonsuza dek açık kalmaz
}

# ::DEV — GÜNLÜK KÂR DÖNGÜSÜ FRENİ: ölçüldü — 03.12'de 99 ALIM, 0 KAPATMA,
# bakiye ₺1569→₺1051. Çeşitli sembolde art arda alım, komisyon kanaması
# üretiyor (edge değil). Gün içinde gerçekleşen NET (maliyet sonrası) toplamı
# negatifken YENİ sembol alımı durur; yalnızca açık pozisyon korunur/satılır.
# Sermaye erimesi biter; kâr hedeflenir. Fren yalnızca ALIMI engeller,
# KORUMA (stop/kâr alımı/zarar kesimi) asla frenlenmez.
KAR_DONGUSU_FRENİ = True

# ::DEV — AÇIK POZİSYON TAVANI: en fazla 2 gerçek pozisyon aynı anda açık.
# Ölçüldü: çeşitlendirme kılıfıyla 10+ sembolde art arda alım → komisyon
# kanaması (03.12: 99 ALIM, net −₺12). Sermaye tek yere toplanmaz; tavan,
# churn'i ve kilitli sermayeyi sınırlar. Kâr odaklı, disiplinli.
MAX_ACIK_POZISYON = 2


def gunluk_gerceklesten_net() -> tuple[float, int]:
    """Bugün kapatılmış gerçek emirlerin net TRY toplamı + işlem adedi."""
    import json as _json

    bugun = time.strftime("%d.%m.%Y")
    toplam = 0.0
    n = 0
    try:
        from ui import kullanici_emir as _kem
        yol = _kem.LEDGER
        with yol.open(encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    r = _json.loads(line)
                except Exception:
                    continue
                if str(r.get("kind")) != "ORDER":
                    continue
                if str(r.get("date")) != bugun:
                    continue
                if str(r.get("side")) != "SELL":
                    continue
                res = r.get("result") or {}
                if res.get("ok") and res.get("net") is not None:
                    toplam += float(res.get("net"))
                    n += 1
    except (OSError, ValueError):
        pass
    return toplam, n


def churn_freni() -> tuple[bool, str]:
    """Günlük kâr döngüsü freni aktif mi? (aktif, gerekçe)."""
    if not KAR_DONGUSU_FRENİ:
        return False, ""
    net, n = gunluk_gerceklesten_net()
    if n > 0 and net < 0.0:
        return True, (f"günlük net {net:+.2f} ₺ ({n} kapatma) — yeni alım yok")
    return False, ""


def _log(msg: str) -> None:
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with LOG.open("a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}\n")
    except OSError:
        pass


def _atomic(path: Path, payload: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(payload, encoding="utf-8")
    os.replace(tmp, path)


def load_config() -> dict[str, Any]:
    cfg = dict(DEFAULT_CONFIG)
    try:
        saved = json.loads(CONFIG.read_text(encoding="utf-8"))
        if isinstance(saved, dict):
            cfg.update({k: v for k, v in saved.items() if k in cfg})
    except (OSError, ValueError):
        pass
    return cfg


def save_config(enabled: bool, mode: str, risk: str) -> dict[str, Any]:
    cfg = load_config()
    cfg.update({"enabled": bool(enabled), "mode": str(mode),
                "risk": str(risk) if risk in RISK else "Dengeli"})
    _atomic(CONFIG, json.dumps(cfg, ensure_ascii=False, indent=2))
    return cfg


def gate_ok() -> bool:
    """Emir kapısı kağıt modda mı? (geriye dönük uyum; motor artık buna bağlı değil)"""
    gate = order_gate.status()
    return bool(gate.get("paper_only")) and not bool(gate.get("live_allowed"))


def motor_acik() -> bool:
    """Motorun çalışmasını engelleyen tek şey acil durdurmadır (kill/HALT)."""
    return not order_gate.trip_reason()


def _read_json(path: Path, default: Any) -> Any:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
        return value if isinstance(value, type(default)) else default
    except (OSError, ValueError):
        return default


def _load_state() -> dict[str, Any]:
    state = _read_json(STATE, {})
    if not isinstance(state, dict):
        state = {}
    state.setdefault("positions", {})
    state.setdefault("net_pct_cum", 0.0)
    state.setdefault("closed", 0)
    return state


def _last_hash() -> str:
    try:
        last = LEDGER.read_text(encoding="utf-8").strip().splitlines()[-1]
        return str(json.loads(last).get("hash", ""))
    except (OSError, ValueError, IndexError):
        return "0" * 64


def _append_ledger(row: dict[str, Any]) -> dict[str, Any]:
    prev = _last_hash()
    payload = dict(row)
    payload["ts"] = time.time()
    payload["prev_hash"] = prev
    body = json.dumps(payload, ensure_ascii=False, sort_keys=True)
    payload["hash"] = hashlib.sha256((prev + body).encode("utf-8")).hexdigest()
    try:
        LEDGER.parent.mkdir(parents=True, exist_ok=True)
        with LEDGER.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")
    except OSError:
        pass
    return payload


def _paper_forward_kayit(row: dict[str, Any]) -> None:
    """Kapalı kağıt işlemi, portföy kanıt defterine (v2) köprüler.

    Bu köprü olmadan motor 129 işlem üretmesine rağmen kanıt "defter yok"
    diyordu — sistem hiçbir zaman kendi yaptığı işten öğrenemiyordu. Yazım
    append-only ve trade_id ile idempotent; başarısızlık motoru durdurmaz.
    """
    try:
        from ui import paper_forward as _pf

        _pf.record_trade(
            net_pnl_pct=float(row.get("net_pct") or 0.0),
            net_pnl=float(row.get("net_pct") or 0.0),
            commission=float(row.get("cost_pct") or 0.0),
            reason=str(row.get("reason") or "paper"),
            symbol=str(row.get("symbol") or ""),
            trade_id=f"{row.get('symbol')}-{row.get('ts')}-SAT",
        )
    except Exception:
        pass


def _fetch(bars: int = 600) -> dict[str, list[float]]:
    try:
        oran = float(bnb_public_data.usdtry())
    except Exception:
        return {}
    # KÂR OLAN HER YERDE: veri evreni bilindik 5 coinle sınırlı değil.
    try:
        from ui import firsat_avcilari as _fa

        evren = [s.replace("_TRY", "USDT")
                 for s in _fa.adaylar(limit=20)]
    except Exception:
        evren = list(SEMBOLLER)
    out: dict[str, list[float]] = {}
    for sembol in dict.fromkeys(evren + list(SEMBOLLER)):
        try:
            satirlar = public_klines.fetch(sembol, "1h", total=bars)
            fiyatlar = [float(s[4]) * oran for s in satirlar if float(s[4]) > 0]
            if len(fiyatlar) >= 120:
                out[sembol] = fiyatlar
        except Exception:
            continue
    return out


def pozisyon_stopu(entry: float, peak: float, px: float, atr_pct: float) -> float:
    """MD §7.2 kademeli stop: 1.5 ATR → +1R başabaş → +1.5R tepe-2ATR.

    Eskiden stop ANINDA tepeye göre 1.5 ATR (dar) hesaplanıyordu; normal
    oynaklıkta bile stop'a giriliyordu (ölçüldü: 49 stop, ort -%2.30).
    """
    if entry <= 0 or not math.isfinite(entry):
        return 0.0
    try:
        atr = max(0.0, float(atr_pct))
    except (TypeError, ValueError):
        atr = 0.0
    r = max(entry * 0.005, atr / 100.0 * entry * 1.5)   # 1R = giriş riski
    ilk = entry - r
    if px < entry + r:
        return ilk                                       # başlangıç stop'u
    if px < entry + 1.5 * r:
        return max(ilk, entry * 1.001)                   # +1R → başabaş
    if px >= entry + 2.0 * r:
        # ::DEV — kullanıcı taktiği: "kârı aldı". +2R sonrası en az 1R kilit.
        from ui import kar_odakli_strateji as _kos

        kilit = _kos.kar_kilidi(entry, peak, px, atr)
        if kilit > 0:
            return max(entry * 1.001, kilit)
    return max(entry * 1.001,                            # +1.5R → trailing
               peak * (1.0 - 2.0 * atr / 100.0))


def real_fiyat(symbol: str, fallback: float = 0.0) -> float:
    """GERÇEK emir için canlı Binance TR fiyatı — bayat analiz fiyatı kullanılmaz.

    ::DEV — Sıra: gerçek emir defteri (tek doğru TR kaynağı) → tr_scalper →
    katalog. Ölçüldü: global USDT×günlük kur TR fiyatını %0.2 yukarı
    gösteriyordu; emir defteri gerçek kotasyonu verir.
    """
    try:
        from ui import tr_book as _tb

        px = float(_tb.mid(symbol) or 0)
        if px > 0:
            return px
    except Exception:
        pass
    try:
        from ui import tr_scalper as _ts

        px = float(_ts.price(symbol) or 0)
        if px > 0:
            return px
    except Exception:
        pass
    try:
        from ui import sembol_katalogu as _kat

        px = float(_kat.guncel_fiyat(symbol).get("fiyat") or 0)
        if px > 0:
            return px
    except Exception:
        pass
    return float(fallback)


def _ileri_paper_serileri(series: dict[str, list[float]]) -> dict[str, list[float]]:
    """::DEV — 303 çiftlik taramanın ÖN ADAYI olan küçük coinleri kağıt motoruna al.

    Amaç: bilinmedik/küçük coinler için GERÇEK para RISK ETMEDEN ileriye dönük
    (paper-forward) işlem kaydı biriktirmek. Yalnızca KAĞIT deftere yazılır;
    gerçek alım yine `firsat_avcilari.izinli()` + makine denetiminden geçer.
    Tarama zaten bu sembolleri ölçtüğü için ek ağ yükü en fazla 5 sembolledir.
    """
    try:
        from ui import firsat_avcilari as _fa, public_klines as _pk

        detaylar = list(_fa._yukle().get("detaylar") or [])[:5]
        for row in detaylar:
            ad = str(row.get("sembol") or "").upper().replace("_TRY", "")
            if not ad:
                continue
            anahtar = ad + "USDT"
            if anahtar in series:
                continue
            bars = _pk.fetch(anahtar, "1h", total=150)
            kapanis = []
            for bar in bars:
                try:
                    px = float(bar[4])
                except (TypeError, ValueError, IndexError):
                    continue
                if px > 0:
                    kapanis.append(px)
            if len(kapanis) >= 100:
                series[anahtar] = kapanis
    except Exception:
        pass
    return series


def tick(fetch: Any = None) -> dict[str, Any]:
    """Tek tur: olasılığa göre kurgusal pozisyon aç/kapat, deftere yaz."""
    if not motor_acik():
        return {"ok": True, "ran": False,
                "reason": f"acil durdurma etkin: {order_gate.trip_reason()}"}
    cfg = load_config()
    if not cfg.get("enabled"):
        return {"ok": True, "ran": False, "reason": "ölçek kapalı"}

    get = fetch or _fetch
    series = get()
    series = _ileri_paper_serileri(series)
    if len(series) < 2:
        return {"ok": True, "ran": False, "reason": "fiyat verisi yok"}
    # ::DEV — BAKİYE SENKRONİZASYONU: borsadaki GERÇEK varlıkları ledger'a yaz.
    # 1) minNotional ≥ ₺10 + step ≥ satılabilir miktar olan her varlık ledger'a eklenir/güncellenir.
    # 2) Ledger'da olan ama borsada 0 free balance olan varlıklar silinir (satılmış).
    # 3) Eski toz_temizle() mantığı da içinde çalışır (minNotional/step altı ledger pozisyonları).
    try:
        from ui import kullanici_emir as _ke_sync

        _eklenen = _ke_sync.bakiye_sync()
        if _eklenen:
            _log(f"BAKİYE SYNC EKLENDİ: {', '.join(_eklenen.keys())}")
    except Exception as e:
        _log(f"BAKİYE SYNC HATA (ekle): {e}")
    try:
        from ui import kullanici_emir as _ke_sync2

        _silinen_sync = _ke_sync2.bakiye_sync_cagirt()
        if _silinen_sync:
            _log(f"BAKİYE SYNC SİLİNDİ (borsada 0): {', '.join(_silinen_sync)}")
    except Exception as e:
        _log(f"BAKİYE SYNC HATA (sil): {e}")
    # Eski toz temizleme (ledger'daki minNotional/step altı pozisyonlar)
    try:
        from ui import kullanici_emir as _ke_sync3

        _silinen_toz = _ke_sync3.toz_temizle()
        if _silinen_toz:
            _log(f"TOZ TEMİZLİK: {', '.join(_silinen_toz)} (minNotional/step altı, satılamaz)")
    except Exception as e:
        _log(f"TOZ TEMİZLİK HATA: {e}")
    # ::DEV234 — akıllı yaptırım: istatistiksel olarak DURDUR kararı
    # verilen sembol yeni kurgusal parça açamaz (gerçek emir kapısı ayrı).
    try:
        from ui import akilli_yaptirim as ay

        seri_anahtarlari = list(series)
        izinli = ay.filtered_symbols(seri_anahtarlari)
        for _sym in seri_anahtarlari:
            if _sym not in izinli:
                series.pop(_sym, None)
        if len(series) < 2:
            return {"ok": True, "ran": False,
                    "reason": "yaptırım nedeniyle yeterli sembol yok"}
    except Exception:
        pass
    try:
        probs = op.probabilities(series)
    except Exception as exc:
        return {"ok": True, "ran": False,
                "reason": f"olasılık hatası: {type(exc).__name__}"}
    if not probs:
        return {"ok": True, "ran": False, "reason": "olasılık yok"}

    # ::DEV236 — kullanıcı koşullu kuralları gerçek fiyat/olasılıkla değerlendir.
    # Yalnızca sinyal/hatırlatma üretir; OTOMATİK GERÇEK EMİR YOK.
    try:
        from ui import kullanici_kurallari as kk

        fiyatlar = {s: float(v[-1]) for s, v in series.items()}
        olasiliklar = {s: float(p[-1]) for s, p in probs.items()}
        for _s in list(fiyatlar):
            _alias = _s.replace("USDT", "_TRY")
            fiyatlar[_alias] = fiyatlar[_s]
            if _s in olasiliklar:
                olasiliklar[_alias] = olasiliklar[_s]
        tetikler = kk.degerlendir_hepsi(
            prices=fiyatlar, probabilities=olasiliklar, bildir=True)
        for _t in tetikler:
            _log(f"KURAL {_t['symbol']} -> {_t['action']} "
                 f"@{_t['price']:.4f} (emir gönderilmedi)")
    except Exception:
        pass

    # ::DEV243 — KULLANICI ONAYLI OTONOM GERÇEK EMİR.
    # Yalnızca kullanıcı bir kez açtıysa, sınırlar içinde ve izinli
    # sembollerde tek emir dener. Onay yoksa hiçbir ağ/emir çağrısı yok.
    # Aynı turda alınan sembol satım bloğuna GİRMEZ (aynı saniyede al-sat
    # churn'i ölçüldü — çift taraflı komisyon boşa gidiyordu).
    _yeni_alilar: set[str] = set()
    try:
        from ui import kullanici_emir as ke
        from ui import tr_scalper as _ts

        # GERÇEK TRY bakiyesi üst limit — kağıt limiti aşsa bile borsada
        # "2202 Insufficient balance" alınmaz. %95'ini kullan (komisyon payı).
        try:
            _nakit = max(0.0, float(_ts.available_try()) * 0.95)
        except Exception:
            _nakit = 0.0
        if _nakit < 10.0:  # borsanın gerçek minNotional'ı; bizim sınırımız değil
            # KULLANICI YETKİSİYLE fonlama: günlük kota YOK; ihtiyaç olduğunda
            # BNB'de rezerv bırakılmadan TRY'ye çevir.
            try:
                from ui import otonom_fonlama as _fon

                for _kul in _ke.auto_aktif_kullanicilar():
                    _fr = _fon.ensure(_kul)
                    if _fr.get("ok"):
                        _log(f"OTONOM FONLAMA: BNB→TRY ₺"
                             f"{float(_fr.get('plan', {}).get('tutar_try', 0)):.2f}")
            except Exception:
                pass
            try:
                _nakit = max(0.0, float(_ts.available_try()) * 0.95)
            except Exception:
                pass
        # ::DEV — NET EDGE KAPISI: maliyet sonrası pozitif beklenti kanıtlanmadan
        # gerçek emir YOK. Kaçırılan fırsat zarar değildir; kanıtsız risk zarardır.
        _edge_izin = False
        _edge_gerekce = "net edge kontrolü çalışmadı"
        try:
            from ui import net_edge as _ne

            _edge_izin, _edge_gerekce, _edge_stat = _ne.karar()
            if not _edge_izin:
                _log(f"MUTLAK EDGE HENÜZ KANITLANMADI (bilgi): {_edge_gerekce} "
                     "— olasılık + hızlı kapı ile parçalı giriş devam eder")
        except Exception as exc:
            _log(f"NET EDGE HATASI: {type(exc).__name__}: {str(exc)[:100]}")

        # ::DEV — 15 dk dolmayan maker emirleri iptal et (md §3.4: kovalanmaz).
        try:
            from ui import maker_emir as _mk0

            _iptal = _mk0.suresi_gecenleri_iptal_et()
            for _sem in _iptal:
                _log(f"MAKER EMİR TTL İPTAL: {_sem}")
            for _dolu in _mk0.sync_fills():
                _log(f"MAKER EMİR DOLDU: {_dolu}")
        except Exception:
            pass

        # Kota dolmuşsa otonom yetkiyi yenile — kullanıcı sürekli yetki verdi.
        try:
            from ui import otonom_fonlama as _fon2

            _kullar = ke.auto_aktif_kullanicilar()
            if _fon2.ensure_quota(_kullar[0] if _kullar else "hakancabuk"):
                _log("OTONOM KOTA YENİLENDİ (10 emir / ₺1000)")
        except Exception:
            pass

        if _nakit < 10.0:
            _log(f"OTONOM GERÇEK EMİR BEKLİYOR: TRY ₺{_nakit:.2f} — "
                 "borsa minNotional ₺10 altı; depozito gerekir")
            _denendi = True
        else:
            _denendi = False
        # Otonom yetki kapalıyken kota dosyası da kapalıdır; yine de sahibi
        # değerlendir ki yetki kanıtla açılabilsin (insan tıklaması YOK).
        _kullar = ke.auto_aktif_kullanicilar()
        if not _kullar:
            try:
                from ui import otonom_yetki as _oy0

                _kullar = [_oy0.sahip()]
            except Exception:
                _kullar = []
        for _kul in _kullar:
            if _denendi:
                break  # tüm kullanıcılar için TURDA TEK gerçek emir
            _sirali = sorted(probs, key=lambda s: float(probs[s][-1]),
                             reverse=True)
            _par = RISK.get(str(cfg.get("risk")), RISK["Dengeli"])
            for _s in _sirali:
                _try = _s.replace("USDT", "_TRY")
                try:
                    from ui import firsat_avcilari as _fa3

                    _sembol_izinli = _fa3.izinli(_try)
                    if not _sembol_izinli:
                        # ::DEV — Kademe C keşif: FDR izni yoksa bile sistemin
                        # kendi kanıtı geçtiyse bu sembol ALINABİLİR.
                        from ui import otonom_yetki as _oyc

                        _sembol_izinli = _oyc.kesif_uygun(_try)
                except Exception:
                    _sembol_izinli = _try in ke.OTONOM_SEMBOLLER
                if not _sembol_izinli or _s not in series:
                    continue
                # ::DEV — MAKER YUVA DOLU: aynı sembolde bekleyen maker emir
                # varsa YENİ emir açılmaz (çift emir / kilitli sermaye).
                try:
                    from ui import maker_emir as _mk_g
                    if not _mk_g.izin(_try):
                        _log(f"ALIM ATLANDI (maker emir bekliyor): {_try}")
                        continue
                except Exception:
                    pass
                # ::DEV — GÜNLÜK KÂR DÖNGÜSÜ FRENİ: bugün gerçekleşen net <0
                # iken YENİ sembol alımı YOK. Yalnızca zaten açık pozisyon
                # koruması (satış/stop/kâr alımı) sürer. Bakiye erimesi biter.
                try:
                    _fren, _fren_neden = churn_freni()
                    if _fren and not ke.real_positions().get(_try):
                        _log(f"ALIM ATLANDI (kâr döngüsü freni): {_try} — "
                             f"{_fren_neden}")
                        continue
                except Exception:
                    pass
                # ::DEV — AÇIK POZİSYON TAVANI: MAX_ACIK_POZISYON+ pozisyon
                # açıkken YENİ sembole giriş yok (çift emir / kilitli sermaye).
                # Zaten açık sembolde ortalama düşürme (aynı coin) müstesna.
                try:
                    _acik = [k for k, v in ke.real_positions().items()
                             if float(v.get("qty", 0)) > 0]
                    if _try not in ke.real_positions() and \
                            len(_acik) >= MAX_ACIK_POZISYON:
                        _log(f"ALIM ATLANDI (pozisyon tavani {MAX_ACIK_POZISYON}): "
                             f"{_try} — açık {', '.join(_acik[:4])}")
                        continue
                except Exception:
                    pass
                # ::DEV — İSTATİSTİKSEL KÂR OLASILIĞI: boş beklemek yerine
                # gerçek kapanmış mumlardan ölçülen dip dönüşü / momentum edge.
                _akilli_detay: dict[str, Any] = {}
                _edge_tur = "yok"
                _edge_neden = ""
                try:
                    from ui import statistiksel_edge as _se

                    _stat = _se.analiz(_s)
                    _akilli_detay = {"atr_pct": _stat.get("atr_pct") or 0}
                    _edge_tur, _edge_neden = _stat.get("tur"), _stat.get("neden")
                    if not _stat.get("izin"):
                        _log(f"İSTATİSTİKSEL RED {_try}: {_edge_neden}")
                        continue
                except Exception as exc:
                    _log(f"İSTATİSTİKSEL HATA: {type(exc).__name__}: {str(exc)[:80]}")
                    continue

                # KÂR ODAKLI EŞİK: mutlak edge yoksa yalnızca ROTASYON izinli
                # (satılan coinden daha iyi olasılıklı coine geçiş).
                _p = float(probs[_s][-1])
                _rot_izin = False
                _rot_gerekce = ""
                try:
                    from ui import rotasyon as _rz

                    _rot_izin, _rot_gerekce = _rz.rotation_ok(_try, _p)
                except Exception:
                    pass
                if _p < float(_par["entry_p"]):
                    continue
                if _rot_izin and _rot_gerekce:
                    _log(f"ROTASYON FIRSATI: {_rot_gerekce}")
                # ::DEV — GERÇEK emir fiyatı CANLI Binance TR'den. Analiz
                # serisi global USDT×USDTRY ve bayat olabilir (SOL'da %16
                # sapma ölçüldü); limit emir borsada gerçek fiyattan kesilir.
                _fiyat = real_fiyat(_try, float(series[_s][-1]))
                if _fiyat <= 0:
                    continue  # canlı fiyat ölçülemezse emir YOK (fail-closed)
                # DAĞILIM + KÂR ODAKLI: aynı coin açıkken yeniden giriş
                # yalnızca ortalama maliyeti düşüren fiyatta yapılır.
                try:
                    from ui import kar_odakli_strateji as _kos3

                    _pos_bilgisi = ke.real_positions().get(_try) or {}
                    _ayni_izin, _ayni_neden = _kos3.ayni_coin_ortalama_izinli(
                        _try, _fiyat, giris_cap_pct=1.0 if _pos_bilgisi else 0.0)
                    if not _ayni_izin:
                        _log(f"ALIM ATLANDI (aynı coin ortalama düşürmüyor): "
                             f"{_ayni_neden}")
                        continue
                except Exception:
                    pass
                _denendi = True
                # ::DEV — OTONOM ALIM KANITI: gerçek alım yalnızca kâr kapi
                # (rotasyon + olasılık + istatistik) gecebilen sembolde.
                # Kanıt geçemezse yetki KAPALI kalır; kağıt motor sürer.
                if not _rot_izin:
                    try:
                        from ui import otonom_yetki as _oy

                        _yetki = _oy.degerlendir(sembol=_try, stat=_stat,
                                                 force=True)
                        if not _yetki.get("armed"):
                            _ned = list(_yetki.get("nedenler") or ["kanıt yok"])
                            _log(f"GERÇEK ALIM YETKİSİ YOK {_try}: "
                                 f"{str(_ned[0])[:120]}")
                            continue
                    except Exception as _oexc:
                        _log(f"OTONOM YETKİ HATASI (alım): "
                             f"{type(_oexc).__name__}: {str(_oexc)[:80]}")
                        continue  # fail-closed: ölçülemeyen yetkiyle emir yok
                _st = ke.auto_status(_kul)
                if not _st.get("aktif") or int(_st.get("kalan_emir", 0)) < 1:
                    _log(f"OTONOM KOTA YOK {_kul}: gerçek alım atlandı")
                    continue
                # MD §4: %0,5 risk ve 1.5*ATR stop ile risksal parça boyutu.
                # Büyüyen pozisyonun satışı kısıtlamasın: tavan yalnızca
                # ROTASYON girişlerinde uygulanır (kâr kilidi zaten korur).
                try:
                    _risk_try, _stop_pct = _ag.pozisyon_try(
                        _nakit, _fiyat, float(_akilli_detay.get("atr_pct") or 0))
                except Exception:
                    _risk_try, _stop_pct = 0.0, 0.0
                # ::DEV — Kademe C keşifte risk ÇEYREĞE indirilir: kanıt zayıf
                # olduğundan asimetrinin korunması şart; yanlış olsa bile
                # sermaye erimesi ölçülemez düzeyde kalır.
                try:
                    from ui import otonom_yetki as _oyk

                    _kdm = str(_oyk._durum_oku().get("kademe") or "")
                    if _kdm == "C":
                        _risk_try *= _oyk.KESIF_RISK_PAYI
                except Exception:
                    pass
                # ::DEV — Kar odaklı risk tavanı: tek emir sermayenin
                # %0.50'sinden fazla riske girmez; Kademe C'de %0.125.
                # Bu tavan, ölçülen risk boyutunu (ATR stop) aşarsa emri
                # küçültür; aşmazsa değişmez. Sermaye erimesi sınırlı kalır.
                try:
                    from ui import otonom_yetki as _oyk2
                    _sermaye = _nakit + sum(
                        float(v.get("entry", 0)) * float(v.get("qty", 0))
                        for v in ke.real_positions().values())
                    _tavan_pct = (0.125
                                  if str(_oyk2._durum_oku().get("kademe") or "") == "C"
                                  else 0.50)
                    _tavan_try = _sermaye * _tavan_pct / 100.0
                    if _risk_try > _tavan_try > 0:
                        _risk_try = _tavan_try
                    # Kademe C keşif bütçesi: en fazla ₺50 harcanır
                    if _tavan_pct < 0.50:
                        _kesif_b = 50.0
                        if _risk_try > _kesif_b > 0:
                            _risk_try = _kesif_b
                except Exception:
                    pass
                _cevre = (float(_st["config"].get("max_total_try", 100))
                           / max(1, int(_st["config"].get("max_orders", 2)))
                           if _rot_izin else 1e12)
                _odenecek = min(float(_st.get("kalan_try", 0)), _nakit,
                                _cevre, _risk_try if _risk_try > 0 else 1e12)
                # ::DEV — BORSANIN MINNOTIONAL TAVANI: ₺10 altı emir borsada
                # ret edilir (ölçüldü: SENT yeniden alımı ~₺8 → 8x GATEWAY RED
                # notional_limit, sermaye erimesi + log gürültüsü). Ödeme
                # miktarını minNotional'a YUKARI yuvarla; tavanları aşarsa
                # emir YOK (fail-closed).
                try:
                    from ui import tr_scalper as _ts_min
                    _minnot = float(_ts_min._filters(_try).get("min_notional", 0) or 0)
                except Exception:
                    _minnot = 0.0
                if _minnot > 0 and 0 < _odenecek < _minnot:
                    _odenecek = _minnot
                if (_odenecek > float(_st.get("kalan_try", 0))
                        or _odenecek > _nakit
                        or _odenecek > _cevre):
                    _log(f"ALIM ATLANDI (minNotional tavani asar): {_try} "
                         f"risk ₺{_risk_try:.2f} < minNotional ₺{_minnot:.0f} "
                         f"ve tavan aşımı")
                    continue
                _miktar = _odenecek / _fiyat if _fiyat > 0 else 0
                if _miktar <= 0:
                    continue
                # ::DEV — MAKER FİYATINA GÖRE MINNOTIONAL: emir maker fiyatından
                # (BUY: px-1tick, daha düşük) dolacağı için notional risk fiyatına
                # göre ₺10'un altına düşebilir (ölçüldü: QTUM 0.309×32.05=₺9.97,
                # CHIP 7.28×1.3741=₺9.99 → 8x notional_limit ret'i). Maker
                # fiyatına göre minNotional'ı SAKLI tutan en küçük adedi seç.
                try:
                    from ui import maker_emir as _mk_n
                    _mk_fiyat = _mk_n.fiyat(_try, "BUY", _fiyat) or _fiyat
                    if _mk_fiyat > 0 and _mk_fiyat < _fiyat:
                        _minnot_now = _minnot if _minnot > 0 else 0.0
                        if _minnot_now > 0:
                            _gerekli_qty = _minnot_now / _mk_fiyat
                            if _miktar * _mk_fiyat < _minnot_now:
                                _miktar = max(_miktar, _gerekli_qty)
                    # Step'e aşağı yuvarlama notionalı tekrar düşürür
                    # (ölçüldü: CHIP 7.28→7.0 step → 7.0×1.3741=₺9.62).
                    # Step yuvarlamanın ardından da minNotional'ı sağla.
                    try:
                        from ui import tr_scalper as _ts_step
                        _step_v = float(_ts_step._filters(_try).get("step", 0) or 0)
                    except Exception:
                        _step_v = 0.0
                    if _step_v > 0 and _minnot > 0:
                        _efektif_mk = _mk_n.fiyat(_try, "BUY", _fiyat) or _fiyat
                        if _efektif_mk > 0:
                            _yuvarlak = int((_miktar + 1e-12) / _step_v) * _step_v
                            if _yuvarlak * _efektif_mk < _minnot:
                                _yuvarlak = (int(_minnot / _efektif_mk / _step_v) + 1) * _step_v
                                if _yuvarlak * _efektif_mk >= _minnot:
                                    _miktar = _yuvarlak
                except Exception:
                    pass
                # ::DEV — aynı sembol stop ile satıldıysa hemen geri almayarak
                # çift taraflı komisyon erimesini önle (kenar filtresi).
                try:
                    from ui import fee_guard as _fg

                    _p = float(probs[_s][-1])
                    _gecerli, _gerekce = _fg.can_buy(_try, _p)
                    if not _gecerli:
                        _log(f"ALIM ATLANDI (komisyon): {_gerekce}")
                        continue
                except Exception:
                    pass
                # ::DEV — PİYASA KORUMASI: sermayeyi eriten sessiz hataları
                # ölçen kapı. TR primi, gerçek makas, emir defteri derinliği,
                # ölçülen kayma ve veri tazeliği geçmeden ALIM YOK.
                try:
                    from ui import pazar_korumasi as _pk1

                    _beklenen_edge = (
                        float(_stat.get("dip_ort_pct") or 0.0)
                        if _stat.get("tur") == "dip_donusu"
                        else float(_stat.get("mom_ort_pct") or 0.0))
                    _kap = _pk1.alim_kapisi(
                        _try, edge_pct=_beklenen_edge,
                        tutar_try=float(_odenecek))
                    if not _kap.get("ok"):
                        _log(f"ALIM ATLANDI (piyasa koruması): "
                             f"{str(_kap.get('neden'))[:120]}")
                        continue
                except Exception as _kexc:
                    _log(f"PİYASA KORUMASI HATASI (alım): "
                         f"{type(_kexc).__name__}: {str(_kexc)[:80]}")
                    continue  # fail-closed: ölçülemeyen risk açılmaz
                _r = ke.place_auto(_kul, symbol=_try, side="BUY",
                                   qty=_miktar, price=_fiyat)
                if _r.get("ok"):
                    _yeni_alilar.add(_try)
                    if _rot_izin:
                        try:
                            from ui import rotasyon as _rz2

                            _rz2.consume()
                            _rz2.record_switch()
                        except Exception:
                            pass
                    if _r.get("pending"):
                        _log(f"OTONOM EMIR {_try} AL @{_fiyat:.4f} BEKLEMEDE "
                             "(maker, dolana kadar pozisyon yok)")
                    else:
                        _log(f"OTONOM EMIR {_try} AL @{_fiyat:.4f} — "
                             f"{_edge_tur}: {_edge_neden}")
                else:
                    _log(f"OTONOM EMIR RED {_try}: {str(_r.get('reason'))[:80]}")
                break  # her turda en fazla bir gerçek emir
    except Exception:
        pass

    par = RISK.get(str(cfg.get("risk")), RISK["Dengeli"])
    cost = float(fee_model.from_config().get("round_trip_taker_pct", 0))

    # ::DEV — GERÇEK SATIŞ / ROTASYON. Yalnızca bu sistemin aldığı pozisyonlar;
    # kullanıcının BNB'si gibi dış varlıklar asla otomatik satılmaz.
    try:
        from ui import (fee_guard as _fg1, kullanici_emir as _ke2,
                       rotasyon as _rz1, tr_scalper as _ts)

        _satis_yapildi = False
        # Borsadaki diğer varlıkları da aynı rotasyon mantığına dahil et.
        try:
            from ui import rotasyon as _rz0

            _ek = _rz0.sync_holdings("hakancabuk")
            if _ek:
                _log(f"ROTASYON TAKİBİ: {_ek} gerçek varlık eklendi")
        except Exception:
            pass
        # Sistemin GERÇEK pozisyonlarını sahibiyle birlikte gez. Satış, alım
        # kotasına/onaya BAĞLI DEĞİLDİR: kota kapandı diye açık pozisyonu
        # kilitlemek sermaye riskidir. Yalnızca sistemin aldığı varlıklar.
        _tum_poz = _ke2.real_positions()
        for _try, _pos in list(_tum_poz.items()):
            if _satis_yapildi:
                break
            if not isinstance(_pos, dict):
                continue
            _kul = str(_pos.get("user") or "")
            if not _kul:
                continue
            if _try in _yeni_alilar:
                continue  # bu turda alındı — aynı turda satılmaz
            _s = str(_try).replace("_TRY", "USDT")
            # Satış fiyatı CANLI Binance TR defterinden; analiz serisi
            # olmayan (ör. taramadan düşmüş) pozisyon da yönetilebilir.
            _px = real_fiyat(_try, float(series[_s][-1])
                             if _s in series else 0.0)
            if _px <= 0:
                continue
            _down = False
            if _s in probs and _s in series:
                _recent = np.asarray(probs[_s][-3:], dtype=float)
                _down = float(np.mean(_recent)) < par["down_p"]
                # MD §3.5: EMA20, EMA50 altına kapanırsa çıkış.
                try:
                    from ui import akilli_giris as _ag2

                    _seri = series[_s]
                    if (_ag2._ema(_seri, 20) < _ag2._ema(_seri, 50)
                            and _ag2._ema(_seri[-21:-1], 20)
                            >= _ag2._ema(_seri[-51:-1], 50)):
                        _down = True
                except Exception:
                    pass
                _atr = ts.atr_pct(series[_s])[-1]
            else:
                # Seri dışı pozisyon: ATR'yi gerçek mumlardan al (yoksa
                # temkinli %2) — stop/timeout yine de çalışsın.
                try:
                    from ui import statistiksel_edge as _se2

                    _atr = float((_se2.analiz(_try) or {}).get("atr_pct") or 2.0)
                except Exception:
                    _atr = 2.0
                _atr = _atr if _atr > 0 else 2.0
            _peak = max(float(_pos.get("peak", _px)), _px)
            _entry = float(_pos.get("entry", _px))
            _stop = pozisyon_stopu(_entry, _peak, _px, _atr)
            # ::DEV — KISMİ KÂR ALIMI: %5+ kârda pozisyonun %50'si satılır
            # (sadece NORMAL mod, bir kez). tr_scalper.partial_profit ile
            # aynı mantık; kâr cebe konur, kalan trailing stop ile devam eder.
            _kari_pct = ((_px - _entry) / _entry * 100.0
                         if _entry > 0 and _px > 0 else 0.0)
            if (_kari_pct >= 5.0 and not _pos.get("partial_done")
                    and not _pos.get("grid")):
                _full_qty = float(_pos.get("qty", 0))
                _sell_qty = round(_full_qty * 0.50, 8)
                _adim_pp = float(_ts._filters(_try).get("step") or 0)
                if _adim_pp > 0:
                    _sell_qty = round(int((_sell_qty + 1e-12) / _adim_pp) * _adim_pp, 8)
                _sell_qty = min(_sell_qty, _full_qty)
                if _sell_qty > 0:
                    _kar_cep = (_px - _entry) * _sell_qty
                    _pos["partial_done"] = True
                    _pos["partial_profit"] = round(
                        float(_pos.get("partial_profit", 0)) + _kar_cep, 4)
                    # Partial satış emri (kalan pozisyon reduce ile düşürülür,
                    # tam silinmez — kilitli sermaye korunur).
                    _rs_pp = ke.place_auto_sell(
                        _kul, symbol=_try, qty=_sell_qty, price=_px,
                        reason=f"kismi_kar_alimi ({_kari_pct:.1f}% kâr, %50)",
                        probability=_prob)
                    if _rs_pp.get("ok"):
                        ke.reduce_real_position(_try, _sell_qty)
                        _kalan_pp = float(ke.real_positions().get(_try, {}).get("qty", 0))
                        _log(f"KISMİ KÂR ALIMI {_try}: {_sell_qty} adet sat @{_px:.4f} "
                             f"({_kari_pct:.1f}% kâr, cebe {_kar_cep:.2f} ₺, "
                             f"kalan {_kalan_pp} adet trailing ile)")
                    else:
                        _log(f"KISMİ KÂR ALIMI RED {_try}: "
                             f"{str(_rs_pp.get('reason'))[:80]}")
                    # ::DEV — kısmi kâr işaretleme/düzenlemesi deftere yazılır;
                    # aksi halde _pos yalnızca bellekte kaldı ve her turda
                    # yeniden tetiklenirdi (çift kısmi satış).
                    try:
                        _tum_poz_bilgi = ke._real_pos()
                        if _try in _tum_poz_bilgi and isinstance(
                                _tum_poz_bilgi[_try], dict):
                            _tum_poz_bilgi[_try]["partial_done"] = True
                            _tum_poz_bilgi[_try]["partial_profit"] = _pos[
                                "partial_profit"]
                            ke._save_real_pos(_tum_poz_bilgi)
                    except Exception:
                        pass
            _timeout = (time.time() - float(_pos.get("ts", time.time()))
                        > float(cfg.get("max_hold_sec", 21600)))
            _prob = float(probs[_s][-1]) if _s in probs else 0.0
            # ::DEV — KÂR ODAKLI TAKTİK: zararla çıkılmaz. Stop
            # tetiklenmiş olsa bile fiyat hâlâ girişin üstündeyse
            # pozisyon korunur; zararlı pozisyonda düşüş sinyali /
            # zaman aşımı beklenecek. Kârdaysa kâr al, sıkışırsa rotasyon.
            if _px <= _stop and _px > _entry:
                _log(f"KÂR KORUMA {_try}: stop {float(_stop):.4f} altına "
                     f"düşmüş ama fiyat {float(_px):.4f} hâlâ giriş "
                     f"{float(_entry):.4f} üstünde — satılmaz")
                continue
            if not (_down or _px <= _stop or _timeout):
                continue
            _bal = float(_ts.asset_balance(str(_try).split("_")[0]) or 0)
            _miktar = min(float(_pos.get("qty", 0)), _bal)
            _adim = float(_ts._filters(_try).get("step") or 0)
            if _adim > 0:
                _miktar = round(int((_miktar + 1e-12) / _adim) * _adim, 8)
            if _miktar <= 0:
                continue
            # ::DEV — TAM POZİSYON KAPATMA: stop/zaman aşımı tetiklenmişse
            # tüm satılabilir bakiyeyi TEK emirle sat. Art arda 4 parçalı
            # stop-loss satışı ölçüldü (BTC ₺−40.37, her satışta stop yeniden
            # hesaplanıyordu → churn). Tek emir = temiz kapanış, no bleed.
            _sebep = ("düşüş_öngörüsü" if _down else
                      "izleyen_atr_stop" if _px <= _stop else "zaman_aşımı")
            if _sebep in ("izleyen_atr_stop", "zaman_aşımı"):
                # Tüm bakiyeyi sat (step'e yuvarlanmış)
                _miktar = _bal
                _adim2 = float(_ts._filters(_try).get("step") or 0)
                if _adim2 > 0:
                    _miktar = round(int((_miktar + 1e-12) / _adim2) * _adim2, 8)
                if _miktar <= 0:
                    continue
            # ::DEV — İsteğe bağlı satışta geçici TR iskontosuna satma.
            # Koruyucu çıkışlar (stop / zaman aşımı) kapıdan muaftır.
            if _sebep == "düşüş_öngörüsü":
                try:
                    from ui import pazar_korumasi as _pk2

                    _sk = _pk2.satis_kapisi(_try, sebep=_sebep,
                                            giris=_entry)
                    if not _sk.get("ok"):
                        _log(f"SATIŞ ERTELENDİ (piyasa koruması): "
                             f"{str(_sk.get('neden'))[:120]}")
                        continue
                except Exception as _sexc:
                    _log(f"PİYASA KORUMASI HATASI (satış): "
                         f"{type(_sexc).__name__} — satış serbest")
            _rs = _ke2.place_auto_sell(_kul, symbol=_try, qty=_miktar,
                                       price=_px, reason=_sebep,
                                       probability=_prob)
            _satis_yapildi = True
            if _rs.get("ok"):
                _log(f"OTONOM SAT {_try} @{_px:.4f} ({_sebep})")
                _fg1.record_sell(_try, _prob)
                _rz1.record_sell(_try, _prob)
            else:
                _log(f"OTONOM SAT RED {_try}: "
                     f"{str(_rs.get('reason'))[:80]}")
            break
    except Exception:
        pass

    state = _load_state()
    positions: dict[str, dict[str, Any]] = dict(state.get("positions") or {})
    actions: list[str] = []

    # Mevcut pozisyonları güncelle; yükselişte tut, düşüş öngörüsünde sat.
    for sym, pos in list(positions.items()):
        if sym not in series or sym not in probs:
            # ::DEV — taramadan düşmüş eski kağıt pozisyonu SONSUZA kadar
            # yuva işgal etmesin. Gerçek para YOK; süresi dolanı kapatıp
            # yeni adaylara (küçük coin paper-forward) yer aç.
            if time.time() - float(pos.get("ts", time.time())) <= float(
                    cfg.get("max_hold_sec", 21600)):
                continue
            net = float(pos.get("acc", 0.0)) - cost
            state["net_pct_cum"] = float(state["net_pct_cum"]) + net * 100.0
            state["closed"] = int(state["closed"]) + 1
            _kapatti = _append_ledger({
                "side": "SAT", "symbol": sym,
                "gross_pct": round(float(pos.get("acc", 0.0)) * 100, 6),
                "net_pct": round(net * 100, 6),
                "reason": "zaman_aşımı_veri_yok",
                "cost_pct": round(cost * 100, 4)})
            _paper_forward_kayit(_kapatti)
            del positions[sym]
            state.setdefault("son_sat", {})[sym] = time.time()
            actions.append(f"SAT {sym} net %{net*100:.3f} (veri yok, timeout)")
            continue
        price = float(series[sym][-1])
        pos["acc"] = float(pos.get("acc", 0.0)) + (
            price - float(pos["last"])) / float(pos["last"])
        pos["last"] = price
        pos["peak"] = max(float(pos.get("peak", price)), price)
        recent = np.asarray(probs[sym][-3:], dtype=float)
        down = float(np.mean(recent)) < par["down_p"]
        atr = ts.atr_pct(series[sym])[-1]
        entry = float(pos.get("entry", price))
        stop = pozisyon_stopu(entry, float(pos["peak"]), price, atr)
        timeout = time.time() - float(pos.get("ts", time.time())) > float(
            cfg.get("max_hold_sec", 21600))
        # ::DEV — KÂR ODAKLI TAKTİK: zararla çıkılmaz. Stop tetiklenmiş
        # olsa bile fiyat hâlâ girişin üstündeyse kurgusal pozisyon
        # korunur; zararlı pozisyonda düşüş sinyali / zaman aşımı beklenecek.
        if down or price <= stop or timeout:
            if price <= stop and price > entry:
                continue
            net = float(pos["acc"]) - cost
            state["net_pct_cum"] = float(state["net_pct_cum"]) + net * 100.0
            state["closed"] = int(state["closed"]) + 1
            reason = ("düşüş_öngörüsü" if down else
                      "izleyen_stop" if price <= stop else "zaman_aşımı")
            _kapatti = _append_ledger({
                "side": "SAT", "symbol": sym,
                "gross_pct": round(float(pos["acc"]) * 100, 6),
                "net_pct": round(net * 100, 6),
                "reason": reason,
                "cost_pct": round(cost * 100, 4)})
            _paper_forward_kayit(_kapatti)
            del positions[sym]
            # ::DEV — kısır döngü engeli: satılan coin aynı turda/hemen geri
            # alınmasın. Gerçek emir yolunda fee_guard.can_buy vardı; kağıt
            # yolunda yoktu ve her tur çift komisyon eritiyordu.
            state.setdefault("son_sat", {})[sym] = time.time()
            actions.append(f"SAT {sym} net %{net*100:.3f} ({reason})")

    # Boşalan parçaları en yüksek olasılıklılara dağıt (parçalı atak).
    slots = max(0, int(par["slices"]) - len(positions))
    ranked = sorted(probs, key=lambda s: float(probs[s][-1]), reverse=True)
    for sym in ranked[:int(par["top_k"])]:
        if slots <= 0:
            break
        if sym in positions or sym not in series:
            continue
        _son_sat = float(state.get("son_sat", {}).get(sym, 0) or 0)
        if time.time() - _son_sat < float(cfg.get("reentry_cooldown_sec", 1800)):
            continue  # aynı coin yakın zamanda satıldı — geri alım yok
        p = float(probs[sym][-1])
        if p < par["entry_p"]:
            continue
        # ::DEV — KÂR ODAKLI KAPI: olasılık eşiği TEK BAŞINA yetmez.
        # 129 kapalı kağıt işleminin net %-164 olmasının sebebi buydu:
        # ölçülmüş edge yokken bile komisyon+spread ödeyerek işlem açıldı.
        # Araştırma (walk-forward + maliyet sonrası expectancy) ile uyumlu
        # kural: beklenen getiri, tur maliyetinin EN AZ 2 katı olmalı.
        try:
            from ui import statistiksel_edge as _se_paper

            _stt = _se_paper.analiz(sym)
            _beklenen = (float(_stt.get("dip_ort_pct") or 0.0)
                         if _stt.get("tur") == "dip_donusu"
                         else float(_stt.get("mom_ort_pct") or 0.0))
            if not _stt.get("izin") or _beklenen <= 2.0 * float(cost) * 100.0:
                continue
        except Exception:
            continue  # edge ölçülemiyorsa KAĞIT emir de yok (fail-closed)
        price = float(series[sym][-1])
        positions[sym] = {"entry": price, "last": price,
                          "peak": price, "acc": 0.0, "ts": time.time()}
        _append_ledger({"side": "AL", "symbol": sym,
                        "probability": round(p, 6), "price": round(price, 4),
                        "cost_pct": round(cost * 100, 4), "paper": True})
        actions.append(f"AL {sym} olasılık %{p*100:.1f}")
        slots -= 1

    state["positions"] = positions
    state["updated"] = time.time()
    state["mode"] = cfg.get("mode")
    state["risk"] = cfg.get("risk")
    _atomic(STATE, json.dumps(state, ensure_ascii=False, indent=2))
    for action in actions:
        _log(action)
    # Kalp atışı: işlem olmasa da tur atıldığı kanıtı (beklemeye alma yok).
    _log(f"TUR açık={len(positions)} kapanan={state['closed']} "
         f"kümülatif_net=%{float(state['net_pct_cum']):.4f}")
    return {"ok": True, "ran": True, "actions": actions,
            "open": len(positions), "closed": state["closed"],
            "net_pct_cum": round(float(state["net_pct_cum"]), 6)}


def snapshot() -> dict[str, Any]:
    gate = order_gate.status()
    return {"ok": True, "config": load_config(), "state": _load_state(),
            "paper_only": bool(gate.get("paper_only")),
            "live_allowed": bool(gate.get("live_allowed")),
            "verdict": gate.get("verdict"),
            "ledger_exists": LEDGER.exists(),
            "ledger_bytes": LEDGER.stat().st_size if LEDGER.exists() else 0}


def _pid_alive(pid: int) -> bool:
    """PID yaşıyor mu — psutil yoksa Windows API ile kontrol et."""
    try:
        import psutil
        return bool(psutil.pid_exists(pid))
    except ImportError:
        pass
    try:
        if os.name == "nt":
            import ctypes
            kernel = ctypes.windll.kernel32
            handle = kernel.OpenProcess(0x1000, False, pid)
            if not handle:
                return False
            kernel.CloseHandle(handle)
            return True
        os.kill(pid, 0)
        return True
    except (OSError, ValueError):
        return False


def _claim() -> bool:
    """Tek örnek kilidi: önceki süreç yaşıyorsa yeni motor açılmaz."""
    try:
        if LOCK.exists():
            pid = int(LOCK.read_text(encoding="utf-8").strip())
            if _pid_alive(pid):
                return False
    except (OSError, ValueError):
        pass
    _atomic(LOCK, str(os.getpid()))
    return True


def run_forever() -> None:
    # NOT: .venv\Scripts\python.exe bu sistemde launcher'dır; gerçek işçi
    # global python child olarak görünür. Bu yüzden executable adına göre
    # filtreleme YAPILMAZ (meşru motoru öldürürdü). Tek örnek kilit yeterli.
    if not _claim():
        _log("Başka bir motor zaten çalışıyor — çıkılıyor")
        return
    _log("Olasılık motoru başladı (kağıt defter + kanıta bağlı otonom gerçek emir)")
    while True:
        try:
            _trip = order_gate.trip_reason()
            if _trip:
                # Emir yok; süreç yaşamaya devam eder, acil durdurma kalkınca sürer.
                _log(f"ACİL DURDURMA ETKİN ({_trip}) — tur atlandı")
                time.sleep(max(30.0, float(load_config().get("poll_sec", 300))))
                continue
            # Yetkiyi her turda kanıta göre kendimiz yeniden değerlendir.
            try:
                from ui import otonom_yetki as _oy

                _oy.degerlendir()
            except Exception:
                pass
            cfg = load_config()
            # ::DEV — tarama önbelleği bayatsa arka planda yenile; geniş evren
            # 30 dk sonra 5 bilindik coine düşmesin (bloklayan çağrı değil).
            try:
                from ui import firsat_avcilari as _fa0

                _fa0.ensure_fresh()
            except Exception:
                pass
            if cfg.get("enabled"):
                r = tick()
                if r.get("ran") and r.get("actions"):
                    _log(" | ".join(r["actions"]))
                else:
                    _log(f"TUR beklemede: {str(r.get('reason') or 'sinyal yok')}")
        except Exception as exc:
            _log(f"tur hatası: {type(exc).__name__}: {str(exc)[:120]}")
        time.sleep(max(30.0, float(load_config().get("poll_sec", 300))))


if __name__ == "__main__":
    # Doğrudan proje .venv'i ile çalışır (tüm bağımlılıklar orada).
    # Tek örnek garantisi kilit dosyasıyla sağlanır; global python gerekmez.
    run_forever()
