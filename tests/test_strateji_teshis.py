import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "strateji_teshis",
    Path(__file__).resolve().parent.parent / "scripts" / "strateji_teshis.py",
)
st = importlib.util.module_from_spec(_spec)
assert _spec and _spec.loader
_spec.loader.exec_module(st)


def _yaz(tmp_path, rows, state=None):
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n", encoding="utf-8")
    state_path = tmp_path / "state.json"
    if state is not None:
        state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")
    return ledger, state_path


def _sat(sym, ts, gross, cost=0.6, reason="zaman_aşımı", mfe=None, mae=None):
    row = {
        "side": "SAT", "symbol": sym, "ts": ts, "gross_pct": gross,
        "net_pct": round(gross - cost, 6), "cost_pct": cost, "reason": reason,
    }
    if mfe is not None:
        row["mfe_pct"] = mfe
        row["mae_pct"] = mae if mae is not None else 0.0
    return row


def test_envanter_eslestirme_ve_eksik_alan(tmp_path):
    rows = [
        {"side": "AL", "symbol": "AAAUSDT", "ts": 100, "price": 10, "probability": 0.61, "cost_pct": 0.6, "paper": True},
        {"side": "AL", "symbol": "BBBUSDT", "ts": 110, "price": 20, "probability": 0.90, "cost_pct": 0.6, "paper": True},
        {"side": "SAT", "symbol": "AAAUSDT", "ts": 500, "gross_pct": 0.4, "net_pct": -0.2,
         "cost_pct": 0.6, "reason": "izleyen_stop", "mfe_pct": 1.2, "mae_pct": -0.1},
        {"side": "SAT", "symbol": "BBBUSDT", "ts": 600, "gross_pct": 2.0, "net_pct": 1.4,
         "cost_pct": 0.6, "reason": "zaman_aşımı", "mfe_pct": 2.5, "mae_pct": 0.0},
        {"side": "AL", "symbol": "BBBUSDT", "ts": 610, "price": 21, "probability": 0.55, "cost_pct": 0.6, "paper": True},
        {"side": "SAT", "symbol": "CCCUSDT", "ts": 700, "gross_pct": 1.0, "net_pct": 0.4,
         "cost_pct": 0.6, "reason": "zaman_aşımı"},
    ]
    ledger = tmp_path / "ledger.jsonl"
    ledger.write_text("\n".join(json.dumps(r) for r in rows) + "\nbozuk satir\n", encoding="utf-8")
    res = st.analyze(ledger, None)

    assert res["kaynak"]["bozuk_satir"] == 1
    assert res["envanter"]["kayit"]["AL"] == 3
    assert res["envanter"]["kayit"]["SAT"] == 3
    assert res["eslestirme"]["eslesen"] == 2
    assert res["eslestirme"]["eslesmeyen_SAT"] == 1
    assert res["eslestirme"]["acik_AL"] == 1
    assert res["eslestirme"]["acik_AL_sembol"] == {"BBBUSDT": 1}
    # mfe/mae yalnız 2 SAT'ta dolu; 1 SAT'ta yok
    assert res["mfe"]["mfe_dolu"] == 2
    assert res["mfe"]["mfe_eksik"] == 1
    assert res["mfe"]["mfe_gt_0_net_negatif"] == 1
    assert res["mfe"]["mfe_suresi"].startswith("veri yok")


def test_maliyet_dagilimi_ve_net_pozitif(tmp_path):
    rows = [
        {"side": "AL", "symbol": "AAAUSDT", "ts": 1, "price": 1, "probability": 0.6, "cost_pct": 0.6, "paper": True},
        {"side": "AL", "symbol": "BBBUSDT", "ts": 2, "price": 1, "probability": 0.6, "cost_pct": 0.6, "paper": True},
        {"side": "AL", "symbol": "CCCUSDT", "ts": 3, "price": 1, "probability": 0.6, "cost_pct": 0.6, "paper": True},
        _sat("AAAUSDT", 10, 0.4),     # gross>0 ama maliyet içinde => net -0.2
        _sat("BBBUSDT", 20, 2.0),     # gross>cost => net +1.4
        _sat("CCCUSDT", 30, -1.5),    # gross<0 => net -2.1
    ]
    ledger, state = _yaz(tmp_path, rows, state={"closed": 2, "net_pct_cum": -2.3})
    res = st.analyze(ledger, state)

    c = res["maliyet"]
    assert c["cost_toplam"] == 1.8
    assert c["gross_pozitif"] == 2
    assert c["gross_pozitif_ama_cost_icinde"] == 1
    assert c["gross_pozitif_net_negatif"] == 1
    assert c["gross_cost_ustu"] == 1
    assert c["net_pozitif_kalan"] == 1
    assert c["net_pozitif_toplam"] == 1.4
    assert c["net_nonpozitif"] == 2
    assert c["net_nonpozitif_toplam"] == -2.3
    assert c["cost_degerleri"] == {"0.6": 3}


def test_state_mutabakat_ve_dca_farki(tmp_path):
    rows = [
        {"side": "AL", "symbol": "AAAUSDT", "ts": 1, "price": 1, "probability": 0.6, "cost_pct": 0.6, "paper": True},
        {"side": "AL", "symbol": "BBBUSDT", "ts": 2, "price": 1, "cost_pct": 0.6, "paper": True, "strategy": "dca"},
        _sat("AAAUSDT", 10, 0.4),
        _sat("BBBUSDT", 20, 2.242, reason="dca:12 bar süre doldu"),
    ]
    ledger, state = _yaz(tmp_path, rows, state={"closed": 1, "net_pct_cum": -0.2})
    res = st.analyze(ledger, state)

    m = res["mutabakat"]
    assert m["state_var"] is True
    assert m["ledger_SAT"] == 2
    assert m["state_closed"] == 1
    assert m["closed_fark_ledger_eksi_state"] == 1
    assert m["dca_SAT_net_toplam"] == 1.642
    # ledger net = -0.2 + 1.642 = 1.442; state net = -0.2; fark = 1.642 (DCA)
    assert m["ledger_net_toplam"] == 1.442
    assert m["net_fark_ledger_eksi_state"] == 1.642


def test_eksik_dosya_ve_saglam_cikti(tmp_path):
    res = st.analyze(tmp_path / "yok.jsonl", tmp_path / "state_yok.json")
    assert res["veri_yok"]
    text = st.render_text(res)
    assert "veri yok" in text.lower()

    rows = [
        {"side": "AL", "symbol": "AAAUSDT", "ts": 1, "price": 1, "probability": 0.7, "cost_pct": 0.6, "paper": True},
        _sat("AAAUSDT", 10, 1.2, mfe=1.5, mae=-0.2),
    ]
    ledger, state = _yaz(tmp_path, rows, state={})
    out = st.render_text(st.analyze(ledger, state))
    assert "MFE" in out and "veri yok" in out
    assert "mfe>0 & net<0" in out
    json_out = st.analyze(ledger, state)
    json.dumps(json_out, ensure_ascii=False)  # JSON'a çevrilebilir olmalı
