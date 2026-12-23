"""Gece strateji araştırması — tüm tarama betiklerini scheduler'dan koşar.

Sırayla: strateji taraması, RSI2 varyant yarışı, maker/taker icra ölçümü,
DCA varyant yarışı. Hepsi GERÇEK Binance public verisiyle çalışır ve yalnızca
ÖNERİ üretir: config'i değiştirmez, emir göndermez, kapıyı açmaz.
Bir betik patlarsa diğerleri devam eder; hata rapora yazılır.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
SCRIPTS: dict[str, pathlib.Path] = {
    "tarama": ROOT / "scripts" / "strateji_tara.py",
    "varyant": ROOT / "scripts" / "rsi2_varyant.py",
    "maker": ROOT / "scripts" / "maker_icra.py",
    "dca": ROOT / "scripts" / "dca_varyant.py",
    "bootstrap": ROOT / "scripts" / "rsi2_bootstrap.py",
    "bist": ROOT / "scripts" / "bist_gece_tarama.py",
}
BIST_REPORT = ROOT / "users" / "bist_research.json"
REPORT = ROOT / "users" / "strategy_research.json"
MAKER_REPORT = ROOT / "users" / "maker_execution.json"
VARIANT_REPORT = ROOT / "users" / "strategy_variants.json"
DCA_REPORT = ROOT / "users" / "dca_variants.json"
BOOTSTRAP_REPORT = ROOT / "users" / "rsi2_bootstrap.json"


def _kos(ad: str, yol: pathlib.Path) -> dict[str, Any]:
    if not pathlib.Path(yol).exists():
        return {"ad": ad, "ok": False, "error": "betik_yok"}
    spec = importlib.util.spec_from_file_location(f"gece_{ad}", yol)
    if spec is None or spec.loader is None:
        return {"ad": ad, "ok": False, "error": "modul_yuklenemedi"}
    mod = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(mod)
        mod.main()
        return {"ad": ad, "ok": True}
    except Exception as exc:  # bir betik diğerlerini durdurmaz
        return {"ad": ad, "ok": False, "error": type(exc).__name__}


def _oku(p: pathlib.Path) -> dict[str, Any]:
    try:
        data = json.loads(pathlib.Path(p).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def run_nightly() -> dict[str, Any]:
    kosular = [_kos(ad, yol) for ad, yol in SCRIPTS.items()]
    data = _oku(REPORT)
    best = None
    for sym, sonuc in (data.get("sonuclar") or {}).items():
        for ad, s in (sonuc.get("split") or {}).items():
            oos = s.get("oos_excess_vs_bh_pct")
            if isinstance(oos, (int, float)) and (best is None or oos > best[0]):
                best = (float(oos), sym, ad, s.get("oos_net_pct"))
    maker = _oku(MAKER_REPORT).get("sonuclar") or {}
    maker_ozet = {
        "btc_maker": (maker.get("BTCUSDT") or {}).get("maker", {}).get("toplam"),
        "btc_taker": (maker.get("BTCUSDT") or {}).get("taker", {}).get("toplam"),
        "eth_maker": (maker.get("ETHUSDT") or {}).get("maker", {}).get("toplam"),
        "eth_taker": (maker.get("ETHUSDT") or {}).get("taker", {}).get("toplam"),
    }
    varyant = _oku(VARIANT_REPORT).get("sonuclar") or {}
    varyant_en_iyi = None
    for sym, satirlar in varyant.items():
        if satirlar:
            en = satirlar[0]
            if varyant_en_iyi is None or (en.get("toplam") or 0) > (
                    varyant_en_iyi.get("toplam") or 0):
                varyant_en_iyi = {**en, "symbol": sym}
    dca = _oku(DCA_REPORT).get("sonuclar") or {}
    dca_en_iyi = None
    for anahtar, satirlar in dca.items():
        if satirlar:
            en = satirlar[0]
            if dca_en_iyi is None or (en.get("toplam") or 0) > (
                    dca_en_iyi.get("toplam") or 0):
                dca_en_iyi = {**en, "olcum": anahtar}
    return {
        "ok": all(k.get("ok") for k in kosular),
        "verdict": "ONERI",
        "live_allowed": False,
        "kosular": kosular,
        "en_iyi_alfa": {
            "excess_vs_bh_pct": best[0], "symbol": best[1],
            "strategy": best[2], "oos_net_pct": best[3],
        } if best else None,
        "maker_ozet": maker_ozet,
        "varyant_en_iyi": varyant_en_iyi,
        "dca_en_iyi": dca_en_iyi,
        "bootstrap": {
            sym: {
                "n": s.get("n"), "ort_pct": s.get("ort_pct"),
                "ci95": [s.get("ci95_alt"), s.get("ci95_ust")],
                "p_pozitif": s.get("p_ortalama_pozitif"),
            }
            for sym, s in (_oku(BOOTSTRAP_REPORT).get("sonuclar") or {}).items()
            if isinstance(s, dict) and "n" in s
        },
        # BIST yalnız bu gece taramasına dahil edildiyse okunur (testlerde sızma yok).
        "bist": _oku(BIST_REPORT) if "bist" in SCRIPTS else {},
        "tarih": data.get("tarih"),
    }
