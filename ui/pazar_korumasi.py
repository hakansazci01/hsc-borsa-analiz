"""::DEV — PİYASA KORUMASI: sermayeyi eriten sessiz hataları ölçen kapılar.

Neden bu modül var (ölçüldü, 01.12.2026):
- Analiz fiyatı global USDT × USDTRY iken gerçek Binance TR fiyatı farklı
  olabiliyor (kur sapması +%0.20, borsa primi ayrıca değişiyor).
- Alışta makas (spread) ve emir defteri derinliği ölçülmeden verilen emir,
  küçük bir "kâr" fırsatını komisyona ve kaymaya çevirebiliyor.
- Gerçekleşen dolum fiyatları (`executedPrice`) kayda geçiyor ama maliyet
  modeli bunları kullanmıyordu; yani kayma tahmini ölçüsüz kalıyordu.
- Satışta borsa dünya fiyatının belirgin altındaysa (geçici iskonto),
  panik satışı sermayeyi doğrudan eritiyor.

Bu modül yalnızca OKUR; emir göndermez, bakiye değiştirmez.
Tüm kararlar fail-closed'dur: veri yoksa yeni risk açılmaz.
Koruyucu çıkışlar (stop, zaman aşımı) bu kapıdan MUAFTIR — onların işi
sermayeyi korumaktır, iskonto ölçümü değil.
"""
from __future__ import annotations

import contextlib
import json
import math
import statistics
import time
import urllib.request
from pathlib import Path
from typing import TYPE_CHECKING, Any
from urllib.parse import quote

if TYPE_CHECKING:
    from collections.abc import Iterable

ROOT = Path(__file__).resolve().parent.parent
KAYIT_YOLU = ROOT / "users" / "piyasa_korumasi.jsonl"
TARAMA_DOSYASI = ROOT / "users" / "firsat_tarama.json"
EMIR_DOSYASI = ROOT / "users" / "kullanici_emirler.jsonl"

# Eşikler ölçüme dayalıdır; her biri tek yerde değiştirilebilir.
ESIKLER: dict[str, float] = {
    # Binance TR, dünya fiyatından (global USDT × canlı USDTRY) en fazla bu
    # kadar pahalı olabilir. Üstünde alım yapmak tur maliyetini peşinen yer.
    "tr_prim_max_pct": 0.60,
    # Makas, beklenen brüt edge'in en fazla bu oranı olabilir.
    "makas_edge_orani_max": 0.35,
    # Mutlak tavan: 50 baz puandan geniş makasta likidite zayıftır.
    "makas_mutlak_max_pct": 0.50,
    # TR fiyatı dünya fiyatının bu kadar altındaysa isteğe bağlı satış
    # ertelenir (koruyucu çıkışlar hariç).
    "satis_iskonto_max_pct": 1.00,
    # İsteğe bağlı satışın ertelenmesi bu süre içinde bu sayıyı aşarsa
    # sermaye kilitlenmesin diye satışa izin verilir.
    "satis_erteleme_pencere_sn": 1800.0,
    "satis_erteleme_max": 3,
    # Kotasyon yaşı: bu süreden eski fiyatla karar verilmez.
    "kotasyon_max_yas_sn": 60.0,
    # Tarama önbelleği 6 saatten eskiyse evren kanıtı sayılmaz.
    "tarama_max_yas_sn": 6 * 3600.0,
    # Pozisyon, ilk 5 seviye alış derinliğinin en fazla bu oranı olabilir.
    "derinlik_katilim_max": 0.05,
    # Ölçülen kayma yoksa kullanılan temkinli varsayım.
    "kayma_varsayilan_pct": 0.25,
    # |kayma| bu sınırı aşarsa veri hatası sayılır (bayat fiyat kaydı).
    "kayma_aykiri_pct": 3.00,
    "kayma_min_ornek": 5,
    # Komisyon + kayma + marj sonrası en az bu kadar net kalmalı.
    "net_edge_min_pct": 0.05,
    # Belirsizlik marjı (ölçüm hatası payı).
    "guvenlik_marji_pct": 0.10,
}

GLOBAL_TICKER = "https://api.binance.com/api/v3/ticker/price?symbols={syms}"


# --------------------------------------------------------------------------
# Küçük yardımcılar
# --------------------------------------------------------------------------
def _get_json(url: str, timeout: float = 8.0) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (HSC)"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8"))


def _tr_name(global_symbol: str) -> str:
    g = str(global_symbol).upper()
    if g.endswith("USDT"):
        return f"{g[:-4]}_TRY"
    return g.replace("USDT", "_TRY")


def _global_name(symbol: str) -> str:
    return str(symbol).upper().replace("_TRY", "USDT")


def _fx(fetch: Any = None) -> float | None:
    try:
        from ui import bnb_public_data as _bd

        rate = float(_bd.usdtry() or 0)
        return rate if rate > 0 else None
    except Exception:
        return None


# --------------------------------------------------------------------------
# Adil fiyat: dünya fiyatı (global USDT) × canlı USDTRY
# --------------------------------------------------------------------------
def adil_fiyatlar(symbols: Iterable[str], *, fetch: Any = None,
                  fx: float | None = None) -> dict[str, dict[str, Any]]:
    """Semboller için dünya fiyatını TEK istekte okur; uydurma YOK.

    Dönüş: {symbol: {"ok", "fiyat", "fx", "ts", "reason"}}.
    `fetch` enjekte edilebilir (test). Ağ yoksa ok=False.
    """
    liste = [str(s).upper() for s in symbols]
    oran = float(fx) if fx is not None else _fx()
    out: dict[str, dict[str, Any]] = {
        s: {"ok": False, "fiyat": None, "fx": oran, "ts": time.time(),
            "reason": "USD/TRY yok" if not oran else "fiyat yok"}
        for s in liste
    }
    if not oran:
        return out
    globals_ = [(_global_name(s), s) for s in liste]
    payload = json.dumps([g for g, _ in globals_], separators=(",", ":"))
    url = GLOBAL_TICKER.format(syms=quote(payload))
    try:
        data = (fetch or _get_json)(url)
    except Exception as exc:
        for s in liste:
            out[s]["reason"] = f"global fiyat hatası: {type(exc).__name__}"
        return out
    fiyatlar: dict[str, float] = {}
    if isinstance(data, list):
        for row in data:
            try:
                fiyatlar[str(row.get("symbol"))] = float(row.get("price"))
            except (TypeError, ValueError, AttributeError):
                continue
    elif isinstance(data, dict) and data.get("symbol"):
        with contextlib.suppress(TypeError, ValueError):
            fiyatlar[str(data["symbol"])] = float(data["price"])
    for g, s in globals_:
        px = fiyatlar.get(g)
        if px and px > 0:
            out[s] = {"ok": True, "fiyat": px * oran, "fx": oran,
                      "ts": time.time(), "reason": ""}
        elif out[s]["reason"] == "fiyat yok":
            out[s]["reason"] = "global fiyat dönmedi"
    return out


def adil_fiyat(symbol: str, *, fetch: Any = None,
               fx: float | None = None) -> dict[str, Any]:
    return adil_fiyatlar([symbol], fetch=fetch, fx=fx).get(
        str(symbol).upper(), {"ok": False, "reason": "bilinmeyen sembol"})


# --------------------------------------------------------------------------
# Ölçülen kayma: gerçekleşen dolum fiyatı ile istenen fiyat farkı
# --------------------------------------------------------------------------
def olculen_kayma(symbol: str | None = None, *, limit: int = 200,
                  path: Path | None = None) -> dict[str, Any]:
    """Gerçekleşen dolumlardan maliyet yönlü kayma yüzdesi.

    BUY:  (executed / istenen − 1) · 100   → pahalı dolum pozitif
    SELL: (istenen / executed − 1) · 100   → ucuz satış pozitif
    |değer| > kayma_aykiri_pct olan kayıtlar bayat fiyat hatası sayılır ve
    ortalamaya sokulmaz (ayrı sayaçta raporlanır).
    """
    hedef = path or EMIR_DOSYASI
    n_ham = 0
    aykiri = 0
    degerler: list[float] = []
    try:
        satirlar = hedef.read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        satirlar = []
    for line in satirlar[-max(1, int(limit)) * 4:]:
        if not line.strip():
            continue
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if str(row.get("kind")) != "ORDER":
            continue
        sym = str(row.get("symbol") or "").upper()
        if symbol and sym != str(symbol).upper():
            continue
        side = str(row.get("side") or "").upper()
        try:
            istenen = float(row.get("price") or 0)
            body = (((row.get("result") or {}).get("data") or {}).get("data")
                    if isinstance(row.get("result"), dict) else {}) or {}
            dolan_px = float(body.get("executedPrice") or 0)
            dolan_qty = float(body.get("executedQty") or 0)
        except (TypeError, ValueError):
            continue
        if istenen <= 0 or dolan_px <= 0 or dolan_qty <= 0:
            continue
        n_ham += 1
        if side == "BUY":
            v = (dolan_px / istenen - 1.0) * 100.0
        elif side == "SELL":
            v = (istenen / dolan_px - 1.0) * 100.0
        else:
            continue
        if abs(v) > float(ESIKLER["kayma_aykiri_pct"]) or not math.isfinite(v):
            aykiri += 1
            continue
        degerler.append(v)
    n = len(degerler)
    out: dict[str, Any] = {
        "n": n, "ham": n_ham, "aykiri": aykiri,
        "medyan_pct": None, "ortalama_pct": None, "p90_pct": None,
        "kaynak": "varsayılan", "order_sent": False,
    }
    if n:
        siralı = sorted(degerler)
        out["medyan_pct"] = round(statistics.median(siralı), 4)
        out["ortalama_pct"] = round(statistics.fmean(siralı), 4)
        idx = min(n - 1, max(0, round(n * 0.90) - 1))
        out["p90_pct"] = round(siralı[idx], 4)
    if n >= int(ESIKLER["kayma_min_ornek"]):
        out["kaynak"] = "ölçülen"
    return out


def maliyet_pct(symbol: str | None = None, *, kayma: dict[str, Any] | None = None,
                path: Path | None = None) -> dict[str, Any]:
    """Tur maliyeti: 2×komisyon + ölçülen kayma + güvenlik marjı."""
    try:
        from ui import fee_guard as _fg

        taker = float(_fg.live_fees().get("taker_pct", 0.002)) * 100.0
        kaynak = "canlı borsa"
    except Exception:
        taker, kaynak = 0.20, "temkinli varsayım"
    k = kayma if kayma is not None else olculen_kayma(symbol, path=path)
    if k.get("n", 0) >= int(ESIKLER["kayma_min_ornek"]):
        # Lehine kayma maliyet sayılmaz; aleyhe kayma aynen eklenir.
        kayma_pct = max(0.0, float(k.get("medyan_pct") or 0.0))
    else:
        kayma_pct = float(ESIKLER["kayma_varsayilan_pct"])
    marj = float(ESIKLER["guvenlik_marji_pct"])
    toplam = 2.0 * taker + kayma_pct + marj
    return {
        "komisyon_pct": round(2.0 * taker, 4),
        "taker_pct": round(taker, 4),
        "kayma_pct": round(kayma_pct, 4),
        "marj_pct": round(marj, 4),
        "toplam_pct": round(toplam, 4),
        "kayma_kaynagi": k.get("kaynak"),
        "komisyon_kaynagi": kaynak,
    }


# --------------------------------------------------------------------------
# Veri hazırlığı (fail-closed)
# --------------------------------------------------------------------------
def _tarama_yasi(path: Path | None = None) -> float | None:
    try:
        data = json.loads((path or TARAMA_DOSYASI).read_text(encoding="utf-8"))
        ts = float(data.get("ts") or 0)
        return max(0.0, time.time() - ts) if ts > 0 else None
    except (OSError, ValueError, TypeError):
        return None


def veri_hazir(symbol: str | None = None, *, tarama_gerekli: bool = True,
               tr: dict[str, Any] | None = None,
               adil: dict[str, Any] | None = None,
               tarama_yolu: Path | None = None) -> dict[str, Any]:
    """Karar için veri tazeliği: FX + TR defteri + tarama önbelleği."""
    eksik: list[str] = []
    if adil is None and symbol:
        adil = adil_fiyat(symbol)
    if adil is not None and not adil.get("ok"):
        eksik.append(f"adil fiyat: {adil.get('reason') or 'yok'}")
    if symbol:
        if tr is None:
            try:
                from ui import tr_book as _tb

                tr = _tb.quote(symbol)
            except Exception as exc:
                tr = {"ok": False, "reason": f"{type(exc).__name__}"}
        if not tr.get("ok"):
            eksik.append(f"TR emir defteri: {tr.get('reason') or 'yok'}")
        else:
            yas = time.time() - float(tr.get("ts") or 0)
            if yas > float(ESIKLER["kotasyon_max_yas_sn"]):
                eksik.append(f"TR kotasyonu {yas:.0f} sn eski")
    if tarama_gerekli:
        yas = _tarama_yasi(tarama_yolu)
        if yas is None:
            eksik.append("tarama önbelleği yok")
        elif yas > float(ESIKLER["tarama_max_yas_sn"]):
            eksik.append(f"tarama {yas/3600:.1f} saat eski")
    return {"ok": not eksik, "eksik": eksik, "order_sent": False}


# --------------------------------------------------------------------------
# Kayıt: engellenen kararlar (takip için)
# --------------------------------------------------------------------------
def _kaydet(karar: dict[str, Any], *, path: Path | None = None) -> None:
    hedef = path or KAYIT_YOLU
    row = {
        "ts": time.time(),
        "tarih": time.strftime("%d.%m.%Y %H:%M:%S"),
        "karar": karar.get("karar"),
        "sembol": karar.get("sembol"),
        "neden": karar.get("neden"),
        "detay": karar.get("detay"),
    }
    try:
        hedef.parent.mkdir(parents=True, exist_ok=True)
        with hedef.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        if hedef.stat().st_size > 2_000_000:
            satirlar = hedef.read_text(encoding="utf-8",
                                       errors="replace").splitlines()[-2000:]
            hedef.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    except OSError:
        pass


def kayitlar(limit: int = 50, *, path: Path | None = None) -> list[dict[str, Any]]:
    hedef = path or KAYIT_YOLU
    try:
        satirlar = hedef.read_text(encoding="utf-8",
                                   errors="replace").splitlines()
    except OSError:
        return []
    out: list[dict[str, Any]] = []
    for line in satirlar[-max(1, int(limit)):]:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict):
            out.append(row)
    return out


def gunluk_ozet(*, path: Path | None = None) -> dict[str, Any]:
    """Bugün engellenen kararların sebep dağılımı (takip göstergesi)."""
    bugun = time.strftime("%d.%m.%Y")
    sayaç: dict[str, int] = {}
    toplam = 0
    for row in kayitlar(5000, path=path):
        if not str(row.get("tarih", "")).startswith(bugun):
            continue
        toplam += 1
        anahtar = str(row.get("karar") or "?")
        sayaç[anahtar] = sayaç.get(anahtar, 0) + 1
    return {"tarih": bugun, "toplam": toplam, "dagilim": sayaç}


def _erteleme_sayisi(symbol: str, *, path: Path | None = None) -> int:
    bitis = time.time() - float(ESIKLER["satis_erteleme_pencere_sn"])
    n = 0
    for row in kayitlar(500, path=path):
        if (str(row.get("sembol") or "").upper() != str(symbol).upper()
                or str(row.get("karar")) != "satis_ertelendi"):
            continue
        if float(row.get("ts") or 0) >= bitis:
            n += 1
    return n


# --------------------------------------------------------------------------
# ALIM KAPISI
# --------------------------------------------------------------------------
def alim_kapisi(symbol: str, *, edge_pct: float = 0.0, tutar_try: float = 0.0,
                tr: dict[str, Any] | None = None,
                adil: dict[str, Any] | None = None,
                hazir: dict[str, Any] | None = None,
                kayma: dict[str, Any] | None = None,
                tarama_gerekli: bool = True,
                kayit_yolu: Path | None = None,
                emir_yolu: Path | None = None) -> dict[str, Any]:
    """Yeni alım için tek karar noktası. `ok=False` ise emir GÖNDERİLMEZ."""
    sym = str(symbol).upper()
    if tr is None or adil is None or hazir is None:
        try:
            from ui import tr_book as _tb

            tr = tr if tr is not None else _tb.quote(sym)
        except Exception as exc:
            tr = tr if tr is not None else {"ok": False,
                                            "reason": f"{type(exc).__name__}"}
        adil = adil if adil is not None else adil_fiyat(sym)
        hazir = hazir if hazir is not None else veri_hazir(
            sym, tarama_gerekli=tarama_gerekli, tr=tr, adil=adil)
    detay: dict[str, Any] = {"sembol": sym, "order_sent": False}

    def _ret(neden: str) -> dict[str, Any]:
        sonuc = {"ok": False, "neden": neden, "karar": "alim_engellendi",
                 "detay": detay}
        _kaydet(sonuc, path=kayit_yolu)
        return sonuc

    if not hazir.get("ok"):
        return _ret("veri hazır değil: " + "; ".join(hazir.get("eksik") or []))
    if not tr.get("ok"):
        return _ret(f"TR kotasyonu yok: {tr.get('reason') or 'bilinmiyor'}")
    if not adil.get("ok"):
        return _ret(f"adil fiyat yok: {adil.get('reason') or 'bilinmiyor'}")

    mid = float(tr.get("mid") or 0)
    ask = float(tr.get("ask") or mid)
    fair = float(adil.get("fiyat") or 0)
    if mid <= 0 or ask <= 0 or fair <= 0:
        return _ret("geçersiz fiyat (TR/adil)")
    prim_pct = (mid / fair - 1.0) * 100.0
    spread_bps = float(tr.get("spread_bps") or 0.0)
    spread_pct = spread_bps / 100.0
    derinlik = 0.0
    try:
        derinlik = sum(float(p) * float(v) for p, v in (tr.get("bids") or []))
    except (TypeError, ValueError):
        derinlik = 0.0
    maliyet = maliyet_pct(sym, kayma=kayma, path=emir_yolu)
    net_edge = float(edge_pct) - float(maliyet["toplam_pct"]) if edge_pct > 0 else None
    detay.update({
        "mid": mid, "ask": ask, "adil": fair, "prim_pct": round(prim_pct, 4),
        "spread_bps": round(spread_bps, 2), "spread_pct": round(spread_pct, 4),
        "derinlik_try": round(derinlik, 2), "tutar_try": round(tutar_try, 2),
        "edge_pct": round(float(edge_pct), 4), "net_edge_pct": (
            round(net_edge, 4) if net_edge is not None else None),
        "maliyet": maliyet,
    })

    if prim_pct > float(ESIKLER["tr_prim_max_pct"]):
        return _ret(f"TR primi %{prim_pct:+.2f} > %{ESIKLER['tr_prim_max_pct']:.2f}")
    if spread_pct > float(ESIKLER["makas_mutlak_max_pct"]):
        return _ret(f"makas {spread_bps:.1f}bp > "
                    f"{ESIKLER['makas_mutlak_max_pct']*100:.0f}bp")
    if edge_pct > 0 and spread_pct > float(ESIKLER["makas_edge_orani_max"]) * edge_pct:
        return _ret(f"makas edge'in %{spread_pct/max(edge_pct,1e-9)*100:.0f}'i "
                    f"(sınır %{ESIKLER['makas_edge_orani_max']*100:.0f})")
    if tutar_try > 0 and derinlik > 0:
        oran = float(tutar_try) / derinlik
        detay["derinlik_orani"] = round(oran, 6)
        if oran > float(ESIKLER["derinlik_katilim_max"]):
            return _ret(f"derinlik yetersiz: emir ilk 5 seviyenin "
                        f"%{oran*100:.1f}'i (sınır %"
                        f"{ESIKLER['derinlik_katilim_max']*100:.0f})")
    if net_edge is not None and net_edge < float(ESIKLER["net_edge_min_pct"]):
        return _ret(f"net beklenti %{net_edge:+.3f} < %"
                    f"{ESIKLER['net_edge_min_pct']:.2f} (komisyon+kayma+marj)")
    return {"ok": True, "neden": "piyasa koruması geçti", "karar": "alim_uygun",
            "detay": detay}


# --------------------------------------------------------------------------
# SATIŞ KAPISI (yalnızca isteğe bağlı satış; koruyucu çıkışlar muaf)
# --------------------------------------------------------------------------
def satis_kapisi(symbol: str, *, sebep: str, giris: float | None = None,
                 tr: dict[str, Any] | None = None,
                 adil: dict[str, Any] | None = None,
                 kayit_yolu: Path | None = None) -> dict[str, Any]:
    """İsteğe bağlı satışta geçici TR iskontosuna satmayı engeller."""
    sym = str(symbol).upper()
    if sebep != "düşüş_öngörüsü":
        return {"ok": True, "neden": "koruyucu çıkış — piyasa kapısı muaf",
                "karar": "satis_muaf", "detay": {"sembol": sym}}
    if tr is None:
        try:
            from ui import tr_book as _tb

            tr = _tb.quote(sym)
        except Exception as exc:
            tr = {"ok": False, "reason": f"{type(exc).__name__}"}
    adil = adil if adil is not None else adil_fiyat(sym)
    bid = float(tr.get("bid") or 0) if tr.get("ok") else 0.0
    fair = float(adil.get("fiyat") or 0) if adil.get("ok") else 0.0
    detay = {"sembol": sym, "bid": bid or None, "adil": fair or None}
    if bid <= 0 or fair <= 0:
        # Ölçüm yoksa sermayeyi kilitleme: satış serbest, gerekçe kayıtlı.
        return {"ok": True, "neden": "iskonto ölçülemedi — satış serbest",
                "karar": "satis_olcumsuz", "detay": detay}
    iskonto = (bid / fair - 1.0) * 100.0
    detay["iskonto_pct"] = round(iskonto, 4)
    if iskonto >= -float(ESIKLER["satis_iskonto_max_pct"]):
        return {"ok": True, "neden": "iskonto normal", "karar": "satis_uygun",
                "detay": detay}
    # Derin zararda bekletmek sermayeyi daha çok eritir: zarar koruması öncelikli.
    if giris and float(giris) > 0 and bid <= float(giris) * (1.0 - 0.015):
        detay["zarar_pct"] = round((bid / float(giris) - 1.0) * 100.0, 3)
        return {"ok": True, "neden": "zarar koruması öncelikli", "karar":
                "satis_zarar_korumasi", "detay": detay}
    if _erteleme_sayisi(sym, path=kayit_yolu) >= int(ESIKLER["satis_erteleme_max"]):
        return {"ok": True, "neden": "erteleme sınırı — sermaye kilitlenmesin",
                "karar": "satis_erteleme_siniri", "detay": detay}
    sonuc = {"ok": False, "neden": f"TR iskontosu %{iskonto:.2f} < -%"
             f"{ESIKLER['satis_iskonto_max_pct']:.2f} — satış ertelendi",
             "karar": "satis_ertelendi", "detay": detay}
    _kaydet(sonuc, path=kayit_yolu)
    return sonuc


# --------------------------------------------------------------------------
# Görünüm (sayfa) için tek özet — salt okunur
# --------------------------------------------------------------------------
def durum(semboller: Iterable[str] | None = None, *,
          kayit_yolu: Path | None = None) -> dict[str, Any]:
    from ui import kullanici_emir as _ke

    pozisyonlar = {}
    try:
        pozisyonlar = _ke.real_positions() or {}
    except Exception:
        pozisyonlar = {}
    if semboller is None:
        semboller = list(pozisyonlar.keys())[:6] + ["BTC_TRY"]
    liste = list(dict.fromkeys(str(s).upper() for s in semboller))[:8]
    adiller = adil_fiyatlar(liste) if liste else {}
    satirlar: list[dict[str, Any]] = []
    try:
        from ui import tr_book as _tb

        quotes = {s: _tb.quote(s) for s in liste}
    except Exception:
        quotes = {s: {"ok": False, "reason": "tr_book yok"} for s in liste}
    for s in liste:
        q = quotes.get(s) or {"ok": False}
        a = adiller.get(s) or {"ok": False}
        pos = pozisyonlar.get(s) or {}
        bid = float(q.get("bid") or 0) if q.get("ok") else 0.0
        mid = float(q.get("mid") or 0) if q.get("ok") else 0.0
        fair = float(a.get("fiyat") or 0) if a.get("ok") else 0.0
        prim = ((mid / fair - 1.0) * 100.0) if (mid and fair) else None
        giris = float(pos.get("entry") or 0) or None
        pl = ((bid / giris - 1.0) * 100.0) if (bid and giris) else None
        spread = float(q.get("spread_bps") or 0) if q.get("ok") else None
        verdict = "VERİ YOK"
        if q.get("ok") and a.get("ok"):
            verdict = "ALIM UYGUN"
            if prim is not None and prim > float(ESIKLER["tr_prim_max_pct"]):
                verdict = "ALIM YOK (prim)"
            elif spread is not None and spread / 100.0 > float(
                    ESIKLER["makas_mutlak_max_pct"]):
                verdict = "ALIM YOK (makas)"
        satirlar.append({
            "sembol": s, "bid": bid or None, "mid": mid or None,
            "adil": fair or None, "prim_pct": (round(prim, 3) if prim is not None else None),
            "spread_bps": (round(spread, 1) if spread is not None else None),
            "giris": giris, "pl_pct": (round(pl, 2) if pl is not None else None),
            "verdict": verdict,
        })
    return {
        "ok": True, "order_sent": False, "verdict": "NO-GO",
        "live_allowed": False, "esikler": dict(ESIKLER),
        "maliyet": maliyet_pct(), "kayma": olculen_kayma(),
        "tarama_yas_sn": _tarama_yasi(), "semboller": satirlar,
        "engeller": kayitlar(20, path=kayit_yolu),
        "bugun": gunluk_ozet(path=kayit_yolu),
    }
