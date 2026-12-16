"""Günlük bakım: log döndürme, tut sınırı, gzip, disk uyarısı, sağlık dry-run."""
from __future__ import annotations

import gzip
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import log_bakim as lb  # noqa: E402


def test_esik_altinda_dondurmez(tmp_path):
    p = tmp_path / "a.log"
    p.write_text("x" * 100, encoding="utf-8")
    r = lb.dondur(p, max_bayt=1000)
    assert r["donduruldu"] is False and p.exists()


def test_esik_asilinca_dondurur_ve_gzip(tmp_path):
    p = tmp_path / "a.log"
    p.write_text("merhaba" * 100, encoding="utf-8")
    r = lb.dondur(p, max_bayt=100, tut=3)
    assert r["donduruldu"] is True and not p.exists()
    arsiv = tmp_path / "a.log.1.gz"
    assert arsiv.exists()
    assert gzip.open(arsiv, "rt", encoding="utf-8").read().startswith("merhaba")


def test_tut_siniri(tmp_path):
    p = tmp_path / "a.log"
    for _ in range(6):
        p.write_text("x" * 500, encoding="utf-8")
        lb.dondur(p, max_bayt=100, tut=3)
    assert sorted(x.name for x in tmp_path.glob("a.log.*.gz")) == [
        "a.log.1.gz", "a.log.2.gz", "a.log.3.gz"]


def test_disk_uyarisi_esik(monkeypatch):
    class K:
        total = 100
        used = 95
        free = 5

    monkeypatch.setattr(lb.shutil, "disk_usage", lambda p: K())
    r = lb.disk_uyarisi(esik_oran=0.10, esik_bayt=1)
    assert r["uyari"] is True and "Disk alanı az" in r["mesaj"]

    class K2:
        total = 100
        used = 10
        free = 90

    monkeypatch.setattr(lb.shutil, "disk_usage", lambda p: K2())
    assert lb.disk_uyarisi(esik_oran=0.10, esik_bayt=1)["uyari"] is False


def test_saglik_dry_run_eksik_portta_eylem_yok(monkeypatch):
    cagri = []
    monkeypatch.setattr(lb, "port_dinliyor", lambda p: False)
    monkeypatch.setattr(lb.subprocess, "run", lambda *a, **k: cagri.append(1))
    r = lb.saglik(dry_run=True)
    assert r["ok"] is False and r["dry_run"] is True
    assert r["eylem"] == [] and cagri == []


def test_saglik_dry_run_degilse_launch_all(monkeypatch):
    cagri = []

    class R:
        returncode = 0

    monkeypatch.setattr(lb, "port_dinliyor", lambda p: False)
    monkeypatch.setattr(lb.subprocess, "run",
                        lambda *a, **k: cagri.append(a[0]) or R())
    r = lb.saglik(dry_run=False)
    assert r["eylem"][0]["komut"] == "launch_all.py"
    assert cagri


def test_bakim_gecici_dizinde(tmp_path):
    (tmp_path / "a.log").write_text("x" * 500, encoding="utf-8")
    r = lb.bakim(tmp_path, ("a.log",), max_bayt=100)
    assert r["dosyalar"][0]["donduruldu"] is True
    assert (tmp_path / "a.log.1.gz").exists()
