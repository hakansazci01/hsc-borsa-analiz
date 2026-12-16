"""3.3 — Günlük rapor: son 24 saat Markdown, users/gunluk_raporlar/YYYY-MM-DD.md.
Aynı gün günceller; 90 günden eski yalnız kendi klasöründe silinir. Zamanlayıcı yok."""
from __future__ import annotations

import json
import shutil
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
RAPOR_KLASORU = ROOT / "users" / "gunluk_raporlar"
SAKLAMA_GUN = 90


def _jsonl(yol: Path) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    try:
        for s in yol.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(s)
                if isinstance(r, dict):
                    out.append(r)
            except ValueError:
                continue
    except OSError:
        pass
    return out


def _json(yol: Path) -> dict[str, Any]:
    try:
        d = json.loads(yol.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def topla(kok: Path | None = None, simdi: float | None = None) -> dict[str, Any]:
    kok = Path(kok) if kok else ROOT
    an = time.time() if simdi is None else float(simdi)
    kesim = an - 86400
    defter = _jsonl(kok / "users" / "olasilik_motor_ledger.jsonl")
    kapanan = [r for r in defter if str(r.get("side", "")).upper() in ("SAT", "SELL")
               and float(r.get("ts") or 0) >= kesim]
    nedenler: dict[str, int] = {}
    for r in defter:
        if float(r.get("ts") or 0) >= kesim and r.get("reason"):
            k = str(r["reason"])
            nedenler[k] = nedenler.get(k, 0) + 1
    koruma = _json(kok / "users" / "koruma_surucusu.json")
    hata_log = _jsonl(kok / "users" / "error_log.jsonl")
    hata = sum(1 for r in hata_log if float(r.get("ts") or 0) >= kesim and str(r.get("level", "")).lower() == "error")
    uyari = sum(1 for r in hata_log if float(r.get("ts") or 0) >= kesim and str(r.get("level", "")).lower() == "warning")
    yedek = "kayıt yok"
    bk = kok / "users" / "backups"
    if bk.exists():
        klasorler = sorted([p for p in bk.iterdir() if p.is_dir()], key=lambda p: p.stat().st_mtime)
        if klasorler:
            yedek = f"{klasorler[-1].name} ({time.strftime('%Y-%m-%d %H:%M', time.localtime(klasorler[-1].stat().st_mtime))})"
    try:
        du = shutil.disk_usage(kok)
        disk = f"%{(du.used / du.total) * 100:.1f} dolu, {du.free / (1024 ** 3):.1f} GB boş"
    except OSError:
        disk = "ölçülemedi"
    surum = "bilinmiyor"
    try:
        from ui import surum_bilgisi
        b = surum_bilgisi.bilgi()
        surum = f"{b.get('uygulama_surumu') or 'bilinmiyor'} / {b.get('git_commit') or 'bilinmiyor'}"
    except Exception:
        pass
    return {"tarih": time.strftime("%Y-%m-%d", time.localtime(an)), "kapanan": len(kapanan),
            "net_puan": round(sum(float(r.get("net_pct") or 0) for r in kapanan), 4),
            "nedenler": nedenler, "koruma_tur": koruma.get("tur", "kayıt yok"),
            "hata": hata, "uyari": uyari, "yedek": yedek, "disk": disk, "surum": surum}


def markdown(v: dict[str, Any]) -> str:
    neden = ", ".join(f"{k}: {n}" for k, n in sorted(v["nedenler"].items())) or "kayıt yok"
    return "\n".join([
        f"# Günlük rapor — {v['tarih']} (son 24 saat)", "",
        f"- Kapanan işlem: {v['kapanan']} (net puan: {v['net_puan']})",
        f"- Ret nedenleri: {neden}",
        f"- Son koruma turu: {v['koruma_tur']}",
        f"- Hata/uyarı: {v['hata']} / {v['uyari']}",
        f"- Yedek: {v['yedek']}", f"- Disk: {v['disk']}", f"- Sürüm: {v['surum']}", ""])


def eski_raporlari_sil(klasor: Path, simdi: float | None = None, gun: int = SAKLAMA_GUN) -> list[str]:
    an = time.time() if simdi is None else float(simdi)
    silinen: list[str] = []
    if not klasor.exists():
        return silinen
    for p in list(klasor.glob("*.md")):
        if p.parent.resolve() != klasor.resolve():
            continue
        if an - p.stat().st_mtime > gun * 86400:
            p.unlink(missing_ok=True)
            silinen.append(p.name)
    return silinen


def rapor_yaz(kok: Path | None = None, klasor: Path | None = None, simdi: float | None = None) -> Path:
    kok = Path(kok) if kok else ROOT
    hedef_klasor = Path(klasor) if klasor else (kok / "users" / "gunluk_raporlar")
    hedef_klasor.mkdir(parents=True, exist_ok=True)
    v = topla(kok, simdi)
    p = hedef_klasor / f"{v['tarih']}.md"
    p.write_text(markdown(v), encoding="utf-8")
    eski_raporlari_sil(hedef_klasor, simdi)
    return p


if __name__ == "__main__":
    print(rapor_yaz())
