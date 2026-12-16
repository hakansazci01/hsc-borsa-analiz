"""Mobil bağlantı linki üreticisi testleri (ağ yok)."""
from __future__ import annotations

from scripts.mobil_bagla import baglanti_linki, disari_linki, usb_linki


def test_usb_linki():
    link = usb_linki()
    assert link.startswith("hsc://borsa/connect?")
    assert "host=127.0.0.1" in link and "port=18010" in link
    assert "ui=127.0.0.1%3A18501" in link
    assert "scheme=https" not in link


def test_disari_linki_https():
    link = disari_linki("ornek-abc.trycloudflare.com",
                        "panel-xyz.trycloudflare.com:443")
    assert "port=443" in link and "scheme=https" in link
    assert "host=ornek-abc.trycloudflare.com" in link
    assert "ui=panel-xyz.trycloudflare.com%3A443" in link


def test_link_bicimi():
    link = baglanti_linki("sunucu", 9000, auto=False)
    assert link == "hsc://borsa/connect?host=sunucu&port=9000&auto=false"
