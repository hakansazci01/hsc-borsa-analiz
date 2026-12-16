"""Sır tarayıcı: sahte sır yakalama, temiz kod, istisna yollar, çıktı sızdırmama."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import sir_tara as st  # noqa: E402


def _yaz(p: pathlib.Path, metin: str) -> pathlib.Path:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(metin, encoding="utf-8")
    return p


def test_sahte_parola_yakalanir(tmp_path):
    p = _yaz(tmp_path / "a.py", 'PAROLA = "cok-gizli-123"\n')
    b = st.tara(tmp_path, [p])
    assert any(x["tur"] == "parola_atama" for x in b)
    assert all("cok-gizli-123" not in str(x) for x in b)  # sır çıktıda yok


def test_sahte_api_key_yakalanir(tmp_path):
    p = _yaz(tmp_path / "b.py", 'api_key = "ABCDEF1234567890XYZ"\n')
    assert any(x["tur"] == "api_key" for x in st.tara(tmp_path, [p]))


def test_temiz_kodda_bulgu_yok(tmp_path):
    p = _yaz(tmp_path / "c.py", "def topla(a, b):\n    return a + b\n")
    assert st.tara(tmp_path, [p]) == []


def test_istisna_yollar_atlanir(tmp_path):
    p1 = _yaz(tmp_path / "users" / "x.py", 'password = "gizli-123456"\n')
    p2 = _yaz(tmp_path / "keys" / "x.pem", "-----BEGIN PRIVATE KEY-----\n")
    p3 = _yaz(tmp_path / "veri.enc", 'password = "gizli-123456"\n')
    assert st.tara(tmp_path, [p1, p2, p3]) == []


def test_bos_ve_ikili_dosya_cokmez(tmp_path):
    bos = _yaz(tmp_path / "bos.py", "")
    ikili = tmp_path / "x.bin"
    ikili.write_bytes(b"\x00\x01\x02\xff")
    assert st.tara(tmp_path, [bos, ikili]) == []


def test_gitignore_sir_girisleri_var():
    metin = (ROOT / ".gitignore").read_text(encoding="utf-8")
    # accounts_vault users/ altında olduğu için users/ satırı kapsar.
    for giris in ("secrets.toml", "users/", "keys/"):
        assert giris in metin, giris
