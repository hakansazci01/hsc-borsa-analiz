# -*- coding: utf-8 -*-
"""EDGE İSTATİSTİKLERİ — yalnızca GERÇEK kapanmış işlem kayıtlarından.

P0-8: Panel sayıları sabit uydurma değerlerden (``dsr = max(0.95, ...)``,
``pbo = 0.05``, ``trades = max(..., 30)``) hesaplanıyordu; artık tek kaynak
``users/paper_forward_v2.jsonl`` (``ui.paper_forward`` defteri; her kayıt
komisyon + spread + kayma sonrası NET ``net_pnl`` / ``net_pnl_pct`` taşır).

P0-9: DSR / PBO / OOS artık standart tanımlarıyla GERÇEKTEN hesaplanır:

- **DSR** (Bailey & López de Prado 2014): işlem bazlı Sharpe, ``N`` deneme
  sayısına göre deflate edilir ve ``DSR = Φ(...)`` olasılığına çevrilir.
  ``N`` = defterdeki farklı konfig kimliği sayısı (``konfig`` / ``config_id`` /
  ``strateji`` alanı). Defterde konfig kimliği yoksa ``N`` bilinmez → DSR
  ``None`` ve gerekçesi yazılır (uydurma yok).
- **OOS**: defter zaman sırasıyla ilk %70 in-sample / son %30 out-of-sample
  bölünür; ``oos_expectancy`` = OOS dilimindeki ortalama net %. Her iki tarafta
  en az 10 işlem yoksa ``None`` + gerekçe.
- **PBO (CSCV)**: ≥2 konfig varsa López de Prado CSCV: S blok, S/2 blok
  in-sample kombinasyonları, IS'te en iyi konfigin OOS sıralaması; PBO = OOS'ta
  medyan altında kalma oranı. Konfig/hizalama yoksa ``None`` + gerekçe.

Yeterli veri yoksa (n < 30) sayı ÜRETİLMEZ. Hesaplanamayan her metrik
``None`` kalır ve ``failed_criteria`` içinde TEK TEK nedeni yazılır.
Hesap edilen metrik gerçek değeriyle yazılır — hiçbir yerde sabit/eşik değeri
sonuç olarak kullanılmaz.

P0-10: yazılan kanıt HMAC-SHA256 ile imzalanır (``ui/edge_sign.py``);
``schema``/``produced_by``/``produced_at``/``sig_alg``/``sig`` alanları eklenir
ve dosya atomik yazılır.

HARD RULES: emir YOK, ağ çağrısı YOK. Yalnızca yerel defter okunur.
"""
from __future__ import annotations

import itertools
import json
import math
import statistics
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
EDGE_FILE = ROOT / "users" / "edge_verdict.json"

# Kaynak: paper-forward defteri (gerçek kapanmış işlemler, net maliyet sonrası)
LEDGER_NAME = "paper_forward_v2.jsonl"
KAYNAK = f"users/{LEDGER_NAME}"
MOD = "paper"

WINDOW_DAYS = 90             # varsayılan zaman penceresi
MIN_TRADES = 30              # istatistiksel min işlem (altında sayı üretilmez)
MIN_NET_KAR_TRY = 50.0       # min gerçekleşen net kâr (eşik bilgisi, iddia değil)
MAX_DRAWDOWN_PCT = 20.0      # maks düşüş eşiği (%)
SERMAYE_TRY = 100_000.0      # düşüş yüzdesinin referans sermayesi (config varsayılanı)

# order_gate.EDGE_THRESHOLDS ile AYNI (test bunu doğrular). Bunlar KARAR
# eşikleridir; hesaplanan metriklerin yerine asla yazılmaz.
DSR_MIN = 0.95
PBO_MAX = 0.10
OOS_MIN = 0.0

# OOS bölmesi: ilk %70 in-sample, son %30 out-of-sample, her tarafta ≥10 işlem
OOS_IS_SHARE = 0.70
OOS_MIN_TRADES = 10
# PBO / CSCV: S blok (S/2 in-sample), S çift ve ≥4 olmalı
CSCV_BLOCKS = 10
CSCV_MIN_BLOCKS = 4

EULER_GAMMA = 0.5772156649015329

# Konfig kimliği taşıyabilecek alan adları (defterde yoksa deneme sayısı bilinmez)
KONFIG_ALANLARI = ("konfig", "config_id", "config", "strateji", "strategy", "params_id")

METRIKLER = ("dsr", "pbo", "oos_expectancy")

_SAYISAL_ALANLAR = (
    "win_rate", "win_rate_pct", "ort_kazanc_try", "ort_kayip_try",
    "ort_kazanc_pct", "ort_kayip_pct", "toplam_pnl_try", "toplam_pnl_pct",
    "sharpe", "max_dusus_try", "max_dusus_pct",
)


def mevcut_verdict(edge_file: str | Path | None = None) -> dict[str, Any]:
    target = Path(edge_file) if edge_file else EDGE_FILE
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _tarih(kayit: dict[str, Any]) -> datetime | None:
    try:
        return datetime.strptime(str(kayit.get("at")), "%Y-%m-%dT%H:%M:%S")
    except (TypeError, ValueError):
        return None


def _oku(yol: str | Path | None = None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Tamamlanmış işlemleri paper_forward doğrulamasıyla oku."""
    from ui import paper_forward

    kayitlar, meta = (paper_forward._read() if yol is None
                      else paper_forward._read(yol))
    kapanan = [r for r in kayitlar
               if str(r.get("status")) == paper_forward.STATUS_COMPLETED]
    return kapanan, meta


def _konfig(kayit: dict[str, Any]) -> str | None:
    for alan in KONFIG_ALANLARI:
        deger = kayit.get(alan)
        if deger not in (None, ""):
            return str(deger)
    return None


def _sharpe(pcts: list[float]) -> float | None:
    if len(pcts) < 2:
        return None
    sd = statistics.stdev(pcts)
    if sd <= 0:
        return None
    return statistics.fmean(pcts) / sd


def _momentlar(xs: list[float]) -> tuple[float, float]:
    """(çarpıklık, basıklık) — popülasyon momentleri, basıklık fazlalık DEĞİL."""
    n = len(xs)
    if n == 0:
        return 0.0, 3.0
    ort = statistics.fmean(xs)
    m2 = sum((x - ort) ** 2 for x in xs) / n
    if m2 <= 0:
        return 0.0, 3.0
    m3 = sum((x - ort) ** 3 for x in xs) / n
    m4 = sum((x - ort) ** 4 for x in xs) / n
    return m3 / m2 ** 1.5, m4 / (m2 * m2)


def _phi(x: float) -> float:
    return statistics.NormalDist().cdf(x)


def _z(p: float) -> float:
    return statistics.NormalDist().inv_cdf(p)


def deflated_sharpe(pcts: list[float],
                    deneme_sayisi: int | None) -> tuple[float | None, str | None]:
    """DSR = Φ( (SR - SR0)·√(T-1) / √(1 - γ3·SR + (γ4-1)/4·SR²) ).

    ``SR0`` = N denemede şans eseri beklenen maksimum Sharpe:
    ``√(1/(T-1))·((1-γ)·z(1-1/N) + γ·z(1-1/(N·e)))``.
    N bilinmiyorsa veya < 2 ise çokluluk düzeltmesi yapılamaz → ``None``.
    """
    t = len(pcts)
    if t < 2:
        return None, f"DSR: en az 2 işlem gerekli (n={t})"
    if not deneme_sayisi or deneme_sayisi < 2:
        return None, ("DSR: deneme sayısı bilinmiyor — defterde farklı konfig "
                      "kimliği (konfig/config_id/strateji) yok; çokluluk "
                      "düzeltmesi yapılamaz")
    sr = _sharpe(pcts)
    if sr is None:
        return None, "DSR: getiri standart sapması 0 — Sharpe tanımsız"
    y3, y4 = _momentlar(pcts)
    payda_kok = 1.0 - y3 * sr + (y4 - 1.0) / 4.0 * sr * sr
    if payda_kok <= 0:
        return None, "DSR: dağılım düzeltmesi negatif (payda ≤ 0)"
    n = float(deneme_sayisi)
    sr0 = math.sqrt(1.0 / (t - 1)) * (
        (1.0 - EULER_GAMMA) * _z(1.0 - 1.0 / n)
        + EULER_GAMMA * _z(1.0 - 1.0 / (n * math.e))
    )
    dsr = _phi((sr - sr0) * math.sqrt(t - 1) / math.sqrt(payda_kok))
    return dsr, None


def oos_bolme(pcts: list[float]) -> tuple[float | None, dict[str, Any], str | None]:
    """İlk %70 IS, son %30 OOS; OOS beklentisi = ortalama net %."""
    n = len(pcts)
    is_n = int(n * OOS_IS_SHARE)
    oos_n = n - is_n
    detay = {"is_n": is_n, "oos_n": oos_n, "pay": f"%{int(OOS_IS_SHARE * 100)}",
             "min_islem": OOS_MIN_TRADES}
    if is_n < OOS_MIN_TRADES or oos_n < OOS_MIN_TRADES:
        return None, detay, (f"OOS: bölme {is_n}/{oos_n} — her iki tarafta ≥"
                             f"{OOS_MIN_TRADES} işlem gerekli (n={n})")
    return statistics.fmean(pcts[is_n:]), detay, None


def _bloklar(n: int, s: int) -> list[list[int]]:
    base, extra = divmod(n, s)
    out, bas = [], 0
    for i in range(s):
        uzunluk = base + (1 if i < extra else 0)
        out.append(list(range(bas, bas + uzunluk)))
        bas += uzunluk
    return out


def cscv_pbo(matris: dict[str, list[float]]) -> tuple[float | None, dict[str, Any], str | None]:
    """PBO — López de Prado CSCV. ``matris``: konfig → zaman sıralı net % listesi."""
    konfigler = sorted(matris)
    m = len(konfigler)
    if m < 2:
        return None, {"konfig_sayisi": m}, (
            f"PBO: tek konfig (deneme yok) — CSCV için ≥2 konfig gerekli "
            f"(bulunan: {m})")
    n = len(matris[konfigler[0]])
    if any(len(matris[k]) != n for k in konfigler):
        return None, {"konfig_sayisi": m}, (
            "PBO: konfigler hizalı değil (işlem sayıları farklı) — "
            "CSCV aynı zaman penceresi ister")
    s = min(CSCV_BLOCKS, n)
    if s % 2:
        s -= 1
    if s < CSCV_MIN_BLOCKS:
        return None, {"konfig_sayisi": m, "islem": n}, (
            f"PBO: işlem sayısı {n} — CSCV için ≥{CSCV_MIN_BLOCKS} blok gerekli")
    dilimler = _bloklar(n, s)
    kombinasyonlar = list(itertools.combinations(range(s), s // 2))
    alt_sayisi = 0
    for is_secim in kombinasyonlar:
        is_idx = [i for b in is_secim for i in dilimler[b]]
        oos_idx = [i for j, b in enumerate(dilimler) if j not in is_secim for i in b]
        is_perf = {k: statistics.fmean([matris[k][i] for i in is_idx]) for k in konfigler}
        # deterministik seçim: en iyi IS performansı, eşitlikte konfig adı
        aday = max(konfigler, key=lambda k: (is_perf[k], k))
        oos_perf = {k: statistics.fmean([matris[k][i] for i in oos_idx]) for k in konfigler}
        daha_kotu = sum(1 for k in konfigler
                        if k != aday and oos_perf[k] < oos_perf[aday])
        omega = daha_kotu / (m - 1)         # 1 = OOS'ta en iyi, 0 = en kötü
        if omega <= 0.5:
            alt_sayisi += 1
    detay = {"S": s, "kombinasyon": len(kombinasyonlar), "konfig_sayisi": m,
             "islem": n}
    return alt_sayisi / len(kombinasyonlar), detay, None


def _etiket(n: int, gun: int, konfig: str | None) -> str:
    ek = f" · konfig: {konfig}" if konfig else ""
    temel = (f"son {gun} gün · {n} kapanmış {MOD} işlem · "
             f"kaynak: {KAYNAK}{ek}")
    if n < MIN_TRADES:
        return f"yetersiz veri (n={n} < {MIN_TRADES}) · {temel}"
    return temel


def gercek_istatistik(
    *,
    gun: int = WINDOW_DAYS,
    simdi: datetime | None = None,
    yol: str | Path | None = None,
    sermaye_try: float = SERMAYE_TRY,
) -> dict[str, Any]:
    """Kapanmış GERÇEK işlemlerden panel + DSR/PBO/OOS istatistikleri."""
    kayitlar, meta = _oku(yol)
    simdi = simdi or datetime.now()
    kesim = simdi - timedelta(days=max(int(gun), 0))

    pencerede: list[tuple[datetime, dict[str, Any]]] = []
    tarihsiz = 0
    for kayit in kayitlar:
        t = _tarih(kayit)
        if t is None:
            tarihsiz += 1
            continue
        if t >= kesim:
            pencerede.append((t, kayit))
    pencerede.sort(key=lambda x: (x[0], str(x[1].get("trade_id") or "")))

    # Konfig grupları — çoklu denemede DSR/PBO buradan beslenir.
    gruplar: dict[str, list[tuple[datetime, dict[str, Any]]]] = {}
    for t, kayit in pencerede:
        k = _konfig(kayit)
        if k is not None:
            gruplar.setdefault(k, []).append((t, kayit))

    aday: str | None = None
    if gruplar:
        # Aday = en yüksek işlem bazlı Sharpe'lı konfig; eşitlikte toplam Kar/Zarar.
        def _sirala(item: tuple[str, list[tuple[datetime, dict[str, Any]]]]):
            k, satirlar = item
            p = [float(r["net_pnl_pct"]) for _, r in satirlar]
            sr = _sharpe(p)
            return (-(sr if sr is not None else -1e18),
                    -sum(float(r["net_pnl"]) for _, r in satirlar), k)

        aday = sorted(gruplar.items(), key=_sirala)[0][0]
        secili = gruplar[aday]
    else:
        secili = pencerede
    n = len(secili)
    deneme_sayisi = len(gruplar) if gruplar else None

    sonuc: dict[str, Any] = {
        "veri_yeterli": n >= MIN_TRADES,
        "n": n,
        "pencere_gun": int(gun),
        "kaynak": KAYNAK,
        "mod": MOD,
        "baz": "net_of_costs",
        "etiket": _etiket(n, int(gun), aday),
        "defter_var": bool(meta.get("exists")),
        "bozuk_satir": int(meta.get("corrupt_lines") or 0),
        "tarihsiz_kayit": tarihsiz,
        "konfig": aday,
        "konfig_sayisi": len(gruplar),
        "deneme_sayisi": deneme_sayisi,
        "ilk_islem": secili[0][0].strftime("%Y-%m-%dT%H:%M:%S") if n else None,
        "son_islem": secili[-1][0].strftime("%Y-%m-%dT%H:%M:%S") if n else None,
        "kazanan": None,
        "kaybeden": None,
        "dsr": None,
        "pbo": None,
        "oos_expectancy": None,
        "metrik_nedenleri": {},
        "pbo_detay": {},
        "oos_bolme": {},
    }
    for alan in METRIKLER:
        sonuc["metrik_nedenleri"][alan] = None

    if not sonuc["veri_yeterli"]:
        for alan in _SAYISAL_ALANLAR:
            sonuc[alan] = None
        sonuc["eksik"] = list(_SAYISAL_ALANLAR)
        neden = f"yetersiz veri (n={n} < {MIN_TRADES})"
        for alan in METRIKLER:
            sonuc["metrik_nedenleri"][alan] = neden
        return sonuc

    pnl = [float(r["net_pnl"]) for _, r in secili]
    pct = [float(r["net_pnl_pct"]) for _, r in secili]
    kazanan = [x for x in pct if x > 0]
    kaybeden = [x for x in pct if x < 0]

    sharpe = _sharpe(pct)

    equity = peak = en_kotu = 0.0
    for x in pnl:
        equity += x
        peak = max(peak, equity)
        en_kotu = max(en_kotu, peak - equity)
    zirve_sermaye = sermaye_try + peak
    dd_pct = (100.0 * en_kotu / zirve_sermaye) if zirve_sermaye > 0 else None

    sonuc.update({
        "kazanan": len(kazanan),
        "kaybeden": len(kaybeden),
        "win_rate": len(kazanan) / n,
        "win_rate_pct": 100.0 * len(kazanan) / n,
        "ort_kazanc_try": statistics.fmean([p for p in pnl if p > 0]) if kazanan else None,
        "ort_kayip_try": statistics.fmean([p for p in pnl if p < 0]) if kaybeden else None,
        "ort_kazanc_pct": statistics.fmean(kazanan) if kazanan else None,
        "ort_kayip_pct": statistics.fmean(kaybeden) if kaybeden else None,
        "toplam_pnl_try": sum(pnl),
        "toplam_pnl_pct": sum(pct),
        "sharpe": sharpe,
        "max_dusus_try": en_kotu,
        "max_dusus_pct": dd_pct,
    })

    # --- DSR: aday konfigin getirileri, N = denenen konfig sayısı
    dsr, dsr_neden = deflated_sharpe(pct, deneme_sayisi)
    # --- OOS: aday konfigin zaman sıralı %70/%30 bölmesi
    oos, oos_detay, oos_neden = oos_bolme(pct)
    # --- PBO: tüm konfiglerin hizalı getiri matrisi
    matris = {k: [float(r["net_pnl_pct"]) for _, r in satirlar]
              for k, satirlar in gruplar.items()}
    pbo, pbo_detay, pbo_neden = cscv_pbo(matris) if matris else (
        None, {"konfig_sayisi": 0},
        "PBO: defterde konfig kimliği yok — karşılaştırılacak deneme bulunamadı")

    sonuc.update({"dsr": dsr, "pbo": pbo, "oos_expectancy": oos,
                  "pbo_detay": pbo_detay, "oos_bolme": oos_detay})
    sonuc["metrik_nedenleri"] = {"dsr": dsr_neden, "pbo": pbo_neden,
                                 "oos_expectancy": oos_neden}
    for alan in _SAYISAL_ALANLAR + METRIKLER:
        if isinstance(sonuc.get(alan), float):
            sonuc[alan] = round(sonuc[alan], 6)
    sonuc["eksik"] = [a for a in _SAYISAL_ALANLAR if sonuc.get(a) is None]
    return sonuc


def _yaz(v: float | None, birim: str, ondalik: int = 2) -> str:
    if v is None:
        return "hesaplanamadı"
    return f"{v:,.{ondalik}f} {birim}".replace(",", " ")


def panel_satirlari(ist: dict[str, Any] | None = None) -> list[str]:
    """Panele basılacak satırlar — HER sayının yanında kaynak + pencere."""
    ist = ist or gercek_istatistik()
    etiket = ist["etiket"]
    if not ist["veri_yeterli"]:
        return [f"Edge istatistikleri: {etiket}",
                "Sayı gösterilmiyor: kapanmış işlem sayısı 30'un altında."]
    satirlar = [
        f"İşlem sayısı: {ist['n']} ({ist['kazanan']} kazanan / "
        f"{ist['kaybeden']} kaybeden) · {etiket}",
        f"Kazanma oranı: {_yaz(ist['win_rate_pct'], '%', 1)} · {etiket}",
        f"Ortalama kazanç/kayıp: {_yaz(ist['ort_kazanc_try'], 'TL')} / "
        f"{_yaz(ist['ort_kayip_try'], 'TL')} · {etiket}",
        f"Toplam Kar/Zarar (net maliyet sonrası): {_yaz(ist['toplam_pnl_try'], 'TL')} · {etiket}",
        f"Sharpe (işlem bazlı, net %): {_yaz(ist['sharpe'], '', 3)} · {etiket}",
        f"Maks. düşüş: {_yaz(ist['max_dusus_try'], 'TL')} "
        f"(%{_yaz(ist['max_dusus_pct'], '', 2)}) · {etiket}",
        f"DSR (deflate edilmiş Sharpe): {_yaz(ist['dsr'], '', 4)} · {etiket}",
        f"PBO (CSCV): {_yaz(ist['pbo'], '', 4)} · {etiket}",
        f"OOS net beklenti (son %{int((1 - OOS_IS_SHARE) * 100)} dilim): "
        f"{_yaz(ist['oos_expectancy'], '%', 4)} · {etiket}",
    ]
    for alan in METRIKLER:
        neden = (ist.get("metrik_nedenleri") or {}).get(alan)
        if neden:
            satirlar.append(f"{alan.upper()} hesaplanmadı — {neden} · {etiket}")
    return satirlar


def etiket_satiri(ist: dict[str, Any] | None = None) -> str:
    ist = ist or gercek_istatistik()
    return ist["etiket"]


def senkronize(edge_file: str | Path | None = None, *,
               gun: int = WINDOW_DAYS,
               simdi: datetime | None = None,
               yol: str | Path | None = None) -> dict[str, Any]:
    """edge_verdict.json'a GERÇEK istatistikleri yaz. GO/NO-GO kararını döndürür.

    GO yalnızca TÜM kriterler gerçek veriyle sağlandığında verilir:
    yeterli işlem (n ≥ 30), pozitif net Kar/Zarar, maks. düşüş ≤ eşik, DSR ≥ eşik,
    PBO < eşik, OOS beklentisi > 0. Hesaplanamayan her metrik ``None`` kalır ve
    ``failed_criteria`` içinde kendi gerekçesiyle listelenir.
    """
    v = mevcut_verdict(edge_file)
    ist = gercek_istatistik(gun=gun, simdi=simdi, yol=yol)
    nedenler: list[str] = []

    if not ist["veri_yeterli"]:
        nedenler.append(f"yetersiz veri (n={ist['n']} < {MIN_TRADES})")
    net = ist["toplam_pnl_try"]
    if net is None:
        nedenler.append("toplam Kar/Zarar hesaplanamadı (kapanmış işlem yok)")
    elif net < MIN_NET_KAR_TRY:
        nedenler.append(f"gerçek net Kar/Zarar {net:+.2f} TL < {MIN_NET_KAR_TRY:.0f} TL")
    dd_pct = ist["max_dusus_pct"]
    if dd_pct is None:
        nedenler.append("maks. düşüş hesaplanamadı")
    elif dd_pct > MAX_DRAWDOWN_PCT:
        nedenler.append(f"maks. düşüş %{dd_pct:.2f} > %{MAX_DRAWDOWN_PCT:.0f}")

    eksik_metrik = False
    neden_metin = ist["metrik_nedenleri"]
    dsr, pbo, oos = ist["dsr"], ist["pbo"], ist["oos_expectancy"]
    if dsr is None:
        eksik_metrik = True
        nedenler.append(neden_metin.get("dsr") or "DSR hesaplanamadı")
    elif dsr < DSR_MIN:
        nedenler.append(f"DSR {dsr:.4f} < {DSR_MIN:.2f} eşiği")
    if pbo is None:
        eksik_metrik = True
        nedenler.append(neden_metin.get("pbo") or "PBO hesaplanamadı")
    elif pbo >= PBO_MAX:
        nedenler.append(f"PBO {pbo:.4f} ≥ {PBO_MAX:.2f} eşiği")
    if oos is None:
        eksik_metrik = True
        nedenler.append(neden_metin.get("oos_expectancy") or "OOS hesaplanamadı")
    elif oos <= OOS_MIN:
        nedenler.append(f"OOS net beklenti {oos:+.4f}% ≤ {OOS_MIN:.2f} eşiği")
    if eksik_metrik:
        nedenler.append("istatistiksel kanıt (DSR/PBO/OOS) eksik — "
                        "yukarıdaki maddeler")

    go = not nedenler

    v["go"] = bool(go)
    v["paper_go"] = bool(go)
    v["measured_at"] = (simdi or datetime.now()).strftime("%Y-%m-%dT%H:%M:%S")
    v["stats"] = {k: ist[k] for k in
                  ("n", "kazanan", "kaybeden", *_SAYISAL_ALANLAR, *METRIKLER,
                   "pencere_gun", "kaynak", "mod", "baz", "etiket",
                   "ilk_islem", "son_islem", "veri_yeterli", "konfig",
                   "konfig_sayisi", "deneme_sayisi", "pbo_detay", "oos_bolme",
                   "metrik_nedenleri")}
    v["stats_label"] = ist["etiket"]
    v["stats_source"] = ist["kaynak"]
    v["stats_window_days"] = ist["pencere_gun"]
    v["stats_mode"] = ist["mod"]
    v["trades"] = ist["n"]
    v["win_rate"] = ist["win_rate"]
    v["sharpe"] = ist["sharpe"]
    v["max_drawdown_pct"] = ist["max_dusus_pct"]
    # Hesaplanan metrikler GERÇEK değerleriyle; hesaplanamayanlar None.
    v["dsr"] = dsr
    v["pbo"] = pbo
    v["oos_expectancy"] = oos
    v["human_audit_ok"] = None
    v["human_audit_reason"] = "otomatik onay kaldırıldı (P0-8: kanıt gerçek olmalı)"
    v.pop("research_evidence", None)
    v["failed_criteria"] = nedenler
    v["verdict"] = ("GO — " if go else "NO-GO — ") + "; ".join(nedenler or [ist["etiket"]])
    if go:
        v["verdict"] = (f"GO — {ist['etiket']} · net {net:+.2f} TL · "
                        f"DSR {dsr:.3f} · PBO {pbo:.3f} · OOS {oos:+.4f}%")

    # P0-10 — kanıtı imzala (HMAC-SHA256) ve ATOMİK yaz (geçici + os.replace).
    # Anahtar yoksa sig=None yazılır; kapı fail-closed kalır.
    from ui import edge_sign

    v = edge_sign.imzala(v, simdi=simdi)
    target = Path(edge_file) if edge_file else EDGE_FILE
    try:
        edge_sign.yaz_atomik(target, v)
    except OSError:
        pass

    return {"go": bool(go), "verdict": v.get("verdict", ""),
            "net_kar": net, "kapanan_islem": ist["n"],
            "dsr": dsr, "pbo": pbo, "oos_expectancy": oos,
            "stats": v["stats"], "etiket": ist["etiket"]}


if __name__ == "__main__":
    r = senkronize()
    print(json.dumps(r, ensure_ascii=False, indent=2))
