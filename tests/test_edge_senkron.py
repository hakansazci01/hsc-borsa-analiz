"""P0-8 — edge istatistikleri yalnızca GERÇEK kapanmış işlemlerden.

Sabit veri setleri elle hesaplanmış beklenen değerlerle karşılaştırılır;
yetersiz veride sayı üretilmediği (None) ve uydurma alanların (DSR/PBO/OOS)
yazılmadığı doğrulanır.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timedelta

import pytest

from ui import edge_senkron as es

SIMDI = datetime(2026, 12, 7, 12, 0, 0)


def _kayit(pnl: float, *, gun_once: float = 5.0, tid: str = "") -> dict:
    at = (SIMDI - timedelta(days=gun_once)).strftime("%Y-%m-%dT%H:%M:%S")
    return {"trade_id": tid or f"t{abs(pnl)}-{gun_once}-{len(str(pnl))}",
            "at": at, "status": "completed", "symbol": "BTCUSDT",
            "reason": "test", "net_pnl": float(pnl), "net_pnl_pct": float(pnl),
            "commission": 0.1, "basis": "net_of_costs"}


def _yaz(yol, kayitlar) -> None:
    yol.write_text("".join(json.dumps(k, ensure_ascii=False) + "\n" for k in kayitlar),
                   encoding="utf-8")


@pytest.fixture()
def defter(tmp_path):
    """10 kayıp (-1) sonra 20 kazanç (+1): 30 işlem, net +10."""
    yol = tmp_path / "paper_forward_v2.jsonl"
    kayitlar = ([_kayit(-1.0, tid=f"L{i}") for i in range(10)]
                + [_kayit(1.0, tid=f"W{i}") for i in range(20)])
    _yaz(yol, kayitlar)
    return yol


# (a) Gerçek kayıtlardan elle hesaplanmış değerlerle BİREBİR
def test_gercek_istatistik_elle_hesaplanan_degerler(defter):
    ist = es.gercek_istatistik(yol=defter, simdi=SIMDI, gun=90)

    assert ist["veri_yeterli"] is True and ist["n"] == 30
    assert ist["kazanan"] == 20 and ist["kaybeden"] == 10
    assert ist["win_rate"] == pytest.approx(20 / 30)
    assert ist["win_rate_pct"] == pytest.approx(2000 / 30)
    assert ist["ort_kazanc_try"] == pytest.approx(1.0)
    assert ist["ort_kayip_try"] == pytest.approx(-1.0)
    assert ist["toplam_pnl_try"] == pytest.approx(10.0)
    assert ist["toplam_pnl_pct"] == pytest.approx(10.0)

    # Sharpe = ortalama / örneklem std  (değerler: 10×-1, 20×+1)
    beklenen = (1 / 3) / math.sqrt((10 * (4 / 3) ** 2 + 20 * (2 / 3) ** 2) / 29)
    assert ist["sharpe"] == pytest.approx(beklenen, abs=1e-6)

    # Kümülatif eğri önce -10'a iner, zirve 0 → maks düşüş 10 TL
    assert ist["max_dusus_try"] == pytest.approx(10.0)
    assert ist["max_dusus_pct"] == pytest.approx(100 * 10 / (100_000 + 10), abs=1e-6)
    assert ist["eksik"] == []


def test_ortalama_kazanc_kayip_yalniz_kendi_isaretlerinden(defter):
    """Ortalama kazanç yalnız >0, ortalama kayıp yalnız <0 işlemlerden."""
    yol = defter
    kayitlar = ([_kayit(-1.0) for _ in range(10)]
                + [_kayit(3.0) for _ in range(10)]
                + [_kayit(1.0) for _ in range(10)])
    _yaz(yol, kayitlar)
    ist = es.gercek_istatistik(yol=yol, simdi=SIMDI)
    assert ist["ort_kazanc_try"] == pytest.approx(2.0)   # (3*10+1*10)/20
    assert ist["ort_kayip_try"] == pytest.approx(-1.0)
    assert ist["toplam_pnl_try"] == pytest.approx(30.0)


# (b) Veri yoksa / yetersizse SAHTE SAYI YOK
def test_bos_defterde_sayi_uretilmez(tmp_path):
    yol = tmp_path / "bos.jsonl"
    _yaz(yol, [])
    ist = es.gercek_istatistik(yol=yol, simdi=SIMDI)

    assert ist["veri_yeterli"] is False and ist["n"] == 0
    for alan in ("win_rate", "toplam_pnl_try", "sharpe", "max_dusus_try",
                 "max_dusus_pct", "ort_kazanc_try", "ort_kayip_try"):
        assert ist[alan] is None
    assert "yetersiz veri (n=0" in ist["etiket"]


def test_yetersiz_veride_30_islem_veya_sifir_yazilmaz(tmp_path):
    yol = tmp_path / "az.jsonl"
    _yaz(yol, [_kayit(1.0) for _ in range(5)])
    ist = es.gercek_istatistik(yol=yol, simdi=SIMDI)

    assert ist["n"] == 5 and ist["veri_yeterli"] is False
    assert ist["toplam_pnl_try"] is None and ist["sharpe"] is None
    assert ist["etiket"].startswith("yetersiz veri (n=5")

    hedef = tmp_path / "edge_verdict.json"
    r = es.senkronize(hedef, simdi=SIMDI, yol=yol)
    yazilan = json.loads(hedef.read_text(encoding="utf-8"))
    assert r["go"] is False
    assert yazilan["trades"] == 5                      # 30'a şişirilmedi
    assert yazilan["dsr"] is None and yazilan["pbo"] is None
    assert yazilan["oos_expectancy"] is None
    assert yazilan["win_rate"] is None and yazilan["sharpe"] is None
    assert yazilan["max_drawdown_pct"] is None
    assert yazilan["human_audit_ok"] is None
    assert "research_evidence" not in yazilan
    assert "yetersiz veri (n=5" in yazilan["verdict"]


def test_30_islem_ve_karli_olsa_da_dsr_pbo_oos_uydurulmaz(defter):
    hedef = defter.parent / "edge_verdict.json"
    r = es.senkronize(hedef, simdi=SIMDI, yol=defter)
    yazilan = json.loads(hedef.read_text(encoding="utf-8"))

    assert r["go"] is False                     # istatistiksel kanıt yok → NO-GO
    assert yazilan["trades"] == 30
    assert yazilan["win_rate"] == pytest.approx(20 / 30)
    assert yazilan["dsr"] is None
    assert yazilan["pbo"] is None
    assert yazilan["oos_expectancy"] is None
    assert any("DSR/PBO/OOS" in x for x in yazilan["failed_criteria"])
    assert yazilan["stats"]["n"] == 30


# (c) Pencere filtresi: eski işlemler dışarıda
def test_pencere_filtresi_eski_islemleri_cikarir(tmp_path):
    yol = tmp_path / "pencere.jsonl"
    yeni = [_kayit(1.0, gun_once=5, tid=f"Y{i}") for i in range(30)]
    eski = [_kayit(5.0, gun_once=120, tid=f"E{i}") for i in range(5)]
    _yaz(yol, eski + yeni)

    son90 = es.gercek_istatistik(yol=yol, simdi=SIMDI, gun=90)
    assert son90["n"] == 30
    assert son90["toplam_pnl_try"] == pytest.approx(30.0)   # eski +5'ler yok

    genis = es.gercek_istatistik(yol=yol, simdi=SIMDI, gun=200)
    assert genis["n"] == 35
    assert genis["toplam_pnl_try"] == pytest.approx(30.0 + 25.0)


# (d) Aynı girdi iki kez çağrılınca aynı çıktı
def test_ayni_girdi_ayni_cikti(defter):
    a = es.gercek_istatistik(yol=defter, simdi=SIMDI)
    b = es.gercek_istatistik(yol=defter, simdi=SIMDI)
    assert a == b

    h1, h2 = defter.parent / "v1.json", defter.parent / "v2.json"
    r1 = es.senkronize(h1, simdi=SIMDI, yol=defter)
    r2 = es.senkronize(h2, simdi=SIMDI, yol=defter)
    assert r1 == r2
    assert json.loads(h1.read_text(encoding="utf-8")) == \
        json.loads(h2.read_text(encoding="utf-8"))


# (e) Kaynak etiketi: kaynak dosya + pencere + işlem sayısı + mod
def test_kaynak_etiketi_dogru(defter):
    ist = es.gercek_istatistik(yol=defter, simdi=SIMDI, gun=90)
    assert ist["kaynak"] == "users/paper_forward_v2.jsonl"
    assert ist["mod"] == "paper"
    assert ist["pencere_gun"] == 90
    assert "son 90 gün" in ist["etiket"]
    assert "30 kapanmış paper işlem" in ist["etiket"]
    assert ist["kaynak"] in ist["etiket"]

    satirlar = es.panel_satirlari(ist)
    assert len(satirlar) >= 5
    for satir in satirlar:
        assert ist["etiket"] in satir, satir

    yetersiz = es.panel_satirlari({"veri_yeterli": False, "n": 0, "etiket":
                                   "yetersiz veri (n=0 < 30) · son 90 gün"})
    assert "yetersiz veri (n=0 < 30)" in yetersiz[0]
    assert "son 90 gün" in yetersiz[0]      # pencere etiketi yetersiz veride de var
    assert not any("%" in s for s in yetersiz)


def test_varsayilan_defter_yolu_paper_forward_uzerinden_okunur(defter, monkeypatch):
    """Üretim yolu da gerçek defterdir: paper_forward.LEDGER_PATH override edilir."""
    from ui import paper_forward

    monkeypatch.setattr(paper_forward, "LEDGER_PATH", defter)
    ist = es.gercek_istatistik(simdi=SIMDI)
    assert ist["n"] == 30 and ist["kaynak"] == "users/paper_forward_v2.jsonl"
