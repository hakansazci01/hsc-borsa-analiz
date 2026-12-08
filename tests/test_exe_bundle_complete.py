"""::DEV117 — EXE paketi EKSIKSIZ mi?

Kök neden: PyInstaller spec'i Streamlit'in `static/` verisini ve ui/*.py
içindeki üçüncü parti importları paketlemiyordu. Sonuç: EXE açılıyor,
Streamlit kendini geliştirme modunda sanıyor
(`RuntimeError: server.port does not work when global.developmentMode is true`)
ve sunucu hiç başlamıyordu. `console=False` olduğu için hata görünmüyordu.

Bu test hem derleme tanımlarını hem de (varsa) üretilen EXE'nin içeriğini
kontrol eder; böylece aynı hata sessizce geri dönemez.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPEC = ROOT / "HSC_Borsa_Analiz.spec"
PS1 = ROOT / "build_windows_exe.ps1"
EXE = ROOT / "dist_windows" / "HSC_Borsa_Analiz.exe"

GEREKLI_IMPORTLAR = (
    "altair", "borsapy", "croniter", "dotenv", "jsonschema",
    "matplotlib", "psutil", "requests", "websocket", "yfinance",
)


def test_spec_bundles_streamlit_static_data():
    text = SPEC.read_text(encoding="utf-8")
    # collect_all('streamlit') collect_data_files'in üst kümesidir (veri +
    # ikili + alt modüller); iki biçim de static/ paketlediğini doğrular.
    assert (
        'collect_data_files("streamlit")' in text
        or "collect_data_files('streamlit')" in text
        or 'collect_all("streamlit")' in text
        or "collect_all('streamlit')" in text
    ), "spec Streamlit static/ verisini paketlemiyor; sunucu açılmaz"
    assert 'copy_metadata("streamlit")' in text or "copy_metadata" in text


def test_spec_declares_ui_third_party_imports():
    text = SPEC.read_text(encoding="utf-8")
    eksik = [
        m for m in GEREKLI_IMPORTLAR
        if f'"{m}"' not in text and f"'{m}'" not in text
    ]
    assert not eksik, f"spec şu importları içermiyor: {eksik}"


def test_build_script_matches_spec():
    text = PS1.read_text(encoding="utf-8")
    assert "--collect-all" in text and "streamlit" in text
    assert "--copy-metadata" in text
    eksik = [m for m in GEREKLI_IMPORTLAR if f'"{m}"' not in text]
    assert not eksik, f"derleme betiği şu importları içermiyor: {eksik}"
    # test_exe_entry_embedded.py bu iki izi arıyor
    assert "--add-data" in text


def test_spec_collects_streamlit_submodules():
    """::DEV120 — dinamik import edilen alt modüller eksik kalırsa sayfa çöker."""
    text = SPEC.read_text(encoding="utf-8")
    # collect_all('streamlit') alt modülleri hiddenimports olarak toplar;
    # collect_submodules(...) da aynı işi ayrıca yapar — ikisi de geçerli.
    assert (
        'collect_submodules("streamlit")' in text
        or "collect_submodules('streamlit')" in text
        or "collect_all('streamlit')" in text
        or 'collect_all("streamlit")' in text
    ), (
        "spec Streamlit alt modüllerini toplamıyor; "
        "streamlit.runtime.scriptrunner.magic_funcs bulunamaz"
    )


def test_built_exe_contains_streamlit_static():
    if not EXE.exists():
        return  # derleme yapılmamış ortamda atlanır (bilgi)
    from PyInstaller.archive.readers import CArchiveReader

    reader = CArchiveReader(str(EXE))
    # PyInstaller sürümüne göre toc girdileri str ya da tuple olabilir.
    names = [str(e).replace("\\", "/") for e in reader.toc]
    assert any(n.endswith("streamlit/static/index.html") for n in names), (
        "EXE içinde streamlit/static yok — sunucu başlamaz (DEV117)"
    )


def test_launcher_disables_development_mode():
    """::DEV118 — frozen ortamda Streamlit dev moda düşerse sunucu açılmaz."""
    text = (ROOT / "desktop_launcher.py").read_text(encoding="utf-8")
    assert "STREAMLIT_GLOBAL_DEVELOPMENT_MODE" in text, (
        "launcher frozen ortamda global.developmentMode=false yapmıyor; "
        "sunucu --server.port yüzünden açılmaz"
    )


def test_spec_bundles_assets_for_logo():
    """streamlit_app.py her sayfada st.logo("assets/logo.png") çağırıyor."""
    spec = SPEC.read_text(encoding="utf-8")
    ps1 = PS1.read_text(encoding="utf-8")
    assert (
        '"/assets", "assets"' in spec
        or "assets', 'assets'" in spec
        or 'assets", "assets"' in spec
    ), "spec assets/ klasörünü paketlemiyor"
    assert "assets;assets" in ps1, "derleme betiği assets/ klasörünü paketlemiyor"


def test_launcher_keeps_user_data_outside_meipass():
    """::DEV119 — onefile _MEI klasörü silinir; users/ kalıcı olmalı."""
    text = (ROOT / "desktop_launcher.py").read_text(encoding="utf-8")
    assert "mklink" in text and "LOCALAPPDATA" in text, (
        "launcher kalıcı users/ bağlantısı kurmuyor; hesap/ayarlar her "
        "kapanışta silinir"
    )
