"""B.2 — Ağ durumu kartı: dinlenen portlar, 0.0.0.0 uyarısı, ölçülemedi."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import ag_durumu as ag  # noqa: E402


class _L:
    def __init__(self, ip, port):
        self.ip, self.port = ip, port


class _C:
    def __init__(self, ip, port, pid=1):
        self.laddr, self.pid = _L(ip, port), pid


def test_dinlenen_portlar_listelenir():
    r = ag.dinlenenler(lambda: [_C("127.0.0.1", 8501, 10), _C("127.0.0.1", 8010, 11)])
    assert r["olculemedi"] is False
    assert [(d["adres"], d["port"]) for d in r["dinlenenler"]] == [
        ("127.0.0.1", 8010), ("127.0.0.1", 8501)]
    assert r["uyari"] == "" and r["acik_adresler"] == []


def test_0000_uyarisi_ve_ipv6():
    r = ag.dinlenenler(lambda: [_C("0.0.0.0", 8010), _C("::", 5000), _C("127.0.0.1", 8501)])
    assert len(r["acik_adresler"]) == 2
    assert "0.0.0.0" in r["uyari"] and "127.0.0.1" in r["uyari"]


def test_kaynak_hata_olculemedi():
    def patlat():
        raise PermissionError("erişim yok")
    r = ag.dinlenenler(patlat)
    assert r["olculemedi"] is True and r["dinlenenler"] == []
    assert "ölçülemedi" in r["mesaj"].lower()


def test_bozuk_kayit_atlanir():
    r = ag.dinlenenler(lambda: [object(), {"laddr": None}, _C("127.0.0.1", 8501)])
    assert len(r["dinlenenler"]) == 1 and r["olculemedi"] is False


def test_panel_apptest_ag_karti():
    from streamlit.testing.v1 import AppTest

    a = AppTest.from_file(
        str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Ağ durumu" in str(x.value) for x in a.subheader)
