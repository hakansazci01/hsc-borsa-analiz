"""P0-15 — BIST/TR emir kuralları: **TEK doğrulama noktası**.

Emir borsaya gitmeden burada doğrulanır; emir yolunda ikinci kopya kontrol
YOK (``ui/order_gateway.guard_order`` adım 11 yalnız buradan çağırır).

Kuralların KAYNAĞI (uydurma sabit yok):

* **lot adımı / minimum adet / fiyat adımı / asgari tutar** — borsa sembol
  metadata'sı: Binance TR ``/open/v1/common/symbols`` yanıtındaki
  ``filters[]`` (``LOT_SIZE.stepSize``/``LOT_SIZE.minQty``,
  ``PRICE_FILTER.tickSize``, ``NOTIONAL.minNotional``). Okuma noktası:
  ``ui/tr_scalper._filters()`` (satır 151-170) ve ``order_gateway._filter_value``.
  BIST pay senedi tarafında karşılığı ``symbol_info``/``exchangeInfo``
  alanlarıdır (``marketLot``/``tickSize``/``priceBand``); sağlanmazsa
  ``metadata_yok`` → FAIL-CLOSED.
* **fiyat bandı** — venue bandı (``PRICE_FILTER.lowerPrice``/``upperPrice``
  veya yüzde bandı alanı) varsa o; yoksa referans fiyat ± config
  ``price_collar_pct`` (``guard_order`` adım 6 ile AYNI kaynak, ikinci sabit
  üretilmez). Bant verisi hiç yoksa ve ``strict`` modda istek gelirse
  ``metadata_yok``.
* **devre kesici** — borsa/oturum durdurma bilgisi (kill-switch/HALT/seans;
  ``guard_order`` adım 3 + adım 10). Okunamıyorsa ve ``strict`` ise
  ``metadata_yok`` (fail-closed), aksi halde ``notes``ta "bilinmiyor" yazar.
* **T+2** — takas süresidir, SATIŞ YASAĞI DEĞİLDİR: SPK/Borsa İstanbul
  düzeninde pay aynı gün satılabilir, nakit/pay takası T+2'de tamamlanır.
  Bu yüzden varsayılan davranış **blok yok**; yalnızca metadata'da
  ``t_plus_2.satis_bloke`` açıkça True ise (ör. açığa satış yasağı)
  ``t_plus_2_bloke`` döner. Aksi halde takas bilgisi yalnız ETİKET olarak
  raporlanır. (Varsayım: 2026 SPK/BIST takas düzeni; yanlış blok koymamak
  için negatif kanıt yoksa blok uygulanmaz.)

Muafiyet: **risk azaltan emirler** (SELL ile pozisyon kapatma/azaltma) ve
**iptal** bant/devre kesici/T+2 kontrollerinden muaftır — panik çıkış
kilitlenmesin. Lot/tick/adet formatı muaftan bağımsız uygulanır (borsa aksi
halde emri reddeder, format hatası sessizce ağa çıkmasın).
"""

from __future__ import annotations

from decimal import ROUND_DOWN, Decimal, InvalidOperation
from typing import Any, Mapping

#: Kanonik ret kodları (tek liste).
REASON_CODES: tuple[str, ...] = (
    "fiyat_bandi_disi",
    "lot_adedi_gecersiz",
    "fiyat_adimi_gecersiz",
    "devre_kesici_aktif",
    "t_plus_2_bloke",
    "metadata_yok",
    "asgari_tutar_alti",
    "gecerli",
)

#: Kanonik kod → emir yolunun mevcut (legacy) kod eşlemesi.
#: Yeni kodlar denetim kaydında ``kural`` alanıyla ayrıca görünür.
KOD_ESLEME: dict[str, str] = {
    "metadata_yok": "filters_missing",
    "lot_adedi_gecersiz": "qty_limit",
    "fiyat_adimi_gecersiz": "invalid_number",
    "asgari_tutar_alti": "notional_limit",
    "fiyat_bandi_disi": "price_collar",
    "devre_kesici_aktif": "halted",
    "t_plus_2_bloke": "t_plus_2_bloke",
    "gecerli": "gateway_ok",
}


def _num(value: Any) -> float | None:
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if f != f or f in (float("inf"), float("-inf")):
        return None
    return f


def adim_katlari_mi(value: float, step: float) -> bool:
    """Değer adımın tam katı mı? (Decimal; float bölme hatası tolere edilmez)"""
    try:
        v, s = Decimal(str(value)), Decimal(str(step))
        if s <= 0:
            return False
        kalan = v % s
        return abs(kalan) < Decimal("1e-12") or abs(s - kalan) < Decimal("1e-12")
    except (InvalidOperation, ValueError):
        return False


def _karar(kod: str, *, eksik: list[str] | None = None,
           notes: Mapping[str, Any] | None = None) -> dict[str, Any]:
    return {
        "ok": kod == "gecerli",
        "reason_code": kod,
        "legacy_code": KOD_ESLEME.get(kod, kod),
        "eksik": list(eksik or []),
        "notes": dict(notes or {}),
        "muaf": False,
    }


def validate(order: Mapping[str, Any], symbol_meta: Mapping[str, Any] | None,
             *, strict: bool = False) -> dict[str, Any]:
    """Emri borsaya gitmeden doğrula (tek kural motoru).

    Args:
        order: ``symbol, side, qty, price`` (+ ``kapatma``/``iptal`` işaretleri).
        symbol_meta: ``step, min_qty, tick, min_notional``; opsiyonel
            ``band_min, band_max`` / ``band_pct, reference_price``,
            ``circuit_breaker`` (True/False/None), ``t_plus_2 {"satis_bloke"}``.
        strict: kural verisi eksikse ``metadata_yok`` (fail-closed).

    Returns:
        ``ok, reason_code, legacy_code, eksik, notes, muaf``
    """
    if not isinstance(order, Mapping) or not order:
        return _karar("metadata_yok", eksik=["order"])
    side = str(order.get("side") or "").upper()
    iptal = bool(order.get("iptal"))
    azaltan = bool(order.get("kapatma")) or side in ("SELL", "SAT", "2", "1")

    # Muaf: iptal — emir gönderilmez, kural gerekmez.
    if iptal:
        sonuc = _karar("gecerli", notes={"muafiyet": "iptal"})
        sonuc["muaf"] = True
        return sonuc

    if not isinstance(symbol_meta, Mapping) or not symbol_meta:
        return _karar("metadata_yok", eksik=["symbol_meta"])

    eksik: list[str] = []
    step = _num(symbol_meta.get("step"))
    min_qty = _num(symbol_meta.get("min_qty"))
    if step is None or step <= 0:
        eksik.append("step")
    if min_qty is None or min_qty < 0:
        eksik.append("min_qty")

    qty = _num(order.get("qty"))
    price = _num(order.get("price"))
    if qty is None or qty <= 0:
        eksik.append("qty")
    tick = _num(symbol_meta.get("tick"))
    if price is not None and (tick is None or tick <= 0):
        eksik.append("tick")
    if eksik:
        return _karar("metadata_yok", eksik=eksik)

    notes: dict[str, Any] = {}

    # 1) Lot / adet adımı
    if qty is None or qty <= 0 or qty < float(min_qty) or not adim_katlari_mi(qty, step):
        return _karar("lot_adedi_gecersiz",
                      notes={"qty": qty, "min_qty": min_qty, "step": step})

    # 2) Fiyat adımı (tick)
    if price is not None and not adim_katlari_mi(price, tick):
        return _karar("fiyat_adimi_gecersiz", notes={"price": price, "tick": tick})

    # 3) Asgari tutar
    min_notional = _num(symbol_meta.get("min_notional"))
    notional = _num(order.get("notional"))
    if notional is None:
        ref = price if price is not None else _num(symbol_meta.get("reference_price"))
        notional = (qty * ref) if (ref is not None and qty is not None) else None
    if min_notional is not None and notional is not None and notional < min_notional:
        return _karar("asgari_tutar_alti",
                      notes={"notional": notional, "min_notional": min_notional})

    # 4) Fiyat bandı — muaf: risk azaltan (SELL/kapatma) emir.
    band_min = _num(symbol_meta.get("band_min"))
    band_max = _num(symbol_meta.get("band_max"))
    if band_min is None or band_max is None:
        pct = _num(symbol_meta.get("band_pct"))
        ref = _num(symbol_meta.get("reference_price"))
        if pct is not None and ref is not None and ref > 0:
            band_min, band_max = ref * (1 - pct / 100.0), ref * (1 + pct / 100.0)
            notes["band_kaynagi"] = "reference_price*band_pct"
        else:
            notes["band_kaynagi"] = "yok"
    else:
        notes["band_kaynagi"] = str(symbol_meta.get("band_source") or "venue")
    if azaltan:
        notes["muafiyet"] = "azaltan_emir"
    elif band_min is not None and band_max is not None and price is not None:
        if price < band_min or price > band_max:
            return _karar("fiyat_bandi_disi",
                          notes={"price": price, "band_min": band_min,
                                 "band_max": band_max,
                                 "band_kaynagi": notes["band_kaynagi"]})
    elif strict and price is not None:
        return _karar("metadata_yok", eksik=["band"])

    # 5) Devre kesici
    devre = symbol_meta.get("circuit_breaker")
    notes["devre_kesici"] = ("bilinmiyor" if devre is None
                             else ("aktif" if devre else "kapali"))
    if not azaltan:
        if devre is True:
            return _karar("devre_kesici_aktif", notes=notes)
        if devre is None and strict:
            return _karar("metadata_yok", eksik=["circuit_breaker"], notes=notes)

    # 6) T+2 — takas bilgisi; yalnızca metadata AÇIKÇA blok diyorsa ret.
    tp2 = symbol_meta.get("t_plus_2")
    tp2 = tp2 if isinstance(tp2, Mapping) else {}
    notes["t_plus_2"] = str(tp2.get("etiket") or "T+2 takas (satış yasağı değil)")
    if tp2.get("satis_bloke") is True and not azaltan and not iptal:
        return _karar("t_plus_2_bloke", notes=notes)
    sonuc = _karar("gecerli", notes=notes)
    sonuc["muaf"] = bool(azaltan)
    return sonuc


def legacy_code(kod: str) -> str:
    """Emir yolunun mevcut ret koduna çevir (denetim ``kural`` alanı korunur)."""
    return KOD_ESLEME.get(str(kod), str(kod))


def _kucult(value: float, step: Decimal) -> Decimal:
    v = Decimal(str(value))
    return (v / step).to_integral_value(rounding=ROUND_DOWN) * step


def yuvarla(qty: Any, price: Any, symbol_meta: Mapping[str, Any] | None) -> dict[str, Any]:
    """B.4 — Miktarı adet adımına, fiyatı fiyat adımına AŞAĞI yuvarla.

    Metadata yoksa ``metadata_yok`` (mevcut davranış). Yuvarlanmış miktar
    ``min_qty`` altındaysa ``lot_adedi_gecersiz``; fiyat adımı yok/geçersizse
    ``fiyat_adimi_gecersiz``. Ret kararında emir gönderilmez.
    """
    if not isinstance(symbol_meta, Mapping) or not symbol_meta:
        return _karar("metadata_yok", eksik=["symbol_meta"])
    step = _num(symbol_meta.get("step"))
    min_qty = _num(symbol_meta.get("min_qty"))
    tick = _num(symbol_meta.get("tick"))
    if step is None or step <= 0 or min_qty is None or min_qty < 0:
        return _karar("metadata_yok", eksik=["step/min_qty"])
    q = _num(qty)
    if q is None or q <= 0:
        return _karar("lot_adedi_gecersiz", notes={"qty": qty, "step": step})
    yq = _kucult(q, Decimal(str(step)))
    if yq <= 0 or float(yq) < float(min_qty):
        return _karar("lot_adedi_gecersiz",
                      notes={"qty": qty, "yuvarlanmis": float(yq),
                             "min_qty": min_qty, "step": step})
    sonuc: dict[str, Any] = {"qty": float(yq)}
    if price is not None:
        if tick is None or tick <= 0:
            return _karar("fiyat_adimi_gecersiz", notes={"tick": tick})
        p = _num(price)
        if p is None or p <= 0:
            return _karar("fiyat_adimi_gecersiz", notes={"price": price, "tick": tick})
        yp = _kucult(p, Decimal(str(tick)))
        if yp <= 0:
            return _karar("fiyat_adimi_gecersiz", notes={"price": price, "tick": tick})
        sonuc["price"] = float(yp)
    out = _karar("gecerli", notes=sonuc)
    out.update(sonuc)
    return out


def kural_tablosu() -> list[dict[str, str]]:
    """Panel için sembol kuralı özeti (tanım; borsa değeri değil)."""
    return [
        {"Kural": "Min adet", "Davranış": "qty < min_qty → lot_adedi_gecersiz (ret)"},
        {"Kural": "Adet adımı", "Davranış": "qty, step'in tam katı değilse ret; yuvarla() aşağı yuvarlar"},
        {"Kural": "Fiyat adımı", "Davranış": "price, tick'in tam katı değilse fiyat_adimi_gecersiz"},
        {"Kural": "Yuvarlama", "Davranış": "yuvarla(): miktar/fiyat aşağı yuvarlanır; min altı kalırsa ret"},
        {"Kural": "Meta yok", "Davranış": "symbol_meta yok/eksik → metadata_yok (fail-closed, mevcut davranış)"},
    ]
