"""HSC Borsa Analiz — Windows tek EXE launcher.

PyInstaller ile paketlenir; Streamlit'i gomuluy app_pages ile baslatir.
CANLI EMIR YOK — salt okunur analiz arayuzu.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def resource_path(relative: str) -> Path:
    """PyInstaller onefile icinde dogru yolu bul."""
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    return base / relative


def _kalici_veri_dizini(root: Path) -> Path:
    """::DEV119 — Frozen EXE'de users/ kalici olsun.

    Onefile modunda uygulama gecici bir _MEI klasorunde calisir; oradaki
    users/ her kapanista silinir (hesaplar, ayarlar, gecmis kaybolur).
    Bu yuzden _MEI/users -> %LOCALAPPDATA%/HSC_Borsa_Analiz/users baglantisi
    kurulur. Baglanti kurulamazsa uygulama yine calisir (veri kalici olmaz).
    """
    if not getattr(sys, "frozen", False):
        return root / "users"
    try:
        from pathlib import Path as _P

        hedef = _P(os.environ.get("LOCALAPPDATA") or _P.home()) / "HSC_Borsa_Analiz" / "users"
        hedef.mkdir(parents=True, exist_ok=True)
        bag = root / "users"
        if bag.exists():
            return bag
        import subprocess

        sonuc = subprocess.run(
            ["cmd", "/c", "mklink", "/J", str(bag), str(hedef)],
            capture_output=True, text=True,
            creationflags=(0x08000000 if os.name == "nt" else 0),
        )
        if sonuc.returncode == 0 and bag.exists():
            return bag
        bag.mkdir(parents=True, exist_ok=True)
        return bag
    except Exception:
        try:
            (root / "users").mkdir(parents=True, exist_ok=True)
        except Exception:
            pass
        return root / "users"


def main() -> None:
    # Gomuluy kaynaklarin yolu
    root = resource_path(".")
    app = resource_path("streamlit_app.py")

    # ::DEV118 — PyInstaller icinde Streamlit kendini "normal kurulmamis" sanip
    # gelistirme moduna geciyor (config.py: "site-packages" not in __file__).
    # Gelistirme modunda --server.port YASAK oldugu icin sunucu hic acilmiyor
    # ve console=False oldugundan hata gorunmuyordu. Asagidaki ayar bunu kapatir;
    # streamlit import edilmeden ONCE yapilmalidir.
    os.environ.setdefault("STREAMLIT_GLOBAL_DEVELOPMENT_MODE", "false")

    # Calisma dizinini ayarla (config.yaml ve users/ icin)
    os.chdir(root)
    sys.path.insert(0, str(root))
    _kalici_veri_dizini(root)

    # ::DEV117 — teshis/paralel calisma icin port disaridan verilebilir.
    # Varsayilan davranis degismez: 8501.
    port = str(os.environ.get("HSC_PORT") or "8501").strip() or "8501"
    url = f"http://127.0.0.1:{port}/?device=masaustu"

    from streamlit.web.cli import main as streamlit_main

    sys.argv = [
        "streamlit", "run", str(app),
        "--server.port", port,
        "--server.address", "127.0.0.1",
        "--server.headless", "true",
        "--browser.gatherUsageStats", "false",
    ]
    # Masaüstü cihaz kimliği: tarayıcı otomatik açılmazsa kullanıcı bağlantıyı
    # ?device=masaustu ile açar; aşağıda yerel tarayıcıyı da o adresle açıyoruz.
    import webbrowser
    if os.environ.get("HSC_NO_BROWSER") != "1":
        webbrowser.open(url)
    streamlit_main()


if __name__ == "__main__":
    main()
