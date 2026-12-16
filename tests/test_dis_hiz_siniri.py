"""B.6 — Dış istek hız sınırı ve 429/Retry-After (sahte saat/istemci, bekleme yok)."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui.dis_hiz_siniri import DisIstekSiniri  # noqa: E402


class _Saat:
    def __init__(self):
        self.t = 1000.0

    def __call__(self):
        return self.t


def test_limit_ve_pencere_sifirlanmasi():
    s = _Saat()
    h = DisIstekSiniri(limit=2, pencere_sn=60, simdi_fn=s)
    assert h.izin_ver()["izin"] is True
    assert h.izin_ver()["izin"] is True
    r = h.izin_ver()
    assert r["izin"] is False and r["neden"] == "hiz_siniri" and r["retry_after"] == 60.0
    s.t += 61
    assert h.izin_ver()["izin"] is True


def test_429_retry_after_blokesi_ve_sonra_acilir():
    s = _Saat()
    h = DisIstekSiniri(limit=10, pencere_sn=60, simdi_fn=s)
    r = h.yanit_isle(429, {"Retry-After": "30"})
    assert r["ok"] is False and r["bloke"] is True and r["retry_after"] == 30.0
    b = h.izin_ver()
    assert b["izin"] is False and b["neden"] == "429_bloke" and b["retry_after"] == 30.0
    s.t += 30.5
    assert h.izin_ver()["izin"] is True


def test_429_header_yoksa_varsayilan_bekleme():
    s = _Saat()
    h = DisIstekSiniri(limit=5, pencere_sn=60, varsayilan_retry_sn=7.0, simdi_fn=s)
    r = h.yanit_isle(429, {})
    assert r["retry_after"] == 7.0
    r2 = h.yanit_isle(429, {"Retry-After": "bozuk"})
    assert r2["retry_after"] == 7.0


def test_sahte_istemci_429_gonderilmez_tekrar_denenmez():
    s = _Saat()
    h = DisIstekSiniri(limit=10, pencere_sn=60, simdi_fn=s)
    cagri = []

    class Hata(Exception):
        code = 429
        headers = {"Retry-After": "12"}

    def istemci():
        cagri.append(1)
        raise Hata("rate limit")

    r = h.istek_yap(istemci)
    assert r["ok"] is False and r["retry_after"] == 12.0 and len(cagri) == 1
    r2 = h.istek_yap(istemci)
    assert r2["ok"] is False and r2["gonderilmedi"] is True and len(cagri) == 1


def test_basarili_istek_ve_200_yaniti():
    s = _Saat()
    h = DisIstekSiniri(limit=10, pencere_sn=60, simdi_fn=s)
    r = h.istek_yap(lambda: {"status": 200, "headers": {}})
    assert r["ok"] is True and r["gonderilmedi"] is False
    r2 = h.istek_yap(lambda: {"status": 503, "headers": {"Retry-After": "3"}})
    assert r2["ok"] is False and r2["retry_after"] == 3.0
