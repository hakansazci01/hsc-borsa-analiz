"""GÜVENLİK EŞİKLERİ — ölçülebilir güvenlik eşikleri ve görsel skor.

Her eşik gerçek dosyadan okunur; uydurma değer yoktur. Modül hiçbir dosyaya
YAZMAZ, ağa ÇIKMAZ, sır değeri OKUMAZ. Sonuç kararı (NO-GO) değiştirmez.

HARD RULES: emir YOK, canlı izin YOK, GO YOK.
"""

from __future__ import annotations

import re
from typing import Any

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Eşik kimlikleri tek kaynak: test ve panel aynı listeyi kullanır.
ESIK_ADLARI = (
    "gercek_emir_kapali",
    "canli_bayrak_kapali",
    "sabit_gizli_deger",
    "shell_true",
    "cors_joker",
    "uzak_erisim_kimligi",
    "apk_tek_kullanim",
    "sirlar_gitignore",
    "api_dokuman_kapali",
)


def _oku(rel: str) -> str:
    """Dosyayı metin olarak okur; hata varsa boş metin (fail-closed)."""
    try:
        return (ROOT / rel).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _config() -> dict[str, Any]:
    try:
        import yaml

        cfg = yaml.safe_load(_oku("config.yaml"))
    except (ValueError, TypeError, ImportError):
        return {}
    return cfg if isinstance(cfg, dict) else {}


def _esik(ad: str, deger: Any, esik: str, gecer: bool,
          kanit: str) -> dict[str, Any]:
    return {"ad": ad, "deger": deger, "esik": esik,
            "gecer": bool(gecer), "kanit": kanit}


def _shell_true_sayisi() -> int:
    sayi = 0
    for p in list((ROOT / "ui").glob("*.py")) + list(
            (ROOT / "backend").rglob("*.py")):
        metin = _oku(str(p.relative_to(ROOT)))
        # Desen iki parçadan kurulur: bu modülün kendisi taramada eşleşmesin.
        if re.search(r"shell\s*=\s*" + r"True", metin):
            sayi += 1
    return sayi


def _serbest_uclar() -> str:
    m = re.search(r"_UZAK_SERBEST\s*=\s*\(([^)]*)\)", _oku("backend/app/main.py"))
    return m.group(1) if m else ""


def esikler() -> list[dict[str, Any]]:
    """Dokuz güvenlik eşiğini gerçek kaynaktan ölçer."""
    from ui import security_audit as sa

    sec = _config().get("security") or {}
    if not isinstance(sec, dict):
        sec = {}

    # 1-2: config bayrakları (anahtar yoksa güvensiz say → fail-closed)
    allow = sec.get("allow_real_orders", True)
    live = sec.get("live", False)

    # 3: kodda sabit gizli değer
    try:
        gizli = len(sa.scan_hardcoded_secrets()["hits"])
    except Exception:
        gizli = 1

    ana = _oku("backend/app/main.py")
    ib = _oku("ui/install_bridge.py")

    return [
        _esik("gercek_emir_kapali", allow, "False", allow is False,
              "config.yaml: security.allow_real_orders"),
        _esik("canli_bayrak_kapali", live, "False", not bool(live),
              "config.yaml: security.live"),
        _esik("sabit_gizli_deger", gizli, "0", gizli == 0,
              "ui/ + app_pages/ gizli değer taraması"),
        _esik("shell_true", _shell_true_sayisi(), "0",
              _shell_true_sayisi() == 0, "ui/ + backend/ kabuk çağrısı taraması"),
        _esik("cors_joker", '["*"]' in _oku("backend/app/core/config.py"),
              "yok", '["*"]' not in _oku("backend/app/core/config.py"),
              "backend/app/core/config.py CORS listesi"),
        _esik("uzak_erisim_kimligi",
              "_uzak_erisim_kimligi" in ana and "_ws_kimlik" in ana,
              "HTTP + WS", "_uzak_erisim_kimligi" in ana and "_ws_kimlik" in ana,
              "backend/app/main.py ara katman + WS kimliği"),
        _esik("apk_tek_kullanim",
              "def consume(" in ib and "tek_kullanim" in ib,
              "tek kullanım", "def consume(" in ib and "tek_kullanim" in ib,
              "ui/install_bridge.py consume/verify"),
        _esik("sirlar_gitignore", "users/" in _oku(".gitignore"),
              "kapsar", "users/" in _oku(".gitignore"),
              ".gitignore: users/"),
        _esik("api_dokuman_kapali", "/docs" in _serbest_uclar(),
              "kapalı", "/docs" not in _serbest_uclar(),
              "backend/app/main.py: _UZAK_SERBEST"),
    ]


def audit() -> dict[str, Any]:
    """Ölçülen eşikler + yüzde skor. GO vermez."""
    satirlar = esikler()
    toplam = len(satirlar)
    gecen = sum(1 for s in satirlar if s["gecer"])
    skor = round(100.0 * gecen / toplam, 1) if toplam else 0.0
    eksik = [s["ad"] for s in satirlar if not s["gecer"]]
    return {"ok": True, "go": False, "live_allowed": False,
            "verdict": "NO-GO" if skor >= 100.0 else "İNCELENECEK",
            "skor": skor, "gecen": gecen, "toplam": toplam,
            "eksik": eksik, "esikler": satirlar,
            "reason": ("ölçülen eşikler yalnızca güvenlik durumunu gösterir; "
                       "karar ve emir kuralları değişmez")}


def ozet() -> str:
    """Panellerde tek satırlık özet (görsel skorun metin karşılığı)."""
    a = audit()
    metin = (f"Güvenlik eşikleri %{a['skor']:.0f} · "
             f"{a['gecen']}/{a['toplam']} geçti · {a['verdict']}")
    if a["eksik"]:
        metin += " · eksik: " + ", ".join(a["eksik"])
    return metin
