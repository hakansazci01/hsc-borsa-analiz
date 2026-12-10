"""ANLIK VERİ EKOLAYZIRI — Akıllı Panel için gerçek kaynaklardan barlar.

Her bar bir GERÇEK ölçüdür (uydurma animasyon yok):
BTC/ETH 4h RSI(2), kanıt ilerlemesi, merkezi kapı, kâğıt motor net durumu,
maker dolum oranı, Telegram canlı akış yaşı, risk frenleri, motor nabzı,
açık pozisyon sayısı.

Her satır ayrıca `aciklama` (ne olduğu / ne işe yaradığı) ve `esikler`
(hedef çizgileri, 0..1 oran uzayında) taşır; görsel bunları çizer.

`satirlar()` ağ isteği yapmaz: tüm kaynaklar önbellekli/dosya tabanlıdır;
borsa verisi gereken RSI 10 dk önbellekli `rsi2_rev` üzerinden gelir.
"""
from __future__ import annotations

import html as _html
import time
from typing import Any, Callable


def _clamp(x: Any) -> float:
    try:
        return max(0.0, min(1.0, float(x)))
    except (TypeError, ValueError):
        return 0.0


def _rsi_kaydi(ad: str, deger: float) -> dict[str, Any]:
    r = float(deger)
    durum = "iyi" if r < 10 else ("orta" if r <= 70 else "kotu")
    return {"ad": ad, "deger": f"{r:.1f}", "oran": _clamp(r / 100.0),
            "durum": durum, "esikler": [0.10, 0.70]}


# ------------------------------------------------------------------ gerçek kaynaklar
def _btc_rsi() -> float:
    from ui import rsi2_rev as r

    bars = r.dort_saatlik_kapanislar("BTCUSDT")
    if not bars:
        raise RuntimeError("4h veri yok")
    return r.rsi(bars[-12:])


def _eth_rsi() -> float:
    from ui import rsi2_rev as r

    bars = r.dort_saatlik_kapanislar("ETHUSDT")
    if not bars:
        raise RuntimeError("4h veri yok")
    return r.rsi(bars[-12:])


def _kanit() -> float:
    from ui import kanit_ilerleme

    return float(kanit_ilerleme.ilerleme()["yuzde"])


def _kapi_go() -> bool:
    from ui import order_gate

    return bool(order_gate.status().get("go"))


def _paper_net() -> float:
    from ui import olasilik_motor

    return float(olasilik_motor._load_state().get("net_pct_cum") or 0.0)


def _maker_oran() -> tuple[int, int]:
    from ui import olasilik_motor

    ms = dict(olasilik_motor._load_state().get("maker_stats") or {})
    return int(ms.get("dolum", 0) or 0), int(ms.get("deneme", 0) or 0)


def _telegram_yas() -> float:
    from ui import telegram_feed

    ts = str((telegram_feed.read_cached() or {}).get("updated_at") or "")
    if not ts:
        raise RuntimeError("feed yok")
    return max(0.0, time.time() - time.mktime(time.strptime(ts, "%Y-%m-%dT%H:%M:%S")))


def _risk_ihlal() -> bool:
    from ui import risk_brakes

    st = risk_brakes.status()
    return any(bool(st.get(k)) for k in
               ("daily_breached", "weekly_breached", "dd_breached"))


def _motor_nabiz() -> float:
    """Motor durum dosyasının son yazımından bu yana geçen saniye."""
    from ui import olasilik_motor

    son = float(olasilik_motor._load_state().get("updated") or 0)
    return max(0.0, time.time() - son) if son else 10_000.0


def _acik_pozisyon() -> int:
    from ui import olasilik_motor

    return len(olasilik_motor._load_state().get("positions") or {})


def _gercek_kaynaklar() -> dict[str, Callable[[], Any]]:
    return {"btc_rsi": _btc_rsi, "eth_rsi": _eth_rsi, "kanit": _kanit,
            "kapi": _kapi_go, "paper": _paper_net, "maker": _maker_oran,
            "telegram": _telegram_yas, "risk": _risk_ihlal,
            "motor": _motor_nabiz, "pozisyon": _acik_pozisyon}


# ------------------------------------------------------------------ normalizasyon
def satirlar(kaynaklar: dict[str, Callable[[], Any]] | None = None) -> list[dict[str, Any]]:
    """Ekolayzır barları: ad, deger, oran (0..1), durum, aciklama, esikler."""
    k = kaynaklar or _gercek_kaynaklar()
    out: list[dict[str, Any]] = []

    def guvenli(ad: str, anahtar: str, normalize: Callable[[Any], dict[str, Any]]) -> None:
        try:
            out.append(normalize(k[anahtar]()))
        except Exception:
            out.append({"ad": ad, "deger": "okunamadı", "oran": 0.0,
                        "durum": "kotu", "esikler": [],
                        "aciklama": "Kaynak okunamadı (fail-closed)."})

    guvenli("BTC RSI2", "btc_rsi", lambda v: {
        **_rsi_kaydi("BTC RSI2", v),
        "aciklama": "4h kapanışlarda RSI(2). 10 altı dip dönüşü fırsatı, 70 üstü aşırı alım."})
    guvenli("ETH RSI2", "eth_rsi", lambda v: {
        **_rsi_kaydi("ETH RSI2", v),
        "aciklama": "Aynı ölçü ETH'de; sinyal BTC/ETH ile sınırlıdır."})
    guvenli("Kanıt", "kanit", lambda v: {
        "ad": "Kanıt", "deger": f"%{_clamp(v) * 100:.0f}", "oran": _clamp(v),
        "durum": "iyi" if float(v) >= 1 else ("orta" if float(v) >= 0.5 else "kotu"),
        "esikler": [1.0],
        "aciklama": "DSR/PBO/OOS/örneklem ilerlemesi; %100 = tüm eşikler geçti."})
    guvenli("Kapı", "kapi", lambda v: {
        "ad": "Kapı", "deger": "AÇIK" if v else "KAPALI",
        "oran": 1.0 if v else 0.0, "durum": "iyi" if v else "orta", "esikler": [1.0],
        "aciklama": "Merkezi emir kapısı. Kapalı = gerçek emir yok (güvenli varsayılan)."})
    guvenli("Kâğıt net", "paper", lambda v: {
        "ad": "Kâğıt net", "deger": f"{float(v):+.1f}%",
        "oran": _clamp((float(v) + 100.0) / 200.0),
        "durum": "iyi" if float(v) >= 0 else "kotu", "esikler": [0.5],
        "aciklama": "Kapanan kâğıt işlemlerin toplamı; 0 çizgisi başabaş."})
    guvenli("Maker dolum", "maker", lambda v: {
        "ad": "Maker dolum",
        "deger": f"{int(v[0])}/{int(v[1])}" if int(v[1]) else "veri yok",
        "oran": _clamp(int(v[0]) / int(v[1])) if int(v[1]) else 0.0,
        "durum": ("iyi" if int(v[1]) and int(v[0]) / int(v[1]) >= 0.9
                  else ("orta" if int(v[1]) else "kotu")),
        "esikler": [0.9],
        "aciklama": "Post-only emirlerin dolma oranı; yüksek = maker komisyonu (%0,1) tutuyor."})
    guvenli("Telegram", "telegram", lambda v: {
        "ad": "Telegram", "deger": f"{float(v):.0f} sn",
        "oran": 1.0 - _clamp(float(v) / 120.0),
        "durum": "iyi" if float(v) < 60 else "orta", "esikler": [0.5],
        "aciklama": "Canlı işlem akışının yaşı; 60 sn altı taze, 120 sn üstü bayat."})
    guvenli("Risk freni", "risk", lambda v: {
        "ad": "Risk freni", "deger": "İHLAL" if v else "temiz",
        "oran": 0.0 if v else 1.0, "durum": "kotu" if v else "iyi",
        "esikler": [1.0],
        "aciklama": "Günlük/haftalık/drawdown frenleri. İhlal = yeni risk açılmaz."})
    guvenli("Motor nabız", "motor", lambda v: {
        "ad": "Motor nabız", "deger": f"{float(v):.0f} sn",
        "oran": 1.0 - _clamp(float(v) / 600.0),
        "durum": "iyi" if float(v) < 300 else "orta", "esikler": [0.5],
        "aciklama": "Son motor turundan bu yana geçen süre; kısa = motor yaşıyor."})
    guvenli("Açık pozisyon", "pozisyon", lambda v: {
        "ad": "Açık pozisyon", "deger": str(int(v)),
        "oran": _clamp(int(v) / 5.0), "durum": "orta", "esikler": [1.0],
        "aciklama": "Kâğıt motordaki açık pozisyon sayısı (5 dilim üst sınırı)."})
    return out


# ------------------------------------------------------------------ görsel
_CSS = """
<style>
.hsc-eq { display: flex; flex-wrap: wrap; gap: 10px; align-items: flex-end;
  padding: 14px 16px; border: 1px solid rgba(148,163,184,.25); border-radius: 16px;
  background: linear-gradient(180deg, rgba(15,23,42,.55), rgba(2,6,23,.25)); }
.hsc-eq-col { flex: 1 1 64px; min-width: 64px; display: flex; flex-direction: column;
  align-items: center; gap: 5px; }
.hsc-eq-val { font-size: 12px; font-weight: 800; color: #E2E8F0; }
.hsc-eq-yuzde { font-size: 10px; font-weight: 700; color: #94A3B8; }
.hsc-eq-track { position: relative; width: 100%; height: 110px; display: flex;
  align-items: flex-end; background: rgba(148,163,184,.10); border-radius: 6px;
  overflow: hidden; }
.hsc-eq-bar { width: 100%; border-radius: 6px 6px 0 0; transition: height .6s ease; }
.hsc-eq-bar.iyi { background: linear-gradient(180deg, #34D399, #059669); }
.hsc-eq-bar.orta { background: linear-gradient(180deg, #FBBF24, #D97706); }
.hsc-eq-bar.kotu { background: linear-gradient(180deg, #F87171, #DC2626); }
.hsc-eq-esik { position: absolute; left: 0; right: 0; height: 1px;
  background: rgba(226,232,240,.55); pointer-events: none; }
.hsc-eq-ad { font-size: 11px; font-weight: 700; color: #CBD5E1; text-align: center; }
.hsc-eq-acik { font-size: 9px; color: #64748B; text-align: center; line-height: 1.15; }
.hsc-eq-legend { font-size: 11px; color: #94A3B8; margin: 6px 2px 0; }
</style>
"""


def render_html(rows: list[dict[str, Any]]) -> str:
    """Barları HTML olarak üret (tüm metin kaçışlı, üzerine gelince açıklama)."""
    parcalar = [_CSS, '<div class="hsc-eq" role="img" '
                      'aria-label="Anlık veri ekolayzırı">']
    for r in rows:
        ad = _html.escape(str(r.get("ad") or ""))
        deger = _html.escape(str(r.get("deger") or ""))
        aciklama = _html.escape(str(r.get("aciklama") or ""))
        durum = str(r.get("durum") or "orta")
        if durum not in ("iyi", "orta", "kötü", "kotu"):
            durum = "orta"
        if durum == "kötü":
            durum = "kotu"
        yukseklik = max(3.0, _clamp(r.get("oran")) * 100.0)
        yuzde = int(round(_clamp(r.get("oran")) * 100))
        esikler = "".join(
            f'<div class="hsc-eq-esik" style="bottom:{_clamp(e) * 100:.0f}%"></div>'
            for e in (r.get("esikler") or [])
        )
        parcalar.append(
            f'<div class="hsc-eq-col" title="{ad}: {aciklama}">'
            f'<div class="hsc-eq-val">{deger}</div>'
            f'<div class="hsc-eq-yuzde">%{yuzde}</div>'
            f'<div class="hsc-eq-track">{esikler}'
            f'<div class="hsc-eq-bar {durum}" style="height:{yukseklik:.0f}%"></div>'
            f'</div>'
            f'<div class="hsc-eq-ad">{ad}</div>'
            f'<div class="hsc-eq-acik">{aciklama}</div></div>')
    parcalar.append("</div>")
    parcalar.append(
        '<div class="hsc-eq-legend">Çubuk yüksekliği = ölçünün oranı · '
        'ince çizgi = hedef eşik · renk: <b>yeşil</b> iyi, <b>sarı</b> orta, '
        '<b>kırmızı</b> kötü. Detay için çubuğun üzerine gel.</div>')
    return "".join(parcalar)
