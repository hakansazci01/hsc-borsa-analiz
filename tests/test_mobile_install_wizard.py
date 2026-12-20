"""Meta ::DEV75 — telefon kurulum sihirbazı, her adımı doğrulanır.

Ham URL / yüzde kodlaması kullanıcıya gösterilmez; okunabilir SMS metni,
kopyalanabilir bağlantı, SMS uygulamasına devir düğmesi ve 4 numaralı adım
vardır. Tek kullanımlık köprü akışı bozulmaz.
"""
from __future__ import annotations

import hashlib
from pathlib import Path
from urllib.parse import quote

from ui import mobile_install_panel as p

ROOT = Path(__file__).resolve().parent.parent
BODY = ("HSC kurulum bağlantısı (10 dk): "
        "http://192.168.1.42:8010/install/download?t=abc123")


def _uri(phone: str = "+905321234567", body: str = BODY) -> str:
    return "sms:" + phone + "?body=" + quote(body, safe="")


def test_sms_text_is_readable_turkish():
    text = p.sms_text(_uri())
    assert text == BODY
    assert "%" not in text and "%20" not in text
    assert "HSC kurulum bağlantısı" in text
    assert "/install/download?t=" in text
    assert p.sms_text("bozuk") == ""


def test_phone_of():
    assert p.phone_of(_uri()) == "+905321234567"
    assert p.phone_of("bozuk") == ""


def test_four_numbered_steps():
    assert len(p.SMS_STEPS) == 4
    for i, step in enumerate(p.SMS_STEPS, 1):
        assert step.startswith(f"{i})")
    joined = " ".join(p.SMS_STEPS)
    for word in ("SMS", "APK", "IP"):
        assert word in joined


def _write_app(tmp_path: Path, prefill: bool,
               copy_result: bool | None = None) -> Path:
    seed = ""
    if copy_result is not None:
        # AppTest içinde gerçek panoya dokunma: bağlantı kopyalama taklit edilir.
        seed += ("from ui import clipboard as clip\n"
                 f"clip.copy_text = lambda s: {copy_result!r}\n")
    if prefill:
        seed += (
            "import streamlit as st\n"
            "st.session_state['wiz_install_result'] = {\n"
            "  'ok': True,\n"
            "  'sms_uri': " + repr(_uri()) + ",\n"
            "  'url': 'http://192.168.1.42:8010/install/download?t=abc123',\n"
            "}\n"
        )
    target = tmp_path / "wizard.py"
    target.write_text(seed + "from ui import mobile_install_panel as p\n"
                      "p.render('wiz')\n", encoding="utf-8")
    return target


def test_panel_initial_render(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    from ui import install_bridge as ib

    monkeypatch.setattr(ib.auth, "USERS_DIR", tmp_path)
    a = AppTest.from_file(str(_write_app(tmp_path, False)), default_timeout=60)
    a.run()
    assert not a.exception, a.exception

    headers = " ".join(str(x.value) for x in a.header)
    assert "Telefona kurulum" in headers and "4 adımda" in headers
    caps = " ".join(str(x.value) for x in a.caption)
    assert "PAPER-ONLY" in caps and "NO-GO" in caps
    assert "kendi adresini belirtir" in caps

    # İlk açılışta yön seçimi ve durum rozeti görünür; adımlar link hazır olunca
    # gösterilir (aşağıdaki sonuç testinde doğrulanır).
    radios = " ".join(str(getattr(r, "label", r)) for r in a.radio) + " ".join(
        str(getattr(x, "options", "")) for x in a.radio)
    assert "Telefona uygulamayı kur" in radios
    assert "Telefonu PC'den yönet" in radios
    assert "Durum:" in caps  # token durumu rozeti görünür


def test_panel_heading_level_is_h2(tmp_path, monkeypatch):
    source = (ROOT / "ui" / "mobile_install_panel.py").read_text(encoding="utf-8")
    assert 'st.header(i18n.m("Telefona kurulum' in source
    assert 'st.subheader(i18n.m("Telefona kurulum' not in source  # Lighthouse heading-order


def test_panel_result_step_renders_readable_sms_and_copyable_url(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    from ui import install_bridge as ib

    monkeypatch.setattr(ib.auth, "USERS_DIR", tmp_path)
    a = AppTest.from_file(str(_write_app(tmp_path, True)), default_timeout=60)
    a.run()
    assert not a.exception, a.exception

    infos = " ".join(str(x.value) for x in a.info)
    assert "Gönderilecek SMS" in infos
    assert "+905321234567" in infos
    assert "HSC kurulum bağlantısı" in infos
    assert "%" not in infos  # yüzde kodlanmış metin sızmıyor

    codes = " ".join(str(x.value) for x in a.code)
    assert "/install/download?t=abc123" in codes
    assert "%3A" not in codes and "%3F" not in codes

    boxes = [str(getattr(c, "label", c)) for c in a.checkbox]
    numbered = [b for b in boxes if b[:2] in ("1)", "2)", "3)", "4)")]
    assert len(numbered) == 4, boxes

    links = [str(getattr(x, "value", "")) for x in a.link_button]
    urls = [str(getattr(x.proto, "url", "")) for x in a.link_button]
    assert "SMS uygulamasında aç" in links
    assert any(u.startswith("sms:+905321234567?body=") for u in urls)

    # ::DEV80 — dört alanlı geri bildirim kartı ("ne yaptım / nasıl / beklenen / sonuç").
    md = " ".join(str(x.value) for x in a.markdown)
    assert "Ne yaptım?" in md and "Nasıl?" in md
    assert "Beklenen:" in md and "Sonuç:" in md
    assert "tek kullanımlık" in md.lower()
    assert "NO-GO" in " ".join(str(x.value) for x in a.caption)
    expanders = " ".join(str(getattr(e, "label", e)) for e in a.expander)
    assert "QR ile tarama" in expanders

    resets = [str(getattr(b, "label", b)) for b in a.button]
    assert "Yeni bağlantı oluştur" in resets


def test_copy_helper_uses_clip_and_fails_closed(monkeypatch):
    """::DEV76 — clip.exe çağrılır, boş metin ve hata False döner."""
    import subprocess

    from ui import clipboard as clip

    calls: list[str] = []

    class _Done:
        returncode = 0

    def _fake_run(args, *, input, **kwargs):
        calls.append(input)
        return _Done()

    monkeypatch.setattr(subprocess, "run", _fake_run)
    url = "http://192.168.1.42:8010/install/download?t=abc123"
    assert clip.copy_text(url) is True
    assert calls == [url]
    assert clip.copy_text("") is False
    assert calls == [url]

    def _fail_run(args, *, input, **kwargs):
        return type("R", (), {"returncode": 1})()

    monkeypatch.setattr(subprocess, "run", _fail_run)
    monkeypatch.setattr("tkinter.Tk", lambda: (_ for _ in ()).throw(OSError("yok")))
    assert clip.copy_text(url) is False


def test_panel_copy_button_reports_result(tmp_path, monkeypatch):
    from streamlit.testing.v1 import AppTest

    from ui import install_bridge as ib

    monkeypatch.setattr(ib.auth, "USERS_DIR", tmp_path)
    # Kalıcı (süresiz) bağlantı bölümü repo APK'sının varlığına bağlıdır;
    # bu test tek-kullanımlık akışın kopya düğmesini ölçer — bölümü kapat.
    monkeypatch.setattr(ib, "permanent_link", lambda *a, **k: {"ok": False})
    a = AppTest.from_file(str(_write_app(tmp_path, True, True)),
                          default_timeout=60)
    a.run()
    assert not a.exception, a.exception
    copy_buttons = [b for b in a.button
                    if "Bağlantıyı kopyala" in str(getattr(b, "label", ""))]
    assert len(copy_buttons) == 1
    copy_buttons[0].click().run()
    assert not a.exception, a.exception
    caps = " ".join(str(x.value) for x in a.caption)
    assert "Bağlantı kopyalandı" in caps

    # İkinci senaryo: kopyalama başarısız olursa kullanıcı uyarılır.
    bad_path = tmp_path / "wizard_bad.py"
    bad_path.write_text(_write_app(tmp_path, True, False).read_text(encoding="utf-8"),
                        encoding="utf-8")
    b = AppTest.from_file(str(bad_path), default_timeout=60)
    b.run()
    cb = next(x for x in b.button
          if "Bağlantıyı kopyala" in str(getattr(x, "label", "")))
    cb.click().run()
    assert not b.exception, b.exception
    assert "Kopyalanamadı" in " ".join(str(x.value) for x in b.caption)


def test_real_issued_uri_and_single_use_flow(tmp_path, monkeypatch):
    """Köprü gerçekten ürettiği URI panel tarafından okunabilir kalır."""
    from ui import install_bridge as ib

    apk = tmp_path / "app-release.apk"
    apk.write_bytes(b"hsc-fake-apk")
    sha = hashlib.sha256(apk.read_bytes()).hexdigest()
    monkeypatch.setattr(ib.auth, "USERS_DIR", tmp_path)
    monkeypatch.setattr(ib.setup_code, "lan_ip", lambda: "192.168.1.42")
    monkeypatch.setattr(ib, "apk_path", lambda: apk)
    monkeypatch.setattr(ib, "manifest", lambda: {
        "ok": True, "filename": apk.name, "size": apk.stat().st_size,
        "sha256": sha, "content_type": "application/vnd.android.package-archive",
    })

    r = ib.issue("mobile", "+90 532 123 45 67", ttl_sec=600)
    assert r["ok"] is True and r["go"] is False and r["verdict"] == "NO-GO"
    text = p.sms_text(r["sms_uri"])
    assert text.startswith("HSC kurulum bağlantısı (10 dk): ")
    assert "%" not in text
    assert p.phone_of(r["sms_uri"]) == "+905321234567"

    token = r["token"]
    assert ib.verify(token)["ok"] is True
    consumed = ib.consume(token)
    assert consumed["ok"] is True and consumed["verdict"] == "NO-GO"
    assert ib.consume(token)["ok"] is False  # tek kullanımlık korundu
    assert ib.verify(token)["ok"] is False
    assert ib.status(5)["counts"]["kullanıldı"] >= 1
