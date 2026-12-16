"""Yedek ikinci kopya: SHA eşleşmesi, uyuşmazlık, .eski ve kaynak yok."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts import yedek_kopyala as yk  # noqa: E402


def _yedek(tmp_path, ad="backup_01", icerik=b"yedek-icerik"):
    d = tmp_path / "yedekler" / ad
    d.mkdir(parents=True)
    f = d / "arsiv.enc"
    f.write_bytes(icerik)
    return tmp_path / "yedekler", f


def test_kopyalama_ve_sha_eslesmesi(tmp_path):
    kaynak, f = _yedek(tmp_path)
    gecmis = tmp_path / "gecmis.jsonl"
    r = yk.kopyala(kaynak, tmp_path / "usb", gecmis=gecmis)
    assert r["ok"] is True and r["eslesti"] is True
    assert (tmp_path / "usb" / f.name).read_bytes() == b"yedek-icerik"
    assert gecmis.read_text(encoding="utf-8").strip()


def test_sha_uyusmazligi_hata_ve_rapor(tmp_path, monkeypatch):
    kaynak, _f = _yedek(tmp_path)
    gecmis = tmp_path / "gecmis.jsonl"

    def _bozuk(src, dst, *a, **kw):
        pathlib.Path(dst).write_bytes(b"baska-icerik")

    monkeypatch.setattr(yk.shutil, "copy2", _bozuk)
    r = yk.kopyala(kaynak, tmp_path / "usb", gecmis=gecmis)
    assert r["ok"] is False and "SHA" in r["reason"]
    assert '"eslesti": false' in gecmis.read_text(encoding="utf-8")


def test_hedefteki_dosya_eski_olarak_saklanir(tmp_path):
    kaynak, f = _yedek(tmp_path)
    hedef = tmp_path / "usb"
    hedef.mkdir()
    (hedef / f.name).write_bytes(b"eski-kopya")
    r = yk.kopyala(kaynak, hedef, gecmis=tmp_path / "g.jsonl")
    assert r["ok"] is True
    assert (hedef / (f.name + ".eski")).read_bytes() == b"eski-kopya"


def test_kaynak_yoksa_turkce_hata(tmp_path):
    r = yk.kopyala(tmp_path / "bos", tmp_path / "usb")
    assert r["ok"] is False and "kaynak yedek dosyası yok" in r["reason"]


def test_ayni_disk_uyarisi(tmp_path):
    kaynak, _f = _yedek(tmp_path)
    r = yk.kopyala(kaynak, tmp_path / "ikinci", gecmis=tmp_path / "g.jsonl")
    assert r["ok"] is True
    if r.get("ayni_disk"):
        assert "aynı diskte" in r["uyari"]
