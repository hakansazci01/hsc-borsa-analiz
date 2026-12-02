# -*- coding: utf-8 -*-
"""::DEV133 — teslim öncesi bütünlük taraması (salt okunur kanıt)."""
from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_no_temporary_qa_files_or_accounts():
    temps = [p.name for p in ROOT.glob("_*") if p.is_file()]
    assert not temps, f"geçici dosyalar kaldı: {temps}"
    from ui import auth

    qa = [u for u in auth._load_accounts() if str(u).startswith("qa_")]
    assert not qa, f"test hesapları kaldı: {qa}"


def test_state_json_is_valid():
    data = json.loads((ROOT / ".ai_orchestrator" / "SISTEM_DURUMU.json")
                      .read_text(encoding="utf-8"))
    rules = data["hard_rules"]
    assert rules["paper_only"] is True
    assert rules["live_allowed"] is False
    assert rules["verdict"] == "NO-GO"
    assert isinstance(data.get("completed_tasks"), list)


def test_no_hardcoded_secret_patterns():
    pattern = re.compile(
        r"sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|Bearer\s+[A-Za-z0-9._-]{30,}")
    files = list((ROOT / "ui").glob("*.py")) + list(
        (ROOT / "backend" / "app").glob("*.py")) + [ROOT / "streamlit_app.py"]
    for path in files:
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        assert not pattern.search(text), f"olası gizli anahtar: {path.name}"


def test_root_cause_log_is_contiguous():
    text = (ROOT / "HATA_VE_DENETIM_LOGU.md").read_text(encoding="utf-8")
    nums = [int(n) for n in re.findall(r"^\|\s*(\d+)\s*\|", text, re.M)]
    assert nums, "kök neden günlüğü boş"
    assert len(nums) == len(set(nums)), "tekrar eden kök neden numarası"
    assert set(nums) == set(range(min(nums), max(nums) + 1)), "eksik numara"
    rows = [line for line in text.splitlines()
            if line.startswith("| ") and line[2:3].isdigit()]
    assert all("✅" in row for row in rows), "çözülmemiş kök neden kaydı"


def test_status_sync_reads_real_verification():
    src = (ROOT / "sync_durum.py").read_text(encoding="utf-8")
    assert "dogrulama.json" in src
    assert "all_pass" in src
    assert "replay_fingerprint.record()" in src
    assert "qa_endpoints" in src and "QA_TARAMASI_RAPORU.md" in src  # ::DEV163


def test_android_webview_parity_artifacts():
    for name in ("full_ui_screen.dart", "main.dart", "core/mobile_auth.dart"):
        assert (ROOT / "app" / "lib" / name).exists(), f"eksik WebView kaynağı: {name}"
    apk = Path(r"C:\Users\hakan\Desktop\HSC_APP_PAKETI\Android\Flutter"
               r"\HSC_Borsa_Analiz_Flutter.apk")
    assert apk.exists() and apk.stat().st_size > 1_000_000


def test_delivery_artifacts_are_current():
    exe = ROOT / "dist_windows" / "HSC_Borsa_Analiz.exe"
    if exe.exists():
        from PyInstaller.archive.readers import CArchiveReader

        embedded = CArchiveReader(str(exe)).extract("streamlit_app.py")
        assert embedded == (ROOT / "streamlit_app.py").read_bytes()
    zpath = ROOT / "DENETIM_PAKETI.zip"
    assert zpath.exists()
    with zipfile.ZipFile(zpath) as zf:
        names = {Path(n).name for n in zf.namelist()}
    for needed in ("93_SISTEM_DURUMU.json", "102_alert_feed.py",
                   "116_dogrula.py", "125_hazirla_denetim_paketi.ps1"):
        assert needed in names
