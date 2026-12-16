"""Uzun çalışma dayanıklılığı — hızlandırılmış 24 saat simülasyonu.

Geçici klasörde 10.000 koruma turu + 1.000 kapanış + 1.000 bildirim üretir;
bellek zirvesini, dosya boyutlarını/satır sayılarını ve dosya tanıtıcısı
artışını ölçer. Canlı dosyalara dokunmaz (yalnız verilen/geçici kök).
"""
from __future__ import annotations

import argparse
import json
import tempfile
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BELLEK_ESIK = 50 * 1024 * 1024


def fd_sayisi() -> int:
    try:
        import psutil

        p = psutil.Process()
        try:
            return int(p.num_fds())
        except AttributeError:
            return int(p.num_handles())
    except Exception:
        return -1


def satir_sayisi(p: Path) -> int:
    try:
        with p.open("rb") as fh:
            return sum(1 for _ in fh)
    except OSError:
        return 0


def simule(*, tur: int = 10000, kapanis: int = 1000, bildirim: int = 1000,
           kok: Path | str | None = None) -> dict:
    base = (Path(kok) if kok is not None
            else Path(tempfile.mkdtemp(prefix="hsc_uzun_")))
    base.mkdir(parents=True, exist_ok=True)
    koruma = base / "koruma_surucusu.json"
    defter = base / "ledger.jsonl"
    bild = base / "bildirimler.jsonl"
    tracemalloc.start()
    fd0 = fd_sayisi()
    t0 = time.time()
    for i in range(int(tur)):
        if i % 100 == 0:
            koruma.write_text(json.dumps({"tur": i, "at": time.time()}),
                              encoding="utf-8")
    with defter.open("a", encoding="utf-8") as fh:
        for i in range(int(kapanis)):
            fh.write(json.dumps({"i": i, "net_pct": (i % 7) - 3}) + "\n")
    with bild.open("a", encoding="utf-8") as fh:
        for i in range(int(bildirim)):
            fh.write(json.dumps({"i": i, "onem": "uyari"}) + "\n")
    anlik, zirve = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    fd1 = fd_sayisi()
    uyarilar: list[str] = []
    if fd0 >= 0 and fd1 - fd0 > 5:
        uyarilar.append(f"dosya tanitici artisi: {fd0} -> {fd1}")
    if zirve > BELLEK_ESIK:
        uyarilar.append(f"bellek zirvesi {zirve / 1e6:.1f} MB > "
                        f"{BELLEK_ESIK / 1e6:.0f} MB")
    return {"ok": not uyarilar, "kok": str(base),
            "sure_sn": round(time.time() - t0, 2),
            "tur": int(tur), "kapanis": int(kapanis), "bildirim": int(bildirim),
            "defter_satir": satir_sayisi(defter),
            "bildirim_satir": satir_sayisi(bild),
            "boyutlar": {p.name: p.stat().st_size for p in
                         (koruma, defter, bild) if p.exists()},
            "bellek_artis_bayt": int(anlik), "bellek_zirve_bayt": int(zirve),
            "fd_once": fd0, "fd_sonra": fd1, "uyarilar": uyarilar}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Hızlandırılmış uzun çalışma testi")
    ap.add_argument("--tur", type=int, default=10000)
    ap.add_argument("--kapanis", type=int, default=1000)
    ap.add_argument("--bildirim", type=int, default=1000)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = simule(tur=a.tur, kapanis=a.kapanis, bildirim=a.bildirim)
    print(json.dumps(r, ensure_ascii=False, indent=None if a.json else 2))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
