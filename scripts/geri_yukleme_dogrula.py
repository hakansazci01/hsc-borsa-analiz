"""3.4 — Geri yükleme doğrulama: config, kasa, defter, klasörler, izinler. Onarım YAPMAZ.
Çıkış kodu: 0 = tüm zorunlu kontroller geçti, 1 = en az bir sorun."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
GEREKLI_KLASORLER = ("users", "scripts", "docs", "app_pages")


def _config_gecerli(p: Path) -> tuple[bool, str]:
    if not p.exists():
        return False, "config.yaml yok"
    try:
        import yaml
        d = yaml.safe_load(p.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            return False, "config kök nesne değil"
        if "risk" not in d and "guards" not in d:
            return False, "zorunlu bölüm yok (risk/guards)"
        return True, "geçerli"
    except Exception as exc:
        return False, f"okunamadı: {type(exc).__name__}"


def _kasa_dogrula(kok: Path, parola: str | None) -> tuple[bool, str]:
    zarf = kok / "users" / "backups"
    adaylar = sorted(zarf.glob("*/secrets.enc")) if zarf.exists() else []
    if not adaylar and (kok / "users" / "secrets.enc").exists():
        adaylar = [kok / "users" / "secrets.enc"]
    if not adaylar:
        return True, "kasa yok (atlandı)"
    if parola is None or parola == "":
        return True, "çözülemedi: parola yok"
    try:
        from ui import backup_crypto as bc
        z = adaylar[-1]
        duz = bc.zarf_ac(z.read_bytes(), parola, baglam=z.parent.name)
        json.loads(duz.decode("utf-8"))
        return True, "çözüldü"
    except Exception as exc:
        return False, f"çözülemedi: {type(exc).__name__}"


def _defter_dogrula(kok: Path) -> tuple[bool, str, int]:
    adaylar = [kok / "users" / "decision_ledger.jsonl",
               kok / "users" / "olasilik_motor_ledger.jsonl"]
    mevcut = [p for p in adaylar if p.exists()]
    if not mevcut:
        return False, "defter bulunamadı", 0
    satir = 0
    for p in mevcut:
        try:
            for s in p.read_text(encoding="utf-8").splitlines():
                if not s.strip():
                    continue
                json.loads(s)
                satir += 1
        except Exception as exc:
            return False, f"defter okunamadı ({p.name}): {type(exc).__name__}", satir
    return True, "okunabilir", satir


def _izinler(kok: Path) -> tuple[bool, str]:
    eksik = [d for d in GEREKLI_KLASORLER if not (kok / d).is_dir()]
    if eksik:
        return False, "eksik klasör: " + ", ".join(eksik)
    # yazma izni sınaması dosya oluşturmadan os.access ile
    import os
    yazilamaz = [d for d in GEREKLI_KLASORLER if not os.access(kok / d, os.W_OK)]
    if yazilamaz:
        return False, "yazma izni yok: " + ", ".join(yazilamaz)
    return True, "tamam"


def dogrula(klasor: str | Path, parola: str | None = None) -> dict[str, Any]:
    kok = Path(klasor)
    cfg_ok, cfg_m = _config_gecerli(kok / "config.yaml")
    kasa_ok, kasa_m = _kasa_dogrula(kok, parola)
    def_ok, def_m, satir = _defter_dogrula(kok)
    iz_ok, iz_m = _izinler(kok)
    kontroller = {
        "config": {"ok": cfg_ok, "mesaj": cfg_m},
        "kasa": {"ok": kasa_ok, "mesaj": kasa_m},
        "defter": {"ok": def_ok, "mesaj": f"{def_m} ({satir} satır)"},
        "klasorler_izinler": {"ok": iz_ok, "mesaj": iz_m},
    }
    basarili = all(k["ok"] for k in kontroller.values())
    return {"basarili": basarili, "hedef": str(kok), "kontroller": kontroller,
            "defter_satir": satir}


def ozet_metni(r: dict[str, Any]) -> str:
    s = [f"Geri yükleme doğrulama — {r['hedef']}",
         f"Sonuç: {'GEÇTİ' if r['basarili'] else 'BAŞARISIZ'}"]
    for ad, k in r["kontroller"].items():
        s.append(f"- {ad}: {'OK' if k['ok'] else 'HATA'} — {k['mesaj']}")
    return "\n".join(s)


def main(argv: list[str] | None = None) -> int:
    import os
    argv = sys.argv[1:] if argv is None else argv
    if not argv:
        print("kullanım: geri_yukleme_dogrula.py <hedef_klasor>")
        return 1
    parola = os.environ.get("HSC_YEDEK_PAROLA") or None
    r = dogrula(argv[0], parola)
    print(ozet_metni(r))
    return 0 if r["basarili"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
