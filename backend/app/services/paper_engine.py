"""P0-23 — PAPER (KÂĞIT) İŞLEM MOTORU.

Panel sürecinden BAĞIMSIZ tek durum kaynağı: `users/<kullanıcı>/paper_engine.json`.
Panel (`ui/paper.py`), FastAPI uçları ve mobil aynı fonksiyonları çağırır.

Akış: ``calistir()`` → kilit → niyet anahtarı (tekrar koruması) → guard
(kill-switch/HALT) → bakiye/pozisyon denetimi → eşleşme (verilen fiyattan
dolum) → kasa + pozisyon + equity güncellemesi → sonuç.

Kalıcılık: her çağrıda dosyadan okunur, atomik yazılır. Süreç yeniden
başlayınca kasa/pozisyon kaybolmaz. Eşzamanlılık: süreç içi `threading.Lock`
+ dosya kilidi (``paper_engine.lock``, O_CREAT|O_EXCL).

Durum dosyasında parola/anahtar YOK; yalnız kasa, pozisyon ve dolum kayıtları.
Komisyon alınmaz (panel davranışı korunur).
"""

from __future__ import annotations

import json
import math
import os
import re
import threading
import time
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

#: Durum kökü. Testler bu sabiti geçici dizine yönlendirir.
# HSC_PAPER_STATE_DIR: geçici test profili için izole paper dizini.
STATE_DIR = Path(
    os.environ.get("HSC_PAPER_STATE_DIR")
    or (Path(__file__).resolve().parents[3] / "users")
)
DOSYA_ADI = "paper_engine.json"
KILIT_ADI = "paper_engine.lock"
MAKS_DOLUM = 500                 # dolum defteri sınırı (dosya büyümesin)
KILIT_BEKLEME_SN = 5.0
KILIT_BAYAT_SN = 10.0

SONUCLAR = ("doldu", "reddedildi", "tekrar")
_AD = re.compile(r"[a-z0-9_.-]{3,32}")
_ISLEM_KILIDI = threading.Lock()


def _kullanici(username: Any) -> str:
    ad = str(username or "").strip().lower()
    if not _AD.fullmatch(ad):
        raise ValueError("gecersiz_kullanici")
    return ad


def _dizin(username: str) -> Path:
    return Path(STATE_DIR) / username


def _yol(username: str) -> Path:
    return _dizin(username) / DOSYA_ADI


def _bos(username: str) -> dict[str, Any]:
    return {"surum": 1, "kullanici": username, "nakit": _baslangic_sermaye(),
            "pozisyonlar": [], "dolumlar": [], "sonraki_id": 1}


def _baslangic_sermaye() -> float:
    """Başlangıç kasası: `config.yaml` `risk.initial_capital`; okunamazsa 0.0."""
    try:
        from borsa_bot.config import Config

        deger = Config().get("risk", "initial_capital")
        sayi = float(deger)
        return sayi if math.isfinite(sayi) and sayi > 0 else 0.0
    except Exception:
        return 0.0


@contextmanager
def _kilit(username: str) -> Iterator[None]:
    """Süreç içi + süreçler arası kilit (çift dolum üretmez)."""
    with _ISLEM_KILIDI:
        yol = _dizin(username) / KILIT_ADI
        yol.parent.mkdir(parents=True, exist_ok=True)
        son = time.time() + KILIT_BEKLEME_SN
        fd = None
        while fd is None:
            try:
                fd = os.open(yol, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            except OSError:
                try:
                    if time.time() - yol.stat().st_mtime > KILIT_BAYAT_SN:
                        yol.unlink()
                except OSError:
                    pass
                if time.time() > son:
                    raise TimeoutError("paper_motoru_kilidi_alinamadi")
                time.sleep(0.01)
        try:
            yield
        finally:
            try:
                os.close(fd)
                yol.unlink()
            except OSError:
                pass


def _eski_pozisyonlar(username: str) -> list[dict[str, Any]]:
    """P0-23 devir: eski panel defteri `users/<ad>/portfolio.json`.

    Motor ilk kez çalışınca mevcut kurgusal pozisyonlar KAYBOLMAZ; kasa,
    giriş maliyeti kadar azaltılarak devralınır.
    """
    try:
        from ui import auth

        veri = auth.read_json(auth.portfolio_path(username), [])
    except Exception:
        return []
    return [dict(p) for p in veri if isinstance(p, dict)] if isinstance(veri, list) else []


def _oku(username: str) -> dict[str, Any]:
    yol = _yol(username)
    if not yol.exists():
        veri = _bos(username)
        eski = _eski_pozisyonlar(username)
        if eski:
            veri["pozisyonlar"] = eski
            veri["sonraki_id"] = len(eski) + 1
            maliyet = sum(float(p.get("qty") or 0) * float(p.get("entry_price") or 0)
                          for p in eski)
            veri["nakit"] = max(0.0, float(veri["nakit"]) - maliyet)
        return veri
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise ValueError("paper_durumu_bozuk")
    if not isinstance(veri, dict) or int(veri.get("surum", 0) or 0) != 1:
        raise ValueError("paper_durumu_bozuk")
    veri.setdefault("pozisyonlar", [])
    veri.setdefault("dolumlar", [])
    veri.setdefault("nakit", 0.0)
    veri.setdefault("sonraki_id", len(veri["pozisyonlar"]) + 1)
    return veri


def _yaz(username: str, veri: dict[str, Any]) -> None:
    yol = _yol(username)
    yol.parent.mkdir(parents=True, exist_ok=True)
    veri["dolumlar"] = list(veri.get("dolumlar") or [])[-MAKS_DOLUM:]
    gecici = yol.with_suffix(".tmp")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=2),
                      encoding="utf-8")
    os.replace(gecici, yol)


def _sayi(deger: Any, alan: str) -> float:
    try:
        sayi = float(deger)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{alan}_gecersiz") from exc
    if not math.isfinite(sayi) or sayi <= 0:
        raise ValueError(f"{alan}_gecersiz")
    return sayi


def _oran(deger: Any, alan: str) -> float:
    """Komisyon/kayma/makas oranı: sonlu ve negatif olmayan."""
    try:
        oran = float(deger or 0.0)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{alan}_gecersiz") from exc
    if not math.isfinite(oran) or oran < 0 or oran >= 1:
        raise ValueError(f"{alan}_gecersiz")
    return oran


def _guard() -> str:
    """Kill-switch / HALT / trip nedeni (boş = geçti)."""
    try:
        from ui import kill_switch as ks

        if ks.is_active() or ks.is_halted()[0]:
            return "kill-switch/HALT aktif"
    except Exception:
        # Fail-closed: durum okunamazsa emir üretilmez.
        return "kill-switch/HALT okunamadı"
    try:
        from ui import order_gate

        return str(order_gate.trip_reason() or "")
    except Exception:
        return "order_gate okunamadı"


def _niyet(symbol: str, side: str, qty: float, price: float,
           strategy: str, bar_time: Any, simdi: float | None) -> str:
    """P0-16 yaklaşımı: deterministik niyet anahtarı (tekrar aynı anahtar)."""
    from ui.emir_defteri import niyet_anahtari, zaman_bucket

    return niyet_anahtari(symbol, side, qty, price, strategy,
                          zaman_bucket(bar_time, simdi=simdi))


def ozet(username: str, prices: dict[str, float] | None = None) -> dict[str, Any]:
    """Kasa + pozisyon + equity (tek durum kaynağından)."""
    ad = _kullanici(username)
    veri = _oku(ad)
    fiyatlar = {str(k).upper(): float(v) for k, v in (prices or {}).items()
                if str(v or 0)}
    pozisyonlar = list(veri.get("pozisyonlar") or [])
    deger = 0.0
    for pos in pozisyonlar:
        fiyat = fiyatlar.get(str(pos.get("symbol") or "").upper())
        deger += float(pos.get("qty") or 0) * float(
            fiyat if fiyat is not None else pos.get("entry_price") or 0)
    nakit = float(veri.get("nakit") or 0.0)
    return {"kullanici": ad, "nakit": round(nakit, 4),
            "nakit_exact": nakit,
            "pozisyon_degeri": round(deger, 4),
            "equity": round(nakit + deger, 4),
            "equity_exact": nakit + deger,
            "pozisyonlar": pozisyonlar,
            "dolum_sayisi": len(veri.get("dolumlar") or []),
            "sonraki_id": int(veri.get("sonraki_id") or 1)}


def calistir(username: Any, *, symbol: Any, side: Any, qty: Any, price: Any,
             niyet: str | None = None, bar_time: Any = None,
             strategy: str = "paper", stop: Any = None, target: Any = None,
             reason: str = "", confidence: Any = 0,
             simdi: float | None = None,
             guard_atla: bool = False,
             commission_pct: Any = 0.0, slippage_pct: Any = 0.0,
             spread_pct: Any = 0.0, initial_capital: Any = None) -> dict[str, Any]:
    """Paper emri yürüt: guard → bakiye/pozisyon → eşleşme → durum.

    Dönüş: ``ok, reason_code, mesaj, fill, durum``. Aynı niyet anahtarı
    ikinci kez gelirse **ikinci dolum yapılmaz** (``tekrar``).
    """
    ad = _kullanici(username)
    yon = str(side or "").strip().upper()
    if yon in ("AL", "0"):
        yon = "BUY"
    if yon in ("SAT", "1"):
        yon = "SELL"
    if yon not in ("BUY", "SELL"):
        return {"ok": False, "reason_code": "gecersiz_yon",
                "mesaj": "Yön BUY veya SELL olmalı", "fill": None}
    sembol = str(symbol or "").strip().upper()
    if not sembol:
        return {"ok": False, "reason_code": "gecersiz_sembol",
                "mesaj": "Sembol gerekli", "fill": None}
    try:
        adet = _sayi(qty, "qty")
        fiyat = _sayi(price, "price")
        kom = _oran(commission_pct, "commission_pct")
        slip = _oran(slippage_pct, "slippage_pct")
        spread = _oran(spread_pct, "spread_pct")
    except ValueError as exc:
        return {"ok": False, "reason_code": str(exc),
                "mesaj": "Miktar ve fiyat sonlu + pozitif olmalı", "fill": None}
    # TEK dolum/maliyet kuralı: backtest motoruyla aynı ortak fonksiyonlar.
    from borsa_bot.backtest import (commission_fee, entry_notional,
                                   execution_price, exit_proceeds)
    ham_fiyat = fiyat
    uygulama_fiyat = execution_price(ham_fiyat, yon, slippage=slip,
                                     spread=spread)

    an = float(simdi if simdi is not None else time.time())
    anahtar = niyet or _niyet(sembol, yon, adet, fiyat, strategy, bar_time, an)

    with _kilit(ad):
        dosya_vardi = _yol(ad).exists()
        veri = _oku(ad)
        if not dosya_vardi and initial_capital is not None:
            bas = _sayi(initial_capital, "initial_capital")
            veri["nakit"] = bas
        eski = next((f for f in veri["dolumlar"] if f.get("niyet") == anahtar), None)
        if eski is not None:
            return {"ok": True, "reason_code": "tekrar", "mesaj": "Aynı niyet: "
                    "ikinci dolum yapılmadı", "fill": eski,
                    "durum": ozet(ad), "idempotent": True}
        if not guard_atla:
            engel = _guard()
            if engel:
                return {"ok": False, "reason_code": "guard_reddi",
                        "mesaj": f"Paper emir engellendi: {engel}", "fill": None}
        nakit = float(veri.get("nakit") or 0.0)
        pozisyonlar = list(veri.get("pozisyonlar") or [])
        if yon == "BUY":
            maliyet = entry_notional(adet, uygulama_fiyat, kom)
            if maliyet > nakit + 1e-9:
                return {"ok": False, "reason_code": "yetersiz_bakiye",
                        "mesaj": f"Yetersiz bakiye: {maliyet:.2f} > {nakit:.2f}",
                        "fill": None}
            komisyon = commission_fee(adet, uygulama_fiyat, kom)
            pos_id = int(veri.get("sonraki_id") or 1)
            veri["sonraki_id"] = pos_id + 1
            pozisyon = {"id": f"{sembol}_{pos_id}", "symbol": sembol,
                        "qty": adet, "entry_price": uygulama_fiyat,
                        "entry_commission": komisyon, "entry_notional": maliyet,
                        "entry_raw_price": ham_fiyat,
                        "stop": float(stop) if stop else None,
                        "target": float(target) if target else None,
                        "confidence": int(confidence or 0), "reason": str(reason),
                        "opened_at": time.strftime("%Y-%m-%dT%H:%M:%S",
                                                   time.localtime(an)),
                        "peak_price": uygulama_fiyat}
            pozisyonlar.append(pozisyon)
            veri["pozisyonlar"] = pozisyonlar
            veri["nakit"] = nakit - maliyet
        else:
            pos = next((p for p in pozisyonlar
                        if str(p.get("symbol")).upper() == sembol), None)
            if pos is None:
                return {"ok": False, "reason_code": "pozisyon_yok",
                        "mesaj": f"{sembol} için açık paper pozisyon yok",
                        "fill": None}
            elde = float(pos.get("qty") or 0)
            if adet > elde + 1e-9:
                return {"ok": False, "reason_code": "pozisyon_yetersiz",
                        "mesaj": f"Satış adedi pozisyonu aşıyor: {adet} > {elde}",
                        "fill": None}
            giris = float(pos.get("entry_price") or 0)
            kalan = elde - adet
            if kalan <= 1e-9:
                pozisyonlar = [p for p in pozisyonlar if p is not pos]
            else:
                pos["qty"] = round(kalan, 8)
            komisyon = commission_fee(adet, uygulama_fiyat, kom)
            net_satis = exit_proceeds(adet, uygulama_fiyat, kom)
            veri["pozisyonlar"] = pozisyonlar
            veri["nakit"] = nakit + net_satis
            giris_toplam = float(pos.get("entry_notional") or entry_notional(adet, giris, kom))
            pozisyon = {"id": pos.get("id"), "symbol": sembol, "qty": adet,
                        "entry_price": giris, "pnl": round(net_satis - giris_toplam, 4)}
        dolum = {"niyet": anahtar, "at": round(an, 3), "symbol": sembol,
                 "side": yon, "qty": adet, "price": uygulama_fiyat,
                 "price_exact": uygulama_fiyat, "raw_price": ham_fiyat,
                 "commission": komisyon, "commission_pct": kom,
                 "slippage_pct": slip, "spread_pct": spread,
                 "reason": str(reason), "bar_time": bar_time,
                 "strategy": str(strategy), "sonuc": "doldu"}
        veri.setdefault("dolumlar", []).append(dolum)
        _yaz(ad, veri)
        sonuc = {"ok": True, "reason_code": "doldu", "mesaj": "Paper emir doldu",
                 "fill": dolum, "pozisyon": pozisyon, "durum": ozet(ad)}
        sonuc["durum"]["pozisyonlar"] = list(veri.get("pozisyonlar") or [])
        return sonuc


def kismi_kapat(username: Any, position_id: Any, qty: Any, exit_price: Any,
                reason: str = "", *, simdi: float | None = None) -> dict[str, Any] | None:
    """Pozisyonun bir kısmını fiyattan kapat (kâr realizasyonu; tam kapanış değil).

    Kalan pozisyonun ``qty`` alanı küçülür; ``partial_taken`` işaretlenir ve
    ``partial_profit``/``partial_qty`` birikir. Böylece aynı pozisyonda ikinci
    kez otomatik kısmi satış yapılmaz. Kasa satılan kısım kadar artar; komisyon
    panel davranışıyla aynı şekilde alınmaz (paper motoru kuralı).
    """
    ad = _kullanici(username)
    try:
        adet = _sayi(qty, "qty")
        fiyat = _sayi(exit_price, "exit_price")
    except ValueError as exc:
        return {"ok": False, "reason_code": str(exc),
                "mesaj": "Kısmi miktar ve fiyat sonlu + pozitif olmalı", "fill": None}
    an = float(simdi if simdi is not None else time.time())
    with _kilit(ad):
        veri = _oku(ad)
        pozisyonlar = list(veri.get("pozisyonlar") or [])
        pos = next((p for p in pozisyonlar
                    if str(p.get("id")) == str(position_id)), None)
        if pos is None:
            return None
        if pos.get("partial_taken"):
            return {"ok": False, "reason_code": "kismi_zaten_alindi",
                    "mesaj": "Bu pozisyonda kısmi kâr daha önce alındı", "fill": None}
        elde = float(pos.get("qty") or 0)
        if adet >= elde - 1e-9:
            return {"ok": False, "reason_code": "kismi_miktar_gecersiz",
                    "mesaj": f"Kısmi miktar kalan pozisyondan küçük olmalı: {adet} >= {elde}",
                    "fill": None}
        ans = _guard()
        if ans:
            return {"ok": False, "reason_code": "guard_reddi",
                    "mesaj": f"Paper kısmi satış engellendi: {ans}", "fill": None}
        sembol = str(pos.get("symbol") or "").upper()
        anahtar = _niyet(sembol, "SELL", adet, fiyat, "paper_kismi_kar", None, an)
        eski = next((f for f in veri.get("dolumlar") or []
                     if f.get("niyet") == anahtar), None)
        if eski is not None:
            return {"ok": True, "reason_code": "tekrar", "idempotent": True,
                    "mesaj": "Aynı niyet: ikinci kısmi dolum yapılmadı",
                    "fill": eski, "durum": ozet(ad)}
        giris = float(pos.get("entry_price") or 0)
        kalan = round(elde - adet, 8)
        kar = round((fiyat - giris) * adet, 4)
        pos["qty"] = kalan
        pos["partial_taken"] = True
        pos["partial_taken_at"] = time.strftime("%Y-%m-%dT%H:%M:%S",
                                                time.localtime(an))
        pos["partial_qty"] = round(float(pos.get("partial_qty") or 0) + adet, 8)
        pos["partial_profit"] = round(float(pos.get("partial_profit") or 0) + kar, 4)
        veri["pozisyonlar"] = pozisyonlar
        veri["nakit"] = float(veri.get("nakit") or 0.0) + adet * fiyat
        dolum = {"niyet": anahtar, "at": round(an, 3), "symbol": sembol,
                 "side": "SELL", "qty": adet, "price": fiyat,
                 "strategy": "paper_kismi_kar", "sonuc": "doldu",
                 "partial": True, "reason": str(reason)}
        veri.setdefault("dolumlar", []).append(dolum)
        _yaz(ad, veri)
        sonuc = {"ok": True, "reason_code": "doldu", "mesaj": "Paper kısmi satış doldu",
                 "fill": dolum, "partial": True, "symbol": sembol,
                 "entry": giris, "exit": round(fiyat, 4), "qty": adet,
                 "remaining_qty": kalan, "partial_profit": kar,
                 "pnl_pct": round((fiyat / giris - 1) * 100, 2) if giris > 0 else 0.0,
                 "pnl_amount": kar, "reason": str(reason),
                 "durum": ozet(ad)}
        sonuc["durum"]["pozisyonlar"] = list(veri.get("pozisyonlar") or [])
        return sonuc


def portfoy(username: Any) -> list[dict[str, Any]]:
    """Panelin okuduğu pozisyon listesi (tek kaynak)."""
    return list(_oku(_kullanici(username)).get("pozisyonlar") or [])


def dolumlar(username: Any) -> list[dict[str, Any]]:
    """Paper dolum defteri (parite/denetim için tek kaynak)."""
    return list(_oku(_kullanici(username)).get("dolumlar") or [])


def portfoy_kaydet(username: Any, pozisyonlar: list[dict[str, Any]]) -> None:
    """Panelin tepe fiyat güncellemesi gibi yazmaları (kilitli)."""
    ad = _kullanici(username)
    with _kilit(ad):
        veri = _oku(ad)
        veri["pozisyonlar"] = list(pozisyonlar or [])
        _yaz(ad, veri)


def kapat(username: Any, position_id: Any, exit_price: Any, reason: str = "",
          *, simdi: float | None = None) -> dict[str, Any] | None:
    """Pozisyonu fiyattan kapat (satış yolu). Pozisyon yoksa None."""
    ad = _kullanici(username)
    veri = _oku(ad)
    hedef = next((p for p in veri.get("pozisyonlar") or []
                  if str(p.get("id")) == str(position_id)), None)
    if hedef is None:
        return None
    sonuc = calistir(ad, symbol=hedef.get("symbol"), side="SELL",
                     qty=float(hedef.get("qty") or 0), price=exit_price,
                     strategy="paper_kapat", reason=reason, simdi=simdi)
    if not sonuc.get("ok"):
        raise ValueError(sonuc.get("mesaj") or sonuc.get("reason_code"))
    giris = float(hedef.get("entry_price") or 0)
    cikis = float(exit_price)
    return {"symbol": hedef.get("symbol"), "entry": giris,
            "exit": round(cikis, 4),
            "qty": float(hedef.get("qty") or 0),
            "pnl_pct": round((cikis / giris - 1) * 100, 2) if giris > 0 else 0.0,
            "pnl_amount": round((cikis - giris) * float(hedef.get("qty") or 0), 2),
            "reason": reason, "confidence": hedef.get("confidence", 0),
            "entry_signal": hedef.get("reason", ""),
            "fill": sonuc.get("fill")}


def status(username: Any = "hakan") -> dict[str, Any]:
    """Panel/mobil görünümü: kasa, equity, pozisyon sayısı."""
    try:
        veri = ozet(username)
    except ValueError as exc:
        return {"ok": False, "reason_code": str(exc), "verdict": "NO-GO",
                "live_allowed": False}
    return {"ok": True, "verdict": "NO-GO", "live_allowed": False,
            "motor": "paper_engine", "kaynak": DOSYA_ADI, **veri}
