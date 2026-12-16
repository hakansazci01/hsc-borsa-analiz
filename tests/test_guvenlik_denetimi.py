"""B.1 — Güvenlik öz denetimi: bayraklar, kill/aktif, anahtar, sır taraması, panel."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import guvenlik_denetimi as gd  # noqa: E402


def _cfg(tmp, aro=False, ma=None):
    (tmp / "config.yaml").write_text(
        f"security:\n  allow_real_orders: {'true' if aro else 'false'}\n", encoding="utf-8")


def _durumlar(r):
    return {b["ad"]: b["durum"] for b in r["bulgular"]}


def test_temiz_durum_ok(tmp_path):
    _cfg(tmp_path)
    r = gd.denetle(tmp_path, siralama_fn=lambda: [])
    assert r["ok"] is True and r["kritik_sayisi"] == 0
    d = _durumlar(r)
    assert d["allow_real_orders"] == "ok" and d["KILL_SWITCH"] == "ok"
    assert d["duz_metin_sir_taramasi"] == "ok"


def test_gercek_emir_aciksa_kritik(tmp_path):
    _cfg(tmp_path, aro=True)
    r = gd.denetle(tmp_path, siralama_fn=lambda: [])
    assert r["ok"] is False and _durumlar(r)["allow_real_orders"] == "hata"


def test_config_bozuksa_fail_closed(tmp_path):
    (tmp_path / "config.yaml").write_text("security: [bozuk\n", encoding="utf-8")
    r = gd.denetle(tmp_path, siralama_fn=lambda: [])
    assert r["ok"] is False and _durumlar(r)["allow_real_orders"] == "hata"


def test_kill_switch_ve_aktif_parametre_uyarisi(tmp_path):
    _cfg(tmp_path)
    (tmp_path / "users").mkdir()
    (tmp_path / "users" / "KILL_SWITCH").write_text("1", encoding="utf-8")
    (tmp_path / "users" / "aktif_parametreler.json").write_text("{}", encoding="utf-8")
    d = _durumlar(gd.denetle(tmp_path, siralama_fn=lambda: []))
    assert d["KILL_SWITCH"] == "dikkat" and d["aktif_parametreler"] == "dikkat"


def test_sir_taramasi_bulgusu_kritik(tmp_path):
    _cfg(tmp_path)
    r = gd.denetle(tmp_path, siralama_fn=lambda: [{"dosya": "x.py", "satir": 3, "tur": "api_key"}])
    assert r["ok"] is False and len(r["sir_bulgulari"]) == 1
    assert "api_key" in r["sir_bulgulari"][0]["tur"]


def test_anahtar_konumu_uyarisi(tmp_path):
    _cfg(tmp_path)
    anahtar = tmp_path / "OneDrive" / "keys" / "admin_master.key"
    anahtar.parent.mkdir(parents=True)
    anahtar.write_text("x", encoding="utf-8")
    d = _durumlar(gd.denetle(tmp_path, siralama_fn=lambda: [], master_key=anahtar))
    assert d["admin_master.key"] == "uyari"
    assert _durumlar(gd.denetle(tmp_path, siralama_fn=lambda: []))["admin_master.key"] == "dikkat"


def test_gercek_repo_denetimi_ok():
    r = gd.denetle(siralama_fn=lambda: [])
    assert _durumlar(r)["allow_real_orders"] == "ok"
    assert _durumlar(r)["KILL_SWITCH"] == "ok"


def test_panel_apptest_guvenlik_karti():
    from streamlit.testing.v1 import AppTest

    a = AppTest.from_file(
        str(ROOT / "app_pages" / "sistem_durumu.py"), default_timeout=180).run()
    assert len(a.exception) == 0, [str(x) for x in a.exception]
    assert any("Güvenlik durumu" in str(x.value) for x in a.subheader)
