"""A.4 — Kaos testleri: kilitli dosya, disk dolu/OSError, yarım JSON, saat
sıçraması, bozuk config, eşzamanlı yazma, izin hatası, 10 MB dev satır.
Mevcut kod yolları çağrılır; hiçbir gerçek emir/servis/ağ kullanılmaz."""
from __future__ import annotations

import json
import pathlib
import sys
import threading
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import config_sema, emir_defteri, log_store, ret_gunlugu, state_store, takilma_uyarisi  # noqa: E402


def test_kilitli_dosya_yazma_false(tmp_path, monkeypatch):
    p = tmp_path / "a.jsonl"
    p.write_text('{"a":1}\n', encoding="utf-8")

    def kilit(*a, **k):
        raise PermissionError("dosya başka süreçte kilitli")

    monkeypatch.setattr(pathlib.Path, "open", kilit)
    assert log_store.append(p, {"a": 2}) is False


def test_disk_dolu_oserror_false(tmp_path, monkeypatch):
    p = tmp_path / "a.jsonl"

    def dolu(self, *a, **k):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(pathlib.Path, "open", dolu)
    assert log_store.append(p, {"a": 2}) is False
    assert pathlib.Path.read_bytes is not None


def test_yarim_json_satiri_atlanir(tmp_path):
    p = tmp_path / "b.jsonl"
    p.write_text('{"a":1}\n{"yarim": \n{"a":3}\n', encoding="utf-8")
    s = log_store.read_with_stats(p)
    assert len(s["rows"]) == 2 and s["atlanan"] == 1
    q = tmp_path / "pending.jsonl"
    q.write_text('{"key":"k1","state":"gonderildi"}\n{"key":"k2"\n', encoding="utf-8")
    assert len(emir_defteri.kayitlar(q)) == 1
    # ret günlüğü de bozuk satırda çökmez
    (tmp_path / "r.jsonl").write_text('{"neden":"diger"}' + chr(10) + '{bozuk' + chr(10), encoding="utf-8")
    assert len(ret_gunlugu._oku(tmp_path / "r.jsonl")) == 1


def test_saat_sicramasi_cokertmez(tmp_path):
    k = tmp_path / "koruma.json"
    k.write_text(json.dumps({"tur": 5, "at": time.time() + 9999}), encoding="utf-8")
    r = takilma_uyarisi.durum(k, esik_sn=120, simdi=time.time())
    assert r["yas_sn"] == 0.0 and isinstance(r["uyari"], bool)
    r2 = takilma_uyarisi.durum(k, esik_sn=120, simdi=0)
    assert r2["yas_sn"] == 0.0
    assert takilma_uyarisi.durum(tmp_path / "yok.json", esik_sn=120)["uyari"] is True


def test_bozuk_config_fail_closed(tmp_path):
    c = tmp_path / "config.yaml"
    c.write_text("risk: [bozuk\n  :::", encoding="utf-8")
    veri, hata = config_sema.oku(c)
    assert veri == {} and hata and "YAML" in hata
    assert takilma_uyarisi.esik_oku(c) == takilma_uyarisi.ESIK_SN
    d = config_sema.dogrula({"risk": "metin"})
    assert d["ok"] is False and d["hatalar"]


def test_eszamanli_yazma_kayipsiz(tmp_path):
    p = tmp_path / "c.jsonl"
    n = 40

    def isci(i):
        assert log_store.append(p, {"i": i, "metin": "x" * 50}) is True

    ts = [threading.Thread(target=isci, args=(i,)) for i in range(n)]
    for t in ts:
        t.start()
    for t in ts:
        t.join()
    s = log_store.read_with_stats(p, limit=100)
    assert s["atlanan"] == 0 and len(s["rows"]) == n
    assert sorted(r["i"] for r in s["rows"]) == list(range(n))


def test_izin_hatasi_atomik_yazim_temiz(tmp_path, monkeypatch):
    p = tmp_path / "state.json"
    p.write_text('{"eski": true}', encoding="utf-8")
    monkeypatch.setattr(state_store.os, "replace", lambda a, b: (_ for _ in ()).throw(PermissionError("izin")))
    with pytest.raises(PermissionError):
        state_store.atomic_write_json(p, {"yeni": True})
    assert json.loads(p.read_text(encoding="utf-8")) == {"eski": True}
    assert list(tmp_path.glob("*.tmp")) == []
    assert state_store.read_json(p) == {"eski": True}
    assert state_store.read_json(tmp_path / "bozuk.json", {"d": 1}) == {"d": 1}


def test_10mb_dev_satir_cokertmez(tmp_path):
    p = tmp_path / "dev.jsonl"
    p.write_bytes(b'{"buyuk":"' + b"a" * (10 * 1024 * 1024) + b'"}\n{"kucuk":1}\n')
    s = log_store.read_with_stats(p, limit=5)
    assert s["atlanan"] == 1 and s["rows"] == [{"kucuk": 1}]
    # dev bozuk satır da yalnız kendini kaybettirir
    q = tmp_path / "xc.jsonl"
    q.write_bytes(b"x" * (10 * 1024 * 1024) + b'\n{"ok":true}\n')
    s2 = log_store.read_with_stats(q)
    assert s2["atlanan"] == 1 and s2["rows"] == [{"ok": True}]


def test_kilac_yoksa_log_yazilamaz(tmp_path):
    # Hedef bir dosya olduğunda klasör oluşturulamaz → OSError → False
    engel = tmp_path / "engel"
    engel.write_text("dosya", encoding="utf-8")
    assert log_store.append(engel / "alt" / "x.jsonl", {"a": 1}) is False
