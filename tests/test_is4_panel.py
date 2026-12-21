"""İş 4 — panel açıkları: oturum satırı, Dosya etiketi, rehber 4 dil, kurulum paneli."""
from __future__ import annotations

import json
from pathlib import Path

from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent


def _dil(tmp_path, monkeypatch, dil: str):
    from ui import i18n

    monkeypatch.setattr(i18n, "TERCIH", tmp_path / "dil.json")
    (tmp_path / "dil.json").write_text(json.dumps({"dil": dil}), encoding="utf-8")


def test_oturum_satiri_kullanici_ve_rol_gosterir(tmp_path, monkeypatch):
    from ui import admin_panel, session_persistence as sp

    _dil(tmp_path, monkeypatch, "tr")
    monkeypatch.setattr(admin_panel, "_load_admins", lambda: ["hakan"])
    bilgi = sp.oturum_bilgisi("hakan", guest=False)
    assert bilgi["user"] == "hakan" and bilgi["role"] == "admin"
    assert "**hakan**" in bilgi["text"]
    assert "Rol: Yönetici" in bilgi["text"]
    assert "misafir" not in bilgi["text"].lower()

    misafir = sp.oturum_bilgisi("misafir", guest=True)
    assert misafir["role"] == "misafir"
    assert "Rol: Misafir" in misafir["text"]

    # 4 dilde rol ve kullanıcı adı korunur; ham Türkçe cümle kalmaz.
    for d, beklenen in (("en", "Role: Administrator"), ("de", "Rolle: Administrator"),
                        ("ar", "الدور: المسؤول")):
        _dil(tmp_path, monkeypatch, d)
        metin = sp.oturum_bilgisi("hakan")["text"]
        assert "hakan" in metin and beklenen in metin
        assert "olarak giriş yapıldı" not in metin


def test_giris_misafir_bayragini_temizler():
    src = (ROOT / "streamlit_app.py").read_text(encoding="utf-8")
    # Login ve çıkış yolları guest_read_only bayrağını açıkça sıfırlar.
    assert "st.session_state.user = ad\n                            st.session_state.guest_read_only = False" in src
    assert "st.session_state.guest_read_only = False" in src.split("def _logout", 1)[1].split("def _render_auth", 1)[0]
    # Oturum satırı ortak yardımcıdan gelir; eski sabit misafir metni yok.
    assert '_session.oturum_bilgisi(' in src
    assert "olarak giriş yapıldı · Teknik analiz" not in src


def test_dosya_etiketi_4_dil_tam(tmp_path, monkeypatch):
    from ui import i18n

    anahtar = "Dosya: {p0} · {p1} MB · SHA256 {p2}…"
    beklenen = {"tr": "Dosya:", "en": "File:", "de": "Datei:", "ar": "الملف:"}
    for d, onek in beklenen.items():
        _dil(tmp_path, monkeypatch, d)
        metin = i18n.m(anahtar, p0="app.apk", p1="1.5", p2="abc123")
        assert onek in metin and "app.apk" in metin and "1.5 MB" in metin
    src = (ROOT / "ui" / "mobile_install_panel.py").read_text(encoding="utf-8")
    assert 'f"Dosya:' not in src
    assert 'i18n.m(\n                "Dosya: {p0}' in src


def test_rehber_uzun_metinleri_4_dil_tam():
    from ui import guide_ui, i18n

    adimlar = guide_ui.guide_steps()
    assert len(adimlar) == 8
    # Türkçe kaynakta kalan İngilizce teknik parça yok.
    for _baslik, govde in adimlar:
        assert "watchdog/scheduler" not in govde
    for d in ("en", "de", "ar"):
        for baslik, govde in adimlar:
            tb = i18n.cevir(baslik, d)
            tg = i18n.cevir(govde, d)
            assert tb and tb != baslik, (d, baslik)
            assert tg and tg != govde, (d, baslik)
            assert "Kayıt ol / Giriş yap" not in tb
        # Modal başlığı ve butonları da çevrilir.
        assert i18n.cevir("Adım {p0} / {p1} · {p2}", d, p0=1, p1=8, p2="X") != "Adım {p0} / {p1} · {p2}"
        assert i18n.cevir("← Geri", d) != "← Geri"
        assert i18n.cevir("Kapatmak için düğmeye tekrar tıklayın.", d) != "Kapatmak için düğmeye tekrar tıklayın."
    # Rehber popup satırları da sözlükte.
    src = (ROOT / "ui" / "guide_ui.py").read_text(encoding="utf-8")
    assert 'i18n.m(title)' in src and 'i18n.m(body)' in src
    assert 'i18n.m("← Geri")' in src
    tr_sozluk = i18n.sozluk("tr")
    for parca in ("**Yeniden çalıştır (R):**", "**Kayıt ol:**", "**Verileriniz:**"):
        anahtarlar = [k for k in tr_sozluk if k.startswith(parca)]
        assert anahtarlar, parca
        for k in anahtarlar:
            for d in ("en", "de", "ar"):
                assert i18n.cevir(k, d) != k, (d, parca)


def test_mobil_kurulum_ana_ekranda_bir_kez_ve_kapatilabilir(tmp_path, monkeypatch):
    from ui import mobile_install_panel as p

    state = tmp_path / "mobile_install_state.json"
    monkeypatch.setattr(p, "_state_path", lambda: state)
    script = tmp_path / "main.py"
    script.write_text(
        "from ui import mobile_install_panel as p\n"
        "import streamlit as st\n"
        "vis = p.main_visible('ali')\n"
        "st.write('GORUNUR=' + str(vis))\n"
        "if vis:\n"
        "    p.render('main_entry', user='ali', dismissible=True)\n",
        encoding="utf-8",
    )
    a1 = AppTest.from_file(str(script), default_timeout=60)
    a1.run()
    assert not a1.exception, a1.exception
    assert any("GORUNUR=True" in str(m.value) for m in a1.markdown)
    buttons = [str(getattr(b, "label", b)) for b in a1.button]
    assert "Kurulum panelini kapat" in buttons
    assert state.exists() and json.loads(state.read_text(encoding="utf-8"))["ali"]["seen"] is True

    # Kapat: sonraki açılışta panel gelmez.
    btn = next(b for b in a1.button if "Kurulum panelini kapat" in str(getattr(b, "label", "")))
    btn.click().run()
    assert not a1.exception, a1.exception
    assert json.loads(state.read_text(encoding="utf-8"))["ali"]["dismissed"] is True

    a2 = AppTest.from_file(str(script), default_timeout=60)
    a2.run()
    assert not a2.exception, a2.exception
    assert any("GORUNUR=False" in str(m.value) for m in a2.markdown)
    assert not any("Kurulum panelini kapat" in str(getattr(b, "label", "")) for b in a2.button)

    # Yeni kullanıcı kendi ilk açılışını bir kez görür (kişi başına durum).
    script2 = tmp_path / "main2.py"
    script2.write_text(
        "from ui import mobile_install_panel as p\n"
        "import streamlit as st\n"
        "st.write('GORUNUR=' + str(p.main_visible('veli')))\n",
        encoding="utf-8",
    )
    b = AppTest.from_file(str(script2), default_timeout=60)
    b.run()
    assert not b.exception, b.exception
    assert any("GORUNUR=True" in str(m.value) for m in b.markdown)
    # Aynı kullanıcı ikinci oturumda artık görmez.
    c = AppTest.from_file(str(script2), default_timeout=60)
    c.run()
    assert any("GORUNUR=False" in str(m.value) for m in c.markdown)
