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


def main() -> None:
    # Gomuluy kaynaklarin yolu
    root = resource_path(".")
    app = resource_path("streamlit_app.py")

    # Calisma dizinini ayarla (config.yaml ve users/ icin)
    os.chdir(root)
    sys.path.insert(0, str(root))

    from streamlit.web.cli import main as streamlit_main

    sys.argv = [
        "streamlit", "run", str(app),
        "--server.port", "8501",
        "--server.address", "127.0.0.1",
        "--server.headless", "true",
        "--browser.gatherUsageStats", "false",
    ]
    # Masaüstü cihaz kimliği: tarayıcı otomatik açılmazsa kullanıcı bağlantıyı
    # ?device=masaustu ile açar; aşağıda yerel tarayıcıyı da o adresle açıyoruz.
    import webbrowser
    webbrowser.open("http://127.0.0.1:8501/?device=masaustu")
    streamlit_main()


if __name__ == "__main__":
    main()
