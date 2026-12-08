"""P0-19 — SİNYAL SÖZLEŞMESİ: zincirin iki ucunda TEK tipli yapı.

Zincir: ``borsa_bot/signals.py`` → ``borsa_bot/portfolio.py`` →
``borsa_bot/risk.py`` → borsa emir yükü (``borsa_bot/exchanges/binance_tr.py``,
``ui/order_gateway.py``). Her adım bu modüldeki ``Sinyal`` nesnesini alır ve
``dogrula()`` ile doğrular; sözleşmeye uymayan sinyal **emre dönüşmeden**
``sozlesme_ihlali`` + alan adıyla reddedilir.

Alanlar ve GERÇEK tipleri/birimleri::

    schema     : str   = "hsc.signal/1"   — bilinmeyen sürüm fail-closed
    symbol     : str   = "BTC_TRY"        — TR çifti (quote TRY), normalize edilir
    side       : Side  = BUY | SELL       — borsaya 0 | 1 olarak çevrilir
    qty        : float = adet (base asset) — > 0, en fazla 8 ondalık
    price      : float | None = TL (quote) — >0, en fazla 8 ondalık; None = piyasa
    strategy   : str   = üreten strateji (1..64 karakter)
    ts         : float = epoch SANİYE     — > 0
    reason     : str   = kısa gerekçe (0..200 karakter)
    confidence : float | None = 0..1 güven; bilinmiyorsa None (uydurulmaz)
    meta       : dict  = ek bilgi (JSON'a yazılabilir olmalı)

Eski sözlük çağıranları ``sozlesmeye()`` ile tek noktadan uyarlanır; eksik
zorunlu alan **varsayılanla doldurulmaz**, reddedilir.
"""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field, fields, replace
from enum import Enum
from typing import Any, Mapping

SCHEMA = "hsc.signal/1"
DESTEKLENEN_SEMALAR: tuple[str, ...] = (SCHEMA,)

#: Sözleşme alanları — koruma testi bu listeyi sabitler (alan kaldırılırsa kırılır).
ALANLAR: tuple[str, ...] = (
    "symbol", "side", "qty", "strategy", "ts", "price", "reason",
    "confidence", "meta", "schema",
)

REASON_CODES: tuple[str, ...] = (
    "sozlesme_ihlali",
    "bilinmeyen_sema",
    "notr_sinyal",
    "gecerli",
)

MAKS_ONDA = 8          # fiyat ve adet için tek ondalık sınırı (tek yer)
MAKS_STRATEJI = 64
MAKS_GEREKCE = 200

#: Eski sözlük anahtarları → sözleşme alanı (tek uyarlama tablosu).
_ALIAS: dict[str, str] = {
    "schema": "schema", "surum": "schema", "version": "schema",
    "symbol": "symbol", "sembol": "symbol",
    "side": "side", "taraf": "side", "yon": "side",
    "qty": "qty", "quantity": "qty", "adet": "qty", "miktar": "qty",
    "price": "price", "fiyat": "price",
    "strategy": "strategy", "strateji": "strategy", "kaynak": "strategy",
    "ts": "ts", "zaman": "ts", "at": "ts", "timestamp": "ts",
    "reason": "reason", "neden": "reason", "gerekce": "reason",
    "confidence": "confidence", "guven": "confidence",
    "meta": "meta", "ek": "meta",
}


class SozlesmeIhlali(Exception):
    """Sözleşmeye uymayan sinyal — emir ÜRETİLMEDİ."""

    def __init__(self, alan: str, mesaj: str, *, kod: str = "sozlesme_ihlali"):
        super().__init__(f"{kod}:{alan}:{mesaj}")
        self.kod = kod
        self.alan = alan
        self.mesaj = mesaj

    def as_dict(self) -> dict[str, Any]:
        return {"ok": False, "reason_code": self.kod, "alan": self.alan,
                "mesaj": self.mesaj}


class Side(str, Enum):
    """Emir yönü — tek enum. Borsaya ``0`` (alış) / ``1`` (satış) gider."""

    BUY = "BUY"
    SELL = "SELL"

    @property
    def kod(self) -> int:
        return 0 if self is Side.BUY else 1

    @classmethod
    def coz(cls, deger: Any) -> "Side":
        """Metin/sayı kabul et; ``bool`` ve tanınmayan değer RED."""
        if isinstance(deger, cls):
            return deger
        if isinstance(deger, bool) or deger is None:
            raise SozlesmeIhlali("side", "bool/None kabul edilmez")
        if isinstance(deger, str):
            metin = deger.strip().upper()
            if metin in ("BUY", "AL", "0"):
                return cls.BUY
            if metin in ("SELL", "SAT", "1"):
                return cls.SELL
            raise SozlesmeIhlali("side", f"gecersiz_side:{deger!r}")
        if isinstance(deger, int):
            if deger == 0:
                return cls.BUY
            if deger == 1:
                return cls.SELL
            raise SozlesmeIhlali("side", f"gecersiz_side:{deger!r}")
        raise SozlesmeIhlali("side", f"tip_gecersiz:{type(deger).__name__}")


@dataclass(frozen=True)
class Sinyal:
    """Zincirin taşıdığı tek tipli sinyal — alanlar ``ALANLAR`` ile sabittir."""

    symbol: str
    side: Side
    qty: float
    strategy: str
    ts: float
    price: float | None = None
    reason: str = ""
    confidence: float | None = None
    meta: dict[str, Any] = field(default_factory=dict)
    schema: str = SCHEMA

    # ------------------------------------------------------------ dönüşümler
    def sozluge(self) -> dict[str, Any]:
        """JSON'a yazılabilir kanonik sözlük (parola/sır yok)."""
        return {
            "schema": self.schema, "symbol": self.symbol,
            "side": self.side.value, "qty": self.qty, "price": self.price,
            "strategy": self.strategy, "ts": self.ts, "reason": self.reason,
            "confidence": self.confidence, "meta": dict(self.meta),
        }

    def emir_niyetine(self, *, tip: int | None = None) -> dict[str, Any]:
        """Borsa emir yükü — sözleşmeden ÜRETİLEN tek format.

        Binance TR yükü: ``symbol``, ``side`` 0|1, ``type`` (1 limit / 2 market),
        ``quantity``/``price`` ondalık string. Önce doğrular: bozuk sinyalden
        yük üretilmez.
        """
        sinyal = dogrula_ve_al(self)
        return emir_yuku(sinyal, tip=tip)


# ---------------------------------------------------------------- yardımcılar
def _sayi(deger: Any, alan: str) -> float:
    """Sonlu sayı; ``bool`` ve sayısal olmayan string RED (sessiz çeviri YOK)."""
    if isinstance(deger, bool) or deger is None:
        raise SozlesmeIhlali(alan, f"tip_gecersiz:{type(deger).__name__}")
    if isinstance(deger, str):
        raise SozlesmeIhlali(alan, "str_kabul_edilmez (sayı olmalı)")
    try:
        sayi = float(deger)
    except (TypeError, ValueError) as exc:
        raise SozlesmeIhlali(alan, f"tip_gecersiz:{type(deger).__name__}") from exc
    if not math.isfinite(sayi):
        raise SozlesmeIhlali(alan, "sonlu_degil")
    return sayi


def _ondalik(sayi: float, alan: str) -> float:
    """Tek ondalık kuralı: en fazla ``MAKS_ONDA`` hane; fazlası sessizce KIRPILMAZ."""
    yuvarlak = round(sayi, MAKS_ONDA)
    if abs(yuvarlak - sayi) > 1e-12:
        raise SozlesmeIhlali(alan, f"ondalik_hassasiyeti_asildi (>{MAKS_ONDA})")
    return yuvarlak


def sembol_normalize(symbol: Any) -> str:
    """``btc-try`` / ``btc/try`` / `` BTC_TRY `` → ``BTC_TRY``; başka çift RED."""
    if not isinstance(symbol, str) or not symbol.strip():
        raise SozlesmeIhlali("symbol", f"tip_gecersiz:{type(symbol).__name__}")
    metin = symbol.strip().upper().replace("-", "_").replace("/", "_")
    # Boşluk da ayırıcıdır: "btc try" → BTC_TRY (bitişik yazım reddedilir).
    metin = "_".join(parca for parca in metin.split() if parca)
    if not metin.endswith("_TRY"):
        raise SozlesmeIhlali("symbol", f"tr_cifti_degil:{metin}")
    kok = metin[:-4]
    if not kok or not all(ch.isalnum() and ch.isascii() for ch in kok) or "_" in kok:
        raise SozlesmeIhlali("symbol", f"gecersiz_symbol:{metin}")
    return metin


def dogrula(sinyal: Any, *, mevcut_qty: float | None = None) -> dict[str, Any]:
    """Sinyali doğrula. Dönüş: ``ok, reason_code, alan, mesaj`` (istisna YOK)."""
    try:
        temiz = dogrula_ve_al(sinyal, mevcut_qty=mevcut_qty)
    except SozlesmeIhlali as exc:
        return {**exc.as_dict(), "sinyal": None}
    return {"ok": True, "reason_code": "gecerli", "alan": "", "mesaj": "",
            "sinyal": temiz}


def dogrula_ve_al(sinyal: Any, *, mevcut_qty: float | None = None) -> "Sinyal":
    """Doğrula ve normalize edilmiş ``Sinyal`` döndür; hatalıysa istisna at."""
    if isinstance(sinyal, Mapping):
        sinyal = sozlesmeye(sinyal)
    if not isinstance(sinyal, Sinyal):
        raise SozlesmeIhlali("sinyal", f"tip_gecersiz:{type(sinyal).__name__}")

    if sinyal.schema not in DESTEKLENEN_SEMALAR:
        raise SozlesmeIhlali("schema", f"bilinmeyen_sema:{sinyal.schema!r}",
                             kod="bilinmeyen_sema")
    symbol = sembol_normalize(sinyal.symbol)
    side = Side.coz(sinyal.side)
    qty = _ondalik(_sayi(sinyal.qty, "qty"), "qty")
    if qty <= 0:
        raise SozlesmeIhlali("qty", f"pozitif_degil:{qty}")
    if mevcut_qty is not None:
        elde = _sayi(mevcut_qty, "mevcut_qty")
        if qty > elde + 1e-9:
            raise SozlesmeIhlali("qty", f"pozisyonu_asiyor:{qty}>{elde}")
    price = None
    if sinyal.price is not None:
        price = _ondalik(_sayi(sinyal.price, "price"), "price")
        if price <= 0:
            raise SozlesmeIhlali("price", f"pozitif_degil:{price}")
    if not isinstance(sinyal.strategy, str) or not sinyal.strategy.strip():
        raise SozlesmeIhlali("strategy", "bos_veya_tip_gecersiz")
    strategy = sinyal.strategy.strip()
    if len(strategy) > MAKS_STRATEJI:
        raise SozlesmeIhlali("strategy", f"cok_uzun:{len(strategy)}")
    ts = _sayi(sinyal.ts, "ts")
    if ts <= 0:
        raise SozlesmeIhlali("ts", f"epoch_degil:{ts}")
    if not isinstance(sinyal.reason, str):
        raise SozlesmeIhlali("reason", f"tip_gecersiz:{type(sinyal.reason).__name__}")
    if len(sinyal.reason) > MAKS_GEREKCE:
        raise SozlesmeIhlali("reason", f"cok_uzun:{len(sinyal.reason)}")
    confidence = None
    if sinyal.confidence is not None:
        confidence = _sayi(sinyal.confidence, "confidence")
        if not 0.0 <= confidence <= 1.0:
            raise SozlesmeIhlali("confidence", f"aralik_disi:{confidence}")
    if not isinstance(sinyal.meta, dict):
        raise SozlesmeIhlali("meta", f"tip_gecersiz:{type(sinyal.meta).__name__}")
    try:
        json.dumps(sinyal.meta, ensure_ascii=False, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise SozlesmeIhlali("meta", "json_yazilamaz") from exc

    return replace(sinyal, symbol=symbol, side=side, qty=qty, price=price,
                   strategy=strategy, confidence=confidence,
                   meta=dict(sinyal.meta))


def sozlesmeye(veri: Any, *, kaynak: str = "") -> "Sinyal":
    """Eski sözlük → ``Sinyal`` (TEK uyarlama noktası).

    Eksik zorunlu alan varsayılanla DOLDURULMAZ → ``SozlesmeIhlali``.
    Tanınmayan anahtarlar yok sayılır (eski sözlükler ekstra alan taşıyabilir).
    """
    if isinstance(veri, Sinyal):
        return dogrula_ve_al(veri)
    if not isinstance(veri, Mapping):
        raise SozlesmeIhlali("sinyal", f"tip_gecersiz:{type(veri).__name__}")
    toplanan: dict[str, Any] = {}
    for anahtar, deger in veri.items():
        hedef = _ALIAS.get(str(anahtar).strip().lower())
        if hedef is None:
            continue
        if hedef in toplanan and toplanan[hedef] != deger:
            raise SozlesmeIhlali(hedef, f"celiskili_alan:{anahtar}")
        toplanan[hedef] = deger
    eksik = [ad for ad in ("symbol", "side", "qty", "strategy", "ts")
             if ad not in toplanan]
    if eksik:
        raise SozlesmeIhlali(eksik[0], f"zorunlu_alan_eksik:{','.join(eksik)}")
    aday = Sinyal(
        symbol=toplanan["symbol"], side=Side.coz(toplanan["side"]),
        qty=toplanan["qty"], strategy=toplanan["strategy"], ts=toplanan["ts"],
        price=toplanan.get("price"), reason=toplanan.get("reason") or "",
        confidence=toplanan.get("confidence"), meta=toplanan.get("meta") or {},
        schema=toplanan.get("schema") or SCHEMA,
    )
    if kaynak:
        aday = replace(aday, meta={**aday.meta, "kaynak": str(kaynak)})
    return dogrula_ve_al(aday)


def _ondalik_metin(deger: float) -> str:
    """Borsa ondalık string'i (bilimsel gösterim YOK, tek yer)."""
    return f"{float(deger):.8f}".rstrip("0").rstrip(".")


def emir_yuku(sinyal: "Sinyal", *, tip: int | None = None) -> dict[str, Any]:
    """Sözleşmeden borsa yükü üret (Binance TR / gateway şeması)."""
    sinyal = dogrula_ve_al(sinyal)
    emir_tipi = tip if tip is not None else (1 if sinyal.price is not None else 2)
    yuk: dict[str, Any] = {
        "symbol": sinyal.symbol,
        "side": sinyal.side.kod,
        "type": int(emir_tipi),
        "quantity": _ondalik_metin(sinyal.qty),
    }
    if sinyal.price is not None:
        yuk["price"] = _ondalik_metin(sinyal.price)
    return yuk


def alanlar() -> tuple[str, ...]:
    """Dataclass alanları (koruma testi) — ``ALANLAR`` ile aynı olmalı."""
    return tuple(f.name for f in fields(Sinyal))


def status() -> dict[str, Any]:
    """Sözleşme sürümü + alan tablosu (panel/denetim; sır içermez)."""
    return {"schema": SCHEMA, "desteklenen": list(DESTEKLENEN_SEMALAR),
            "alanlar": list(alanlar()), "maks_ondalik": MAKS_ONDA,
            "side": [s.value for s in Side], "reason_codes": list(REASON_CODES)}
