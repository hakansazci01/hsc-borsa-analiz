"""Config şeması: geçerli/aralık dışı/bozuk YAML ve ayar değişiklik izi."""
from __future__ import annotations

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ui import config_sema as cs  # noqa: E402


def _gecerli() -> dict:
    return {"risk": {"initial_capital": 100000, "position_size_pct": 0.1,
                     "commission_pct": 0.0015, "stop_loss_pct": 0.05,
                     "max_positions": 5},
            "security": {"allow_real_orders": False},
            "guards": {"daily_loss_cap_pct": 3.0, "weekly_loss_cap_pct": 4.0}}


def test_gecerli_config():
    r = cs.dogrula(_gecerli())
    assert r["ok"] is True and r["hatalar"] == [] and r["uyarilar"] == []


def test_bilinmeyen_bolum_uyari_ama_hata_degil():
    v = _gecerli()
    v["yeni_bolum"] = {"x": 1}
    r = cs.dogrula(v)
    assert r["ok"] is True
    assert any("bilinmeyen bölüm" in x for x in r["uyarilar"])


def test_aralik_disi_hata():
    v = _gecerli()
    v["risk"]["position_size_pct"] = 2.0
    r = cs.dogrula(v)
    assert r["ok"] is False
    assert any("position_size_pct" in x for x in r["hatalar"])


def test_eksik_ve_bozuk_yaml(tmp_path):
    p = tmp_path / "c.yaml"
    p.write_text("risk: [bozuk", encoding="utf-8")
    veri, hata = cs.oku(p)
    assert veri == {} and hata
    assert cs.dogrula(veri)["ok"] is False
    assert any("eksik" in x for x in cs.dogrula(veri)["hatalar"])


def test_gecmis_ilk_degisiklik_ve_alan_adlari(tmp_path):
    cfg = tmp_path / "config.yaml"
    g = tmp_path / "gecmis.jsonl"
    cfg.write_text("risk:\n  position_size_pct: 0.1\n", encoding="utf-8")
    assert cs.gecmis_kaydet(cfg, g)["tur"] == "baslangic"
    assert cs.gecmis_kaydet(cfg, g)["tur"] == "degisiklik_yok"
    cfg.write_text("risk:\n  position_size_pct: 0.2\n  yeni_alan: 1\n",
                   encoding="utf-8")
    r = cs.gecmis_kaydet(cfg, g, onceki_veri={"risk": {"position_size_pct": 0.1}})
    assert "risk.position_size_pct" in r["degisen_alanlar"]
    assert "risk.yeni_alan" in r["degisen_alanlar"]
    assert "0.2" not in g.read_text(encoding="utf-8").splitlines()[-1]


def test_sir_alan_adi_kayda_yazilmaz(tmp_path):
    cfg = tmp_path / "config.yaml"
    g = tmp_path / "gecmis.jsonl"
    cfg.write_text("binance_tr:\n  api_key: eski\n", encoding="utf-8")
    cs.gecmis_kaydet(cfg, g)
    cfg.write_text("binance_tr:\n  api_key: yeni\n", encoding="utf-8")
    r = cs.gecmis_kaydet(cfg, g, onceki_veri={"binance_tr": {"api_key": "eski"}})
    assert r["degisen_alanlar"] == []
    assert "api_key" not in g.read_text(encoding="utf-8")


def test_son_degisiklikler_en_yeni_once(tmp_path):
    g = tmp_path / "g.jsonl"
    g.write_text('{"at":"a","tur":"baslangic"}\n{"at":"b","tur":"degisiklik"}\n',
                 encoding="utf-8")
    r = cs.son_degisiklikler(2, g)
    assert r[0]["at"] == "b" and r[1]["at"] == "a"
