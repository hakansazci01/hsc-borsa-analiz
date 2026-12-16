"""JSONL dayanıklılığı: yarım satır, bozuk JSON/UTF-8, kilitli dosya, yazma hatası."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import log_store as ls  # noqa: E402


def _yaz(p: pathlib.Path, satirlar: list[str]) -> pathlib.Path:
    p.write_bytes(("\n".join(satirlar)).encode("utf-8"))
    return p


def test_yarim_son_satir_atlanir(tmp_path):
    p = _yaz(tmp_path / "l.jsonl", [json.dumps({"a": 1}), '{"yarim": '])
    assert ls.read(p) == [{"a": 1}]


def test_bozuk_json_atlanir_saglamlar_kalir(tmp_path):
    p = _yaz(tmp_path / "l.jsonl", [json.dumps({"a": 1}), "{bozuk}",
                                    json.dumps({"b": 2})])
    assert ls.read(p) == [{"a": 1}, {"b": 2}]
    s = ls.read_with_stats(p)
    assert s["rows"] == [{"a": 1}, {"b": 2}] and s["atlanan"] == 1


def test_bos_dosya_ve_dosya_yok(tmp_path):
    bos = tmp_path / "bos.jsonl"
    bos.write_text("", encoding="utf-8")
    assert ls.read(bos) == []
    assert ls.read(tmp_path / "yok.jsonl") == []
    s = ls.read_with_stats(tmp_path / "yok.jsonl")
    assert s["rows"] == [] and s["dosya_sayisi"] == 0


def test_bozuk_utf8_tum_gecmisi_kaybettirmez(tmp_path):
    p = tmp_path / "l.jsonl"
    p.write_bytes((json.dumps({"a": 1}) + "\n").encode("utf-8")
                  + b'\xff\xfe bozuk bayt\n'
                  + (json.dumps({"b": 2}) + "\n").encode("utf-8"))
    assert ls.read(p) == [{"a": 1}, {"b": 2}]
    assert ls.read_with_stats(p)["atlanan"] >= 1


def test_karisik_ve_limit(tmp_path):
    satirlar = []
    for i in range(10):
        satirlar.append(json.dumps({"i": i}) if i % 3 else "{bozuk}")
    p = _yaz(tmp_path / "l.jsonl", satirlar)
    son = ls.read(p, limit=3)
    # 0,3,6,9 bozuk; geçerli son üç: 5,7,8
    assert son == [{"i": 5}, {"i": 7}, {"i": 8}]


def test_kilitli_dosya_cokertmez(tmp_path, monkeypatch):
    p = _yaz(tmp_path / "l.jsonl", [json.dumps({"a": 1})])

    def _kilit(*a, **kw):
        raise PermissionError("paylasim ihlali")

    monkeypatch.setattr(pathlib.Path, "read_bytes", _kilit)
    s = ls.read_with_stats(p)
    assert s["rows"] == [] and s["kilitli"] is True


def test_yazma_hatasi_false_doner(tmp_path, monkeypatch):
    def _patla(*a, **kw):
        raise OSError("disk dolu")

    monkeypatch.setattr(pathlib.Path, "open", _patla)
    assert ls.append(tmp_path / "l.jsonl", {"a": 1}) is False


def test_normal_yazma_ve_okuma(tmp_path):
    p = tmp_path / "l.jsonl"
    assert ls.append(p, {"mesaj": "merhaba"}) is True
    assert ls.read(p) == [{"mesaj": "merhaba"}]
