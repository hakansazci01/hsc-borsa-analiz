"""MİNİ HUD v2 — masaüstünde her zaman üstte, saydam, taşınabilir canlı panel.

Streamlit penceresi küçültülünce web sayfası hiçbir şey çizemez; bu yüzden
sistemin ne yaptığını gösteren AYRI bir Tkinter katmanı gerekir.

Bölümler (referans tasarım):
  [başlık + rozet + kontrol]  [radar]  [sermaye eğrisi]  [işlem kartları]
  [alt istatistik: toplam net · kazanma · mod · 24s · NO-GO]

Tüm veriler YEREL dosyalardan okunur (ağ yok): olasilik motoru durumu ve
defteri, günlüğü, BTC asistanı, merkezi kapı. Emir göndermez.
"""
from __future__ import annotations

import json
import math
import pathlib
import re
import time
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
USERS = ROOT / "users"
STATE = USERS / "olasilik_motor_state.json"
LOG = USERS / "olasilik_motor.log"
LEDGER = USERS / "olasilik_motor_ledger.jsonl"
BTC = USERS / "btc_asistan_state.json"
EDGE = USERS / "edge_verdict.json"
AYAR = USERS / "hud_ayar.json"
HUD_LOG = USERS / "hud.log"

# paleti
BG = "#070b14"
PANEL = "#0a1424"
BORDER = "#16263f"
NEON = "#22d3ee"
GREEN = "#22c55e"
RED = "#ef4444"
AMBER = "#f59e0b"
TEXT = "#e6f1ff"
MUTED = "#7c93b3"

RENK = {"CANLI": GREEN, "AL": GREEN, "SAT": RED, "TARAMA": AMBER,
        "OFFLINE": "#64748b"}


def _oku(p: pathlib.Path, default: Any = None) -> Any:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def son_islem(log: pathlib.Path | None = None, kac: int = 400) -> dict[str, Any] | None:
    """Günlüğün son AL/SAT satırını {yan, sembol, net, saat} olarak döner."""
    try:
        satirlar = (log or LOG).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    for satir in reversed(satirlar[-kac:]):
        m = re.search(r"\[([\d\- :]+)\]\s+(AL|SAT)\s+(\S+)", satir)
        if not m:
            continue
        net_m = re.search(r"net\s*%(-?[\d.,]+)", satir)
        return {"yan": m.group(2), "sembol": m.group(3),
                "net": net_m.group(1) if net_m else None,
                "saat": m.group(1).strip()}
    return None


def _defter(u: pathlib.Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    try:
        for satir in (u / "olasilik_motor_ledger.jsonl").read_text(
                encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(satir)
            except ValueError:
                continue
            if isinstance(r, dict):
                rows.append(r)
    except OSError:
        pass
    return rows


def islem_gecmisi(root: pathlib.Path | None = None, n: int = 60) -> dict[str, Any]:
    """Defterden son n kapanış: sermaye eğrisi, kazanma oranı, son işlemler."""
    u = pathlib.Path(root or ROOT) / "users"
    satislar = [r for r in _defter(u)
                if r.get("side") == "SAT" and r.get("net_pct") is not None]
    secili = satislar[-n:]
    egri: list[float] = []
    toplam = 0.0
    for r in secili:
        try:
            toplam += float(r.get("net_pct") or 0)
        except (TypeError, ValueError):
            continue
        egri.append(round(toplam, 4))
    kazanan = sum(1 for r in secili
                  if (r.get("net_pct") or 0) is not None
                  and float(r.get("net_pct") or 0) > 0)
    return {
        "egri": egri,
        "kazanma_orani": round(kazanan / len(secili), 4) if secili else 0.0,
        "toplam_net": round(toplam, 4),
        "son": [
            {"sembol": r.get("symbol"), "yan": r.get("side"),
             "net": round(float(r.get("net_pct") or 0), 4),
             "fiyat": r.get("price"), "ts": r.get("ts")}
            for r in satislar[-3:][::-1]
        ],
    }


def net_24s(root: pathlib.Path | None = None, *, simdi: float | None = None) -> float:
    """Son 24 saatte kapanan işlemlerin net yüzde toplamı."""
    u = pathlib.Path(root or ROOT) / "users"
    simdi = float(simdi if simdi is not None else time.time())
    toplam = 0.0
    for r in _defter(u):
        if r.get("side") != "SAT" or r.get("net_pct") is None:
            continue
        try:
            ts = float(r.get("ts") or 0)
            net = float(r.get("net_pct") or 0)
        except (TypeError, ValueError):
            continue
        if ts and simdi - ts <= 86400:
            toplam += net
    return round(toplam, 4)


def _radar_noktalari(u: pathlib.Path) -> list[dict[str, Any]]:
    """Tarayıcının gerçek sonuçlarından radar noktaları (en iyi 8)."""
    d = _oku(u / "firsat_avcilari.json", {}) or {}
    satirlar = d.get("detaylar") or []
    noktalar: list[dict[str, Any]] = []
    for r in satirlar[:8]:
        if not isinstance(r, dict):
            continue
        hold = r.get("holdout_ort_pct", r.get("holdout_pct"))
        try:
            hold = float(hold)
        except (TypeError, ValueError):
            hold = 0.0
        p = r.get("p_value")
        try:
            p = float(p)
        except (TypeError, ValueError):
            p = 1.0
        noktalar.append({"sembol": str(r.get("sembol") or "?"),
                         "deger": round(min(1.0, abs(hold) / 10.0), 3),
                         "holdout": round(hold, 3), "p": p,
                         "pozitif": hold > 0 and p < 0.1})
    return noktalar


def durum_ozeti(root: pathlib.Path | None = None, *, simdi: float | None = None) -> dict[str, Any]:
    """HUD'un göstereceği tüm alanlar (saf fonksiyon; ağ yok)."""
    kok = pathlib.Path(root or ROOT)
    u = kok / "users"
    state = _oku(u / "olasilik_motor_state.json", {}) or {}
    btc = _oku(u / "btc_asistan_state.json", {}) or {}
    edge = _oku(u / "edge_verdict.json", {}) or {}
    ayar = _oku(u / "olasilik_motor_config.json", {}) or {}
    simdi = float(simdi if simdi is not None else time.time())
    try:
        guncel = float(state.get("updated") or 0)
    except (TypeError, ValueError):
        guncel = 0.0
    yas = simdi - guncel if guncel else 1e9
    son = son_islem(u / "olasilik_motor.log")
    if yas < 60:
        durum = "CANLI"
    elif yas < 3600:
        durum = "TARAMA"
    else:
        durum = "OFFLINE"
    if son and son.get("yan") == "SAT":
        durum = "SAT"
    elif son and son.get("yan") == "AL":
        durum = "AL"
    pozisyonlar = state.get("positions") or {}
    try:
        net = round(float(state.get("net_pct_cum") or 0), 2)
    except (TypeError, ValueError):
        net = 0.0
    maker = state.get("maker_stats") or {}
    deneme = int(maker.get("deneme") or 0)
    dolum = int(maker.get("dolum") or 0)
    gecmis = islem_gecmisi(kok)
    return {
        "durum": durum,
        "renk": RENK.get(durum, RENK["OFFLINE"]),
        "yas_sn": int(min(yas, 10 ** 9)),
        "nabiz": yas < 60,
        "tarama": yas < 3600,
        "son_islem": son,
        "acik_pozisyon": len(pozisyonlar),
        "acik_semboller": list(pozisyonlar.keys())[:6],
        "net_pct_cum": net,
        "btc_fiyat": btc.get("price"),
        "btc_karar": btc.get("decision"),
        "kapi_go": bool(edge.get("go")),
        "kapi_metin": "AÇIK" if edge.get("go") else "NO-GO",
        "mod": str(ayar.get("mode") or "—"),
        "risk": str(ayar.get("risk") or "—"),
        "maker_verim": round(dolum / deneme, 3) if deneme else 0.0,
        "egri": gecmis["egri"],
        "kazanma_orani": gecmis["kazanma_orani"],
        "defter_net": gecmis["toplam_net"],
        "son_islemler": gecmis["son"],
        "radar": _radar_noktalari(u),
        "net_24s": net_24s(kok, simdi=simdi),
        "guncelleme": time.strftime("%H:%M:%S", time.localtime(simdi)),
    }


def bakiye_ozeti(sembol: str = "BTC_TRY", *,
                 getter: Any = None, filtre_getter: Any = None,
                 max_order_try: float | None = None) -> dict[str, Any]:
    """Gerçek borsa bakiyesi: nakit, alınabilir, satılabilir.

    Kaynak varsayılanı `ui.gercek_varliklar.snapshot()` — panelin
    'Varlıklarım' sayfası ve Telegram /islem ile AYNI gerçek hesap okuması.
    `getter` verilirse (test) o sözlük kullanılır; ağ yok.
    """
    try:
        if getter is not None:
            d = getter()
        else:
            from ui import gercek_varliklar as gv

            d = gv.snapshot()
    except Exception:
        return {"ok": False, "neden": "bakiye_okunamadi"}
    if not isinstance(d, dict):
        return {"ok": False, "neden": "bakiye_okunamadi"}
    try:
        ozet = d.get("ozet") or {}
        nakit = float(ozet.get("nakit_try") or 0)
        varlik = float(ozet.get("varlik_degeri_try") or 0)
        taker = float(ozet.get("taker") or 0.002)
    except (TypeError, ValueError):
        return {"ok": False, "neden": "bakiye_bozuk"}
    s = str(sembol or "").upper()
    adet = 0.0
    fiyat = 0.0
    for v in d.get("varliklar") or []:
        if str(v.get("sembol")) == s:
            try:
                adet = float(v.get("adet") or 0)
                fiyat = float(v.get("birim_suan") or 0)
            except (TypeError, ValueError):
                pass
            break
    alinabilir = nakit / (1.0 + max(taker, 0.0)) if nakit > 0 else 0.0
    # Gerçek borsa filtreleri (step/minNotional) ve emir tavanı.
    filtre: dict[str, Any] = {}
    try:
        if filtre_getter is not None:
            filtre = filtre_getter(s) or {}
        else:
            from ui import tr_scalper as _ts

            filtre = _ts._filters(s) or {}
    except Exception:
        filtre = {}
    try:
        adim = float(filtre.get("step") or 0)
        min_notional = float(filtre.get("min_notional") or 10.0)
    except (TypeError, ValueError):
        adim, min_notional = 0.0, 10.0
    tavan = max_order_try
    if tavan is None:
        tavan = 10000.0
        try:
            import yaml

            cfg = yaml.safe_load((ROOT / "config.yaml").read_text(
                encoding="utf-8")) or {}
            tavan = float((cfg.get("trading") or {}).get("max_order_try")
                          or tavan)
        except Exception:
            pass
    butce = min(alinabilir, tavan)
    adet_max = butce / fiyat if fiyat > 0 else 0.0
    if adim > 0:
        adet_max = math.floor(adet_max / adim + 1e-6) * adim
    engeller: list[str] = []
    if butce <= 0:
        engeller.append("nakit yok")
    if adet_max * fiyat < min_notional:
        engeller.append(f"minNotional ₺{min_notional:.0f} altı")
    if adim > 0:
        satilabilir_adet = math.floor(adet / adim + 1e-6) * adim
    else:
        satilabilir_adet = adet
    return {
        "ok": True, "sembol": s,
        "nakit_try": round(nakit, 2),
        "varlik_degeri_try": round(varlik, 2),
        "adet": adet, "fiyat": fiyat,
        "alinabilir_try": round(alinabilir, 2),
        "satilabilir_try": round(adet * fiyat, 2),
        "alinabilir_adet": round(adet_max, 8),
        "alinabilir_gercek_try": round(adet_max * fiyat, 2),
        "satilabilir_adet": round(satilabilir_adet, 8),
        "min_notional_try": min_notional,
        "max_order_try": tavan,
        "engeller": engeller,
        "guncelleme": time.strftime("%H:%M:%S"),
    }


def kagit_islem(sembol: str, yon: str, *, bakiye: dict[str, Any],
                paper_mod: Any = None) -> dict[str, Any]:
    """HUD'dan KÂĞIT al/sat. GERÇEK emir yolu yoktur (kapı NO-GO).

    `paper_mod` test için enjekte edilebilir (open/close fonksiyonları).
    """
    s = str(sembol or "").upper()
    y = str(yon or "").upper()
    fiyat = float(bakiye.get("fiyat") or 0)
    if fiyat <= 0:
        return {"ok": False, "neden": "fiyat_yok"}
    try:
        if paper_mod is None:
            from ui import paper as paper_mod  # noqa: N806
            from ui import otonom_yetki as oy

            kullanici = str(oy._sahip() or "")
        else:
            kullanici = "test"
    except Exception:
        return {"ok": False, "neden": "kullanici_belirlenemedi"}
    if not kullanici:
        return {"ok": False, "neden": "kullanici_yok"}
    if y == "AL":
        adet = float(bakiye.get("alinabilir_adet") or 0)
        if adet <= 0:
            return {"ok": False, "neden": "nakit_yok"}
        r = paper_mod.open_position(kullanici, s, adet, fiyat, None, None, 50,
                                   "HUD kagit alim", allow_closed=True)
        tutar = adet * fiyat
        komisyon = tutar * float(bakiye.get("taker") or 0.002)
        return {"ok": True, "yon": "AL", "sembol": s, "adet": adet,
                "fiyat": fiyat, "tutar": round(tutar, 2),
                "komisyon": round(komisyon, 2), "sonuc": str(r)[:120]}
    if y == "SAT":
        pozisyonlar = paper_mod.load_positions(kullanici)
        hedef = next((p for p in pozisyonlar
                      if str(p.get("symbol")) == s), None)
        if not hedef:
            return {"ok": False, "neden": "kagit_pozisyon_yok"}
        try:
            giris = float(hedef.get("entry") or 0)
        except (TypeError, ValueError):
            giris = 0.0
        kz = round((fiyat / giris - 1.0) * 100, 3) if giris > 0 else None
        r = paper_mod.close_position(kullanici, str(hedef.get("id")), fiyat,
                                     "HUD kagit satim")
        return {"ok": True, "yon": "SAT", "sembol": s, "fiyat": fiyat,
                "giris": giris, "kz_pct": kz,
                "tutar": round(float(hedef.get("qty") or 0) * fiyat, 2),
                "sonuc": str(r)[:120]}
    return {"ok": False, "neden": "gecersiz_yon"}


def _log(s: str) -> None:
    try:
        HUD_LOG.parent.mkdir(parents=True, exist_ok=True)
        with HUD_LOG.open("a", encoding="utf-8") as fh:
            fh.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {s}\n")
    except OSError:
        pass


def _karis(c1: str, c2: str, t: float) -> str:
    """İki #rrggbb rengi arasında t (0..1) oranında karışım."""
    t = max(0.0, min(1.0, t))
    a = tuple(int(c1[i:i + 2], 16) for i in (1, 3, 5))
    b = tuple(int(c2[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(int(a[i] * (1 - t) + b[i] * t) for i in range(3))


def _kisa(v: Any) -> str:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return "—"
    if abs(x) >= 1_000_000:
        return f"{x / 1_000_000:.2f}M"
    if abs(x) >= 1_000:
        return f"{x:,.0f}"
    return f"{x:,.4g}"


# --------------------------------------------------------------------- görsel
def calistir(*, selftest: bool = False) -> None:  # pragma: no cover - GUI
    import tkinter as tk

    ayar = _oku(AYAR, {}) or {}
    durum_ayar = {"alpha": float(ayar.get("alpha", 0.92)),
                  "mini": bool(ayar.get("mini", False)),
                  "x": int(ayar.get("x", 40)), "y": int(ayar.get("y", 40)),
                  "pin": bool(ayar.get("pin", True))}
    G, Y = 640, 300

    pencere = tk.Tk()
    pencere.overrideredirect(True)
    pencere.attributes("-topmost", durum_ayar["pin"])
    pencere.attributes("-alpha", durum_ayar["alpha"])
    pencere.geometry(f"{G}x{Y}+{durum_ayar['x']}+{durum_ayar['y']}")
    c = tk.Canvas(pencere, width=G, height=Y, bg=BG, highlightthickness=0)
    c.pack(fill="both", expand=True)

    o = {"v": durum_ozeti()}
    secim = {"sembol": "BTC_TRY", "bakiye": {}, "mesaj": "", "tur": 0,
             "liste": ["BTC_TRY", "ETH_TRY", "SOL_TRY", "BNB_TRY", "XRP_TRY"]}
    anim = {"sweep": 0.0, "nokta": 0.0, "glow": 0.0, "cizgi": 0.0, "halka": 0.0}
    kontrol = {"pin": durum_ayar["pin"]}

    def _yaz_ayar(**kw):
        mevcut = _oku(AYAR, {}) or {}
        mevcut.update(kw)
        try:
            AYAR.parent.mkdir(parents=True, exist_ok=True)
            AYAR.write_text(json.dumps(mevcut, ensure_ascii=False, indent=2),
                            encoding="utf-8")
        except OSError:
            pass

    def _saglay(renk: str, x1: float, y1: float, x2: float, y2: float,
                yaricap: int = 10, kalinlik: int = 1) -> None:
        """Yuvarlatılmış köşeli çerçeve (köşeler yaylarla)."""
        c.create_arc(x1, y1, x1 + 2 * yaricap, y1 + 2 * yaricap, start=90,
                     extent=90, style="arc", outline=renk, width=kalinlik)
        c.create_arc(x2 - 2 * yaricap, y1, x2, y1 + 2 * yaricap, start=0,
                     extent=90, style="arc", outline=renk, width=kalinlik)
        c.create_arc(x1, y2 - 2 * yaricap, x1 + 2 * yaricap, y2, start=180,
                     extent=90, style="arc", outline=renk, width=kalinlik)
        c.create_arc(x2 - 2 * yaricap, y2 - 2 * yaricap, x2, y2, start=270,
                     extent=90, style="arc", outline=renk, width=kalinlik)
        c.create_line(x1 + yaricap, y1, x2 - yaricap, y1, fill=renk, width=kalinlik)
        c.create_line(x1 + yaricap, y2, x2 - yaricap, y2, fill=renk, width=kalinlik)
        c.create_line(x1, y1 + yaricap, x1, y2 - yaricap, fill=renk, width=kalinlik)
        c.create_line(x2, y1 + yaricap, x2, y2 - yaricap, fill=renk, width=kalinlik)

    def _panel(x1, y1, x2, y2, kenar=BORDER):
        c.create_rectangle(x1, y1, x2, y2, fill=PANEL, outline="")
        _saglay(kenar, x1, y1, x2, y2, yaricap=10)

    def _radar(x1, y1, x2, y2, oklar: dict) -> None:
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2 + 6
        r = min(x2 - x1, y2 - y1 - 30) / 2 - 8
        for halka in (1.0, 0.66, 0.33):
            c.create_oval(cx - r * halka, cy - r * halka, cx + r * halka,
                          cy + r * halka, outline=_karis(NEON, PANEL, 0.62),
                          width=1)
        c.create_line(cx - r, cy, cx + r, cy, fill=_karis(NEON, PANEL, 0.8))
        c.create_line(cx, cy - r, cx, cy + r, fill=_karis(NEON, PANEL, 0.8))
        # sonar halkaları: merkezden dışa yayılan, solan dalgalar (show)
        for k in range(3):
            h = (anim.get("halka", 0.0) + k * r / 3.0) % r
            if h < 4:
                continue
            c.create_oval(cx - h, cy - h, cx + h, cy + h,
                          outline=_karis(NEON, PANEL, min(1.0, h / r)),
                          width=1)
        # süpürme izi
        aci = anim["sweep"]
        for i in range(26):
            t = i / 26.0
            a = math.radians(aci - i * 3.2)
            renk = _karis(NEON, PANEL, t * 0.95)
            c.create_line(cx, cy, cx + r * math.cos(a), cy - r * math.sin(a),
                          fill=renk, width=2 if i < 3 else 1)
        # sembol noktaları (açık pozisyonlar + son işlemler)
        semboller = list(oklar["semboller"])
        c.create_oval(cx - 3, cy - 3, cx + 3, cy + 3, fill=NEON, outline="")
        noktalar = oklar.get("noktalar") or []
        if noktalar:
            # GERÇEK tarama sonuçları: açı sembole sabit, yarıçap holdout
            # büyüklüğüne, renk kanıt yönüne göre.
            for j, nn in enumerate(noktalar[:8]):
                a = (hash(str(nn.get("sembol"))) % 360) * math.pi / 180
                rr = r * (0.28 + 0.62 * float(nn.get("deger") or 0))
                px, py = cx + rr * math.cos(a), cy - rr * math.sin(a)
                fark = abs(((aci - math.degrees(a)) + 180) % 360 - 180)
                parlak = max(0.15, 1 - fark / 90)
                temel = GREEN if nn.get("pozitif") else (AMBER if float(
                    nn.get("holdout") or 0) < 0 else MUTED)
                c.create_oval(px - 3.5, py - 3.5, px + 3.5, py + 3.5,
                              fill=_karis(PANEL, temel, parlak), outline="")
        else:
            for j, sym in enumerate(semboller[:7]):
                a = (hash(sym) % 360) * math.pi / 180
                rr = r * (0.35 + 0.12 * (j % 4))
                px, py = cx + rr * math.cos(a), cy - rr * math.sin(a)
                fark = abs(((aci - math.degrees(a)) + 180) % 360 - 180)
                parlak = max(0.15, 1 - fark / 90)
                renk = _karis(PANEL, GREEN if j % 2 == 0 else NEON, parlak)
                c.create_oval(px - 3.2, py - 3.2, px + 3.2, py + 3.2, fill=renk,
                              outline="")
        c.create_text(x1 + 10, y1 + 8, text="TARAMA", anchor="nw",
                      fill=MUTED, font=("Segoe UI", 8, "bold"))
        c.create_text(x1 + 10, y1 + 24,
                      text=f"{len(noktalar) or len(semboller)} sembol · verim %{oklar['verim'] * 100:.0f}",
                      anchor="nw", fill=NEON, font=("Segoe UI", 8))

    def _grafik(x1, y1, x2, y2, egri: list[float]) -> None:
        c.create_text(x1 + 2, y1 + 8, text="SERMAYE EĞRİSİ", anchor="nw",
                      fill=MUTED, font=("Segoe UI", 8, "bold"))
        if len(egri) < 2:
            c.create_text((x1 + x2) / 2, (y1 + y2) / 2,
                          text="Veri toplanıyor…", fill=MUTED,
                          font=("Segoe UI", 9))
            return
        ust = max(max(egri), 0.1)
        alt = min(min(egri), -0.1)
        aralik = max(ust - alt, 1e-6)
        iç_y1, iç_y2 = y1 + 26, y2 - 8
        ic_x1, ic_x2 = x1 + 6, x2 - 6
        n = len(egri)
        noktalar = []
        for i, v in enumerate(egri):
            px = ic_x1 + (ic_x2 - ic_x1) * i / max(1, n - 1)
            py = iç_y2 - (v - alt) / aralik * (iç_y2 - iç_y1)
            noktalar.append((px, py))
        # alan dolgusu
        poligon = [ic_x1, iç_y2] + [c_ for pt in noktalar for c_ in pt] + [ic_x2, iç_y2]
        c.create_polygon(poligon, fill="#0b2230", outline="")
        # çizgi (animasyonla soldan sağa büyür)
        kes = max(2, int(n * anim["cizgi"]))
        for i in range(kes - 1):
            renk = GREEN if egri[i + 1] >= egri[i] else RED
            c.create_line(noktalar[i][0], noktalar[i][1],
                          noktalar[i + 1][0], noktalar[i + 1][1],
                          fill=_karis(renk, NEON, 0.35), width=2)
        # işlem noktaları
        for i, (px, py) in enumerate(noktalar):
            if i % max(1, n // 18) == 0 or i == n - 1:
                renk = GREEN if egri[i] >= (egri[i - 1] if i else 0) else RED
                c.create_oval(px - 2, py - 2, px + 2, py + 2, fill=renk, outline="")
        # son nokta nabız
        px, py = noktalar[-1]
        pr = 4 + 2 * anim["nokta"]
        c.create_oval(px - pr, py - pr, px + pr, py + pr,
                      outline=GREEN if egri[-1] >= 0 else RED, width=2)
        c.create_text(x2 - 8, y1 + 8, text=f"{egri[-1]:+.1f}%", anchor="ne",
                      fill=GREEN if egri[-1] >= 0 else RED,
                      font=("Segoe UI", 9, "bold"))

    def _kart(x1, y1, x2, y2, ad: str, alt: str, renk: str, parlak: float) -> None:
        c.create_rectangle(x1, y1, x2, y2, fill=PANEL, outline="")
        _saglay(_karis(renk, BORDER, 1 - parlak), x1, y1, x2, y2, yaricap=8)
        c.create_rectangle(x1, y1 + 6, x1 + 3, y2 - 6, fill=renk, outline="")
        c.create_text(x1 + 12, y1 + 12, text=ad, anchor="nw", fill=renk,
                      font=("Segoe UI", 10, "bold"))
        c.create_text(x1 + 12, y1 + 34, text=alt, anchor="nw", fill=TEXT,
                      font=("Segoe UI", 8))

    def ciz() -> None:
        d = o["v"]
        c.delete("all")
        # üst neon şerit
        for i in range(3):
            c.create_rectangle(0, i, G, i + 1,
                               fill=_karis(NEON, BG, 0.5 + i * 0.2), outline="")
        # başlık
        for i in range(2):
            c.create_oval(12 + i * 5, 12, 15 + i * 5, 15, fill=MUTED, outline="")
            c.create_oval(12 + i * 5, 20, 15 + i * 5, 23, fill=MUTED, outline="")
            c.create_oval(12 + i * 5, 28, 15 + i * 5, 31, fill=MUTED, outline="")
        c.create_text(38, 12, text="HSC OTO-SİNYAL", anchor="nw", fill=TEXT,
                      font=("Segoe UI", 12, "bold"))
        c.create_text(38, 32, text="v1.0", anchor="nw", fill=MUTED,
                      font=("Segoe UI", 8))
        renk = d["renk"]
        rozet = "CANLI" if d["nabiz"] else ("TARAMA" if d["tarama"] else "KAPALI")
        _saglay(_karis(renk, BG, 0.4), 150, 12, 246, 38, yaricap=13)
        c.create_oval(160, 21, 168, 29, fill=renk, outline="")
        c.create_text(176, 25, text=rozet, anchor="w", fill=renk,
                      font=("Segoe UI", 9, "bold"))
        _saglay(_karis(RED, BG, 0.4), 254, 12, 342, 38, yaricap=13)
        c.create_text(298, 25, text="EMİR NO-GO", fill=RED,
                      font=("Segoe UI", 9, "bold"))
        # kontroller
        for i, ad in enumerate(("pin", "alpha", "close")):
            bx = G - 96 + i * 30
            c.create_rectangle(bx, 14, bx + 24, 36, outline=_karis(BORDER, BG, 0.3))
            if ad == "close":
                c.create_line(bx + 7, 19, bx + 17, 31, fill=MUTED, width=2)
                c.create_line(bx + 17, 19, bx + 7, 31, fill=MUTED, width=2)
            elif ad == "pin":
                c.create_oval(bx + 9, 18, bx + 15, 24, fill=NEON if kontrol["pin"] else MUTED, outline="")
                c.create_line(bx + 12, 24, bx + 12, 31, fill=NEON if kontrol["pin"] else MUTED, width=2)
            else:
                for j in range(3):
                    c.create_line(bx + 6, 20 + j * 5, bx + 18, 20 + j * 5, fill=MUTED)
                    c.create_oval(bx + 8 + j * 4, 18 + j * 5, bx + 12 + j * 4, 22 + j * 5, fill=NEON, outline="")
        # paneller
        _panel(8, 50, 204, 196)
        _panel(212, 50, 430, 196)
        _panel(438, 50, 632, 196)
        _radar(8, 50, 204, 196, {"semboller": d["acik_semboller"] or
                               [s.get("sembol") for s in d["son_islemler"]],
                               "noktalar": d.get("radar") or [],
                               "verim": d["maker_verim"] or d["kazanma_orani"]})
        _grafik(212, 50, 430, 196, d["egri"])
        # kartlar
        sonlar = d["son_islemler"]
        parlak = 0.55 + 0.45 * anim["glow"]
        if sonlar:
            r = sonlar[0]
            _kart(444, 58, 626, 104, f"{'AL' if (r.get('yan') == 'AL') else 'SAT'} {r.get('sembol')}",
                  f"@ {_kisa(r.get('fiyat'))} · net {float(r.get('net') or 0):+.2f}%",
                  GREEN if (r.get("net") or 0) >= 0 else RED, parlak)
        if len(sonlar) > 1:
            r = sonlar[1]
            _kart(444, 110, 626, 156, f"{r.get('sembol')}",
                  f"önceki · net {float(r.get('net') or 0):+.2f}%",
                  RED if (r.get("net") or 0) < 0 else GREEN, 0.7)
        if d["acik_semboller"]:
            _kart(444, 162, 626, 190, "İZLENİYOR",
                  " · ".join(d["acik_semboller"][:3]), NEON, 0.8)
        elif len(sonlar) > 2:
            r = sonlar[2]
            _kart(444, 162, 626, 190, "İZLENİYOR",
                  f"{r.get('sembol')} · net {float(r.get('net') or 0):+.2f}%",
                  NEON, 0.8)
        # coin secici + bakiye + KAGIT al/sat
        c.create_rectangle(0, 198, G, 232, fill="#081420", outline="")
        c.create_line(0, 198, G, 198, fill=BORDER)
        c.create_text(10, 215, text="◀", anchor="w", fill=NEON,
                      font=("Segoe UI", 9, "bold"))
        c.create_text(30, 215, text=secim["sembol"], anchor="w", fill=TEXT,
                      font=("Segoe UI", 9, "bold"))
        c.create_text(148, 215, text="▶", anchor="w", fill=NEON,
                      font=("Segoe UI", 9, "bold"))
        b = secim["bakiye"] or {}
        if b.get("ok"):
            bilgi = (f"AL {b['alinabilir_adet']:.6f} ≈ ₺{b['alinabilir_gercek_try']:,.0f}"
                     f" · SAT {b['satilabilir_adet']:.6f} ≈ ₺{b['satilabilir_try']:,.0f}")
            engel = ", ".join(b.get("engeller") or []) or "engel yok"
            alt = (f"₺{b['fiyat']:,.0f} · min ₺{b['min_notional_try']:.0f}"
                   f" · tavan ₺{b['max_order_try']:,.0f} · {engel}")
        else:
            bilgi, alt = "Bakiye okunamadı", "gerçek veri yok"
        c.create_text(172, 206, text=bilgi, anchor="w", fill=TEXT,
                      font=("Segoe UI", 7, "bold"))
        c.create_text(172, 220,
                      text=(secim["mesaj"] or alt),
                      anchor="w", fill=AMBER if secim["mesaj"] else MUTED,
                      font=("Segoe UI", 7))
        for ad, x1, x2, renk in (("AL", 500, 556, GREEN), ("SAT", 564, 620, RED)):
            c.create_rectangle(x1, 202, x2, 228, outline=_karis(renk, BG, 0.3))
            c.create_text((x1 + x2) / 2, 215, text=ad, fill=renk,
                          font=("Segoe UI", 9, "bold"))
        # alt istatistik
        c.create_rectangle(0, 232, G, 300, fill="#08101c", outline="")
        c.create_line(0, 232, G, 232, fill=BORDER)
        satir1 = (f"TOPLAM NET {d['net_pct_cum']:+.2f}%   "
                  f"KAZANMA %{d['kazanma_orani'] * 100:.1f}   "
                  f"24s {d['net_24s']:+.2f}%")
        satir2 = (f"MOD {d['mod']} / {d['risk']}   BTC {_kisa(d['btc_fiyat'])} ₺ "
                  f"{d['btc_karar'] or ''}   {d['guncelleme']}")
        c.create_text(12, 246, text=satir1, anchor="nw", fill=TEXT,
                      font=("Segoe UI", 9, "bold"))
        c.create_text(12, 268, text=satir2, anchor="nw", fill=MUTED,
                      font=("Segoe UI", 8))
        _saglay(_karis(RED, BG, 0.4), G - 96, 244, G - 12, 280, yaricap=12)
        c.create_text(G - 54, 262, text=d["kapi_metin"], fill=RED,
                      font=("Segoe UI", 9, "bold"))

    def animasyon() -> None:
        anim["sweep"] = (anim["sweep"] + 2.2) % 360
        anim["nokta"] = (math.sin(time.time() * 3) + 1) / 2
        anim["glow"] = (math.sin(time.time() * 2) + 1) / 2
        anim["cizgi"] = min(1.0, anim["cizgi"] + 0.02)
        anim["halka"] = (anim["halka"] + 1.6) % 100.0
        ciz()
        pencere.after(70, animasyon)

    def veri_tazele() -> None:
        o["v"] = durum_ozeti()
        secim["tur"] += 1
        if secim["tur"] % 15 == 1:  # 30 sn'de bir borsa bakiyesi (rate limit)
            secim["bakiye"] = bakiye_ozeti(secim["sembol"])
        pencere.after(2000, veri_tazele)

    def _kagit(yon: str) -> None:
        from tkinter import messagebox

        b = secim["bakiye"] or {}
        if not b.get("ok"):
            secim["mesaj"] = "Bakiye okunamadı"
            return
        adet = b.get("alinabilir_adet") if yon == "AL" else b.get("adet")
        fiyat = float(b.get("fiyat") or 0)
        ek = ""
        if yon == "AL":
            tutar = float(adet or 0) * fiyat
            ek = (f"Tutar ≈ ₺{tutar:,.2f} · komisyon ≈ ₺{tutar * 0.002:,.2f}")
        else:
            ek = "Pozisyonun tamamı kapanır; sonuç deftere yazılır."
        onay = messagebox.askyesno(
            "KÂĞIT işlem",
            f"{secim['sembol']} {yon} · {float(adet or 0):.8f} adet "
            f"@ ₺{fiyat:,.2f}\n{ek}\n\n"
            "Bu KÂĞIT işlemdir: gerçek emir GÖNDERİLMEZ (kapı NO-GO).\n"
            "Onaylıyor musunuz?")
        if not onay:
            return
        sonuc = kagit_islem(secim["sembol"], yon, bakiye=b)
        if sonuc.get("ok"):
            if yon == "AL":
                secim["mesaj"] = (f"TAMAM AL {sonuc['sembol']} {sonuc['adet']:.8f}"
                                  f" ≈ ₺{sonuc['tutar']:,.2f}")
            else:
                kz = sonuc.get("kz_pct")
                secim["mesaj"] = (f"TAMAM SAT {sonuc['sembol']}"
                                  + (f" · Kar/Zarar %{kz:+.2f}" if kz is not None else ""))
        else:
            secim["mesaj"] = f"RED {yon}: {sonuc.get('neden')}"
        secim["bakiye"] = bakiye_ozeti(secim["sembol"])  # anında tazele
        _log(secim["mesaj"])

    # ---- etkileşim
    def _baslat(e):
        c._ofs = (e.x_root - pencere.winfo_x(), e.y_root - pencere.winfo_y())

    def _surukle(e):
        pencere.geometry(f"+{e.x_root - c._ofs[0]}+{e.y_root - c._ofs[1]}")

    def _kaydet():
        _yaz_ayar(x=pencere.winfo_x(), y=pencere.winfo_y())

    def _tikla(e):
        # coin secici + bakiye + KAGIT al/sat şeridi
        if 198 <= e.y <= 232:
            liste = secim["liste"]
            i = liste.index(secim["sembol"]) if secim["sembol"] in liste else 0
            if e.x <= 28:
                secim["sembol"] = liste[(i - 1) % len(liste)]
                secim["bakiye"] = {}
                secim["mesaj"] = ""
            elif 28 < e.x <= 165:
                secim["sembol"] = liste[(i + 1) % len(liste)]
                secim["bakiye"] = {}
                secim["mesaj"] = ""
            elif 500 <= e.x <= 556:
                _kagit("AL")
            elif 564 <= e.x <= 620:
                _kagit("SAT")
            return
        # kontrol düğmeleri
        if 14 <= e.y <= 36:
            if G - 96 <= e.x <= G - 72:
                kontrol["pin"] = not kontrol["pin"]
                pencere.attributes("-topmost", kontrol["pin"])
                _yaz_ayar(pin=kontrol["pin"])
                return
            if G - 66 <= e.x <= G - 42:
                a = {0.92: 0.75, 0.75: 0.6, 0.6: 0.92}.get(
                    round(float(pencere.attributes("-alpha")), 2), 0.92)
                pencere.attributes("-alpha", a)
                _yaz_ayar(alpha=a)
                return
            if G - 36 <= e.x <= G - 12:
                _kaydet()
                pencere.destroy()
                return
        _baslat(e)

    c.bind("<Button-1>", _tikla)
    c.bind("<B1-Motion>", _surukle)
    c.bind("<ButtonRelease-1>", lambda e: _kaydet())
    c.bind("<Button-3>", lambda e: menu.tk_popup(e.x_root, e.y_root))

    menu = tk.Menu(pencere, tearoff=0)
    menu.add_command(label="Parmak izi / mini", command=lambda: None)
    menu.add_command(label="Kapat", command=pencere.destroy)

    _log("HUD v2 başladı")
    if selftest:
        o["v"] = durum_ozeti()
        secim["bakiye"] = bakiye_ozeti(secim["sembol"])
        anim["cizgi"] = 1.0
        ciz()
        for it in c.find_all():
            tip = c.type(it)
            if tip == "text":
                print("TEXT", repr(c.itemcget(it, "text")), c.itemcget(it, "fill"))
            elif tip == "polygon":
                print("POLYGON", c.itemcget(it, "fill"))
        pencere.destroy()
        return
    animasyon()
    veri_tazele()
    pencere.mainloop()
    _log("HUD v2 kapandı")


if __name__ == "__main__":  # pragma: no cover
    import sys

    if "--dump" in sys.argv:
        print(json.dumps(durum_ozeti(), ensure_ascii=False, indent=2))
    elif "--selftest" in sys.argv:
        calistir(selftest=True)
    else:
        calistir()
