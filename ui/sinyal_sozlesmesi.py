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

Veri tazeliği ``ts`` alanından türetilir (ayrı alan uydurulmadı):
``max_yas_sec`` verilmezse ``MAKS_YAS_SEC`` uygulanır; ``ts`` gelecekte ise
``GELECEK_TOLERANS_SEC`` üstü sapma da ``veri_bayat``tır.

Ret kodları (sabit, sıralı) — her alanın kendi kodu vardır::

    gecerli, sozlesme_ihlali, bilinmeyen_sema, notr_sinyal, veri_bayat,
    sembol_gecersiz, taraf_gecersiz, miktar_gecersiz, fiyat_gecersiz,
    strateji_gecersiz, zaman_gecersiz, gerekce_gecersiz, guven_gecersiz,
    meta_gecersiz
"""

from __future__ import annotations

import json
import logging
import math
import time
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
    "gecerli",
    "sozlesme_ihlali",
    "bilinmeyen_sema",
    "notr_sinyal",
    "veri_bayat",
    "sembol_gecersiz",
    "taraf_gecersiz",
    "miktar_gecersiz",
    "fiyat_gecersiz",
    "strateji_gecersiz",
    "zaman_gecersiz",
    "gerekce_gecersiz",
    "guven_gecersiz",
    "meta_gecersiz",
)

#: Alan → kanonik ret kodu (tek tablo; ``SozlesmeIhlali`` varsayılanı buradan).
ALAN_KODU: dict[str, str] = {
    "schema": "bilinmeyen_sema",
    "symbol": "sembol_gecersiz",
    "side": "taraf_gecersiz",
    "qty": "miktar_gecersiz",
    "price": "fiyat_gecersiz",
    "strategy": "strateji_gecersiz",
    "ts": "zaman_gecersiz",
    "reason": "gerekce_gecersiz",
    "confidence": "guven_gecersiz",
    "meta": "meta_gecersiz",
    "sinyal": "sozlesme_ihlali",
}

MAKS_ONDA = 8          # fiyat ve adet için tek ondalık sınırı (tek yer)
MAKS_STRATEJI = 64
MAKS_GEREKCE = 200
#: Veri tazeliği: sinyalin yaşı (sn) bu sınırı aşarsa ``veri_bayat``.
MAKS_YAS_SEC = 120.0
#: Saat sapması toleransı: ``ts`` bu kadar gelecekte olabilir (NTP sapması).
GELECEK_TOLERANS_SEC = 30.0
#: P0-20 — tazelik sınırının config anahtarı (``config.yaml``, üst seviye).
SINYAL_YAS_ANAHTARI = "signal_max_age_sec"


def tazelik_ayari(cfg: Any = None) -> dict[str, Any]:
    """Tazelik sınırını config'ten oku.

    ``ok=True`` → ``deger`` kullanılır. Anahtar yoksa varsayılan 120 sn.
    Okunamayan/geçersiz değer **fail-closed**: ``deger=0.0`` → tüm sinyaller
    bayat sayılır, yani BUY durur.
    """
    try:
        if cfg is None:
            from borsa_bot.config import Config

            cfg = Config()
        ham = cfg.get(SINYAL_YAS_ANAHTARI)
    except Exception as exc:
        return {"ok": False, "deger": 0.0,
                "kaynak": f"config_okunamadi:{type(exc).__name__}"}
    if ham is None:
        return {"ok": True, "deger": MAKS_YAS_SEC, "kaynak": "varsayilan"}
    try:
        deger = float(ham)
    except (TypeError, ValueError):
        return {"ok": False, "deger": 0.0, "kaynak": f"gecersiz:{ham!r}"}
    if not math.isfinite(deger) or deger <= 0:
        return {"ok": False, "deger": 0.0, "kaynak": f"gecersiz:{ham!r}"}
    return {"ok": True, "deger": deger, "kaynak": "config"}


def maks_yas_sec(cfg: Any = None) -> float:
    """Etkin tazelik sınırı (sn) — geçersizse 0.0 (fail-closed)."""
    return float(tazelik_ayari(cfg)["deger"])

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

    def __init__(self, alan: str, mesaj: str, *, kod: str | None = None):
        kod = kod or ALAN_KODU.get(str(alan), "sozlesme_ihlali")
        super().__init__(f"{kod}:{alan}:{mesaj}")
        self.kod = kod
        self.alan = alan
        self.mesaj = mesaj

    def as_dict(self) -> dict[str, Any]:
        return {"ok": False, "reason_code": self.kod,
                "kategori": "sozlesme_ihlali", "alan": self.alan,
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


def dogrula(sinyal: Any, *, mevcut_qty: float | None = None,
            max_yas_sec: float | None = None,
            simdi: float | None = None) -> dict[str, Any]:
    """Sinyali doğrula. Dönüş: ``ok, reason_code, alan, mesaj`` (istisna YOK)."""
    try:
        temiz = dogrula_ve_al(sinyal, mevcut_qty=mevcut_qty,
                              max_yas_sec=max_yas_sec, simdi=simdi)
    except SozlesmeIhlali as exc:
        return {**exc.as_dict(), "sinyal": None}
    return {"ok": True, "reason_code": "gecerli", "kategori": "", "alan": "",
            "mesaj": "", "sinyal": temiz}


def dogrula_ve_al(sinyal: Any, *, mevcut_qty: float | None = None,
                  max_yas_sec: float | None = None,
                  simdi: float | None = None) -> "Sinyal":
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
    # Veri tazeliği: yaş sınırı AŞILIRSA sinyal bayattır — varsayılan sınır var.
    an = _sayi(simdi, "simdi") if simdi is not None else time.time()
    yas = an - ts
    if yas < -GELECEK_TOLERANS_SEC:
        raise SozlesmeIhlali(
            "ts", f"gelecek_timestamp:{-yas:.1f}sn", kod="veri_bayat")
    # P0-20 — sınır verilmezse CONFIG'ten okunur. Ayar BOZUKSA sinyal hiç
    # kabul edilmez (fail-closed): 0 sn sınırı "aynı saniyede üretilen" sinyali
    # geçirirdi, bu yüzden doğrudan RED.
    if max_yas_sec is None:
        ayar = tazelik_ayari()
        if not ayar["ok"]:
            raise SozlesmeIhlali(
                "ts", f"tazelik_ayari_gecersiz:{ayar['kaynak']}", kod="veri_bayat")
        sinir = float(ayar["deger"])
    else:
        sinir = _sayi(max_yas_sec, "max_yas_sec")
    if yas > sinir:
        raise SozlesmeIhlali(
            "ts", f"veri_bayat:{yas:.1f}sn>{sinir:.0f}sn", kod="veri_bayat")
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


_log = logging.getLogger(__name__)


def denetime_yaz(karar: Mapping[str, Any], *, kaynak: str) -> bool:
    """Ret/karar kaydı: her zaman log, ek olarak append-only denetim günlüğü.

    ``ui/bot_audit.py`` bir AST tarayıcısıdır (karar yazmaz); karar günlüğü
    ``ui/audit_log``tur. Finansal değer/adet/fiyat YAZILMAZ — yalnız kod,
    alan, sembol, kaynak. Günlük hedefi mutlak yol değilse (canlı ``users/``)
    dosya açılmaz: emir kapısındaki ``_audit`` zaten o kaydı yazar.
    """
    kod = str(karar.get("reason_code") or "")
    alan = str(karar.get("alan") or "")
    symbol = str(karar.get("symbol") or "")
    _log.warning("SINYAL RED: %s (alan=%s, kaynak=%s, symbol=%s)",
                 kod, alan, kaynak, symbol)
    if karar.get("ok"):
        return False
    try:
        from pathlib import Path

        from ui import audit_log

        if not Path(str(audit_log.AUDIT_FILE)).is_absolute():
            return False
        return bool(audit_log.append("system", "SIGNAL_CONTRACT_DECISION", {
            "decision": "SIGNAL_CONTRACT", "gate": kod, "code": kod,
            "reason": alan, "symbol": symbol, "source": str(kaynak),
            "idempotency_key": f"sinyal:{kaynak}:{kod}:{alan}:{symbol}",
        }))
    except Exception:
        return False


def uretim_hatti(sinyal: Any, *, kaynak: str, acik_semboller: Any = None,
                 max_positions: int | None = None,
                 mevcut_qty: float | None = None,
                 qty_korunur: bool = True,
                 max_yas_sec: float | None = None,
                 simdi: float | None = None) -> dict[str, Any]:
    """P0-20 — ÜRETİM HATTI: sözleşme → portföy → risk, TEK çağrıda.

    ``niyet_kontrol`` yalnız açık sembol listesi + limit verildiğinde çalışır
    (çağıranda portföy nesnesi yoksa uydurulmaz). Risk adımı ``qty_korunur=True``
    ile yalnız doğrular: üretim çağıranı adedi kendi step/tick kuralıyla
    hesaplamıştır, hat adedi DEĞİŞTİRMEZ.

    Ret **ağa çıkmadan** döner ve ``denetime_yaz`` ile kaydedilir.
    """
    from borsa_bot import risk as br_risk

    try:
        temiz = dogrula_ve_al(sinyal, max_yas_sec=max_yas_sec, simdi=simdi)
    except SozlesmeIhlali as exc:
        karar = {**exc.as_dict(), "symbol": str(getattr(sinyal, "symbol", "") or "")}
        denetime_yaz(karar, kaynak=kaynak)
        return {**karar, "sinyal": None}
    if acik_semboller is not None and max_positions is not None:
        from borsa_bot.portfolio import Portfolio

        portfoy = Portfolio(initial_capital=0.0)
        portfoy.positions = {str(s): None for s in acik_semboller}
        karar = portfoy.niyet_kontrol(temiz, int(max_positions),
                                      max_yas_sec=max_yas_sec, simdi=simdi)
        if not karar.get("ok"):
            denetime_yaz(karar, kaynak=kaynak)
            return {**karar, "sinyal": None}
        temiz = karar["sinyal"]
    try:
        temiz = br_risk.boyutlandir(
            temiz, capital=0.0, risk_pct=0.0, mevcut_qty=mevcut_qty,
            qty_korunur=qty_korunur, max_yas_sec=max_yas_sec, simdi=simdi)
    except SozlesmeIhlali as exc:
        karar = {**exc.as_dict(), "symbol": temiz.symbol}
        denetime_yaz(karar, kaynak=kaynak)
        return {**karar, "sinyal": None}
    return {"ok": True, "reason_code": "gecerli", "kategori": "", "alan": "",
            "mesaj": "", "symbol": temiz.symbol, "sinyal": temiz}


def reason_kodlari() -> tuple[str, ...]:
    """Sabit ret kodu listesi (panel/denetim tek kaynaktan okur)."""
    return REASON_CODES


def alanlar() -> tuple[str, ...]:
    """Dataclass alanları (koruma testi) — ``ALANLAR`` ile aynı olmalı."""
    return tuple(f.name for f in fields(Sinyal))


def status() -> dict[str, Any]:
    """Sözleşme sürümü + alan tablosu (panel/denetim; sır içermez)."""
    return {"schema": SCHEMA, "desteklenen": list(DESTEKLENEN_SEMALAR),
            "alanlar": list(alanlar()), "maks_ondalik": MAKS_ONDA,
            "maks_yas_sec": MAKS_YAS_SEC,
            "tazelik": tazelik_ayari(), "alan_kodu": dict(ALAN_KODU),
            "side": [s.value for s in Side], "reason_codes": list(REASON_CODES)}
