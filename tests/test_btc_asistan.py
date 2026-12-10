"""BTC Akıllı Asistan — danışmanlık sözleşmesi (emir YOK, kapı dokunulmaz)."""

from __future__ import annotations

from ui import btc_asistan as ba


def test_bull_signal():
    out = ba.degerlendir(
        {"decision": "AL", "price": 3_500_000.0, "rsi": 58.0,
         "reason": "Binance TR 15m EMA9/20 + RSI7"}
    )
    assert out["decision"] == "AL"
    assert out["lehte"]
    assert out["live_allowed"] is False
    assert out["verdict"] == "NO-GO"
    assert out["paper_only"] is True


def test_bear_signal():
    out = ba.degerlendir({"decision": "SAT", "price": 3_400_000.0, "rsi": 41.0})
    assert out["decision"] == "SAT"
    assert out["aleyhte"]
    assert out["score"] < 0


def test_no_data_fails_soft_to_wait():
    for empty in (None, {}, {"decision": "BILINMIYOR"}):
        out = ba.degerlendir(empty)
        assert out["decision"] == "BEKLE"
        assert out["veri_yok"] is True
        assert out["ok"] is False
        assert out["live_allowed"] is False


def test_rsi_extremes_are_evidence():
    out = ba.degerlendir({"decision": "BEKLE", "price": 100.0, "rsi": 28.0})
    assert any("aşırı satım" in s for s in out["lehte"])
    out2 = ba.degerlendir({"decision": "BEKLE", "price": 100.0, "rsi": 76.0})
    assert any("aşırı alım" in s for s in out2["aleyhte"])


def test_cost_and_deviation_notes():
    out = ba.degerlendir(
        {"decision": "AL", "price": 100.0, "rsi": 55.0},
        maliyet={"toplam_pct": 0.5},
        capraz={"deviation_pct": 0.9},
    )
    assert out["maliyet_pct"] == 0.5
    assert any("maliyet" in s for s in out["gecersizlestiren"])
    assert any("sapma" in s for s in out["aleyhte"])


def test_gate_state_is_reported_not_granted():
    out = ba.degerlendir(
        {"decision": "AL", "price": 100.0, "rsi": 55.0},
        kapi={"go": True, "kaynak": "insan", "paper_only": True},
    )
    # Kapı durumu bilgi amaçlı raporlanır; asistanın kendisi yetki vermez.
    assert out["kapi"]["acik"] is True
    assert out["live_allowed"] is False
    assert out["verdict"] == "NO-GO"


def test_analiz_uses_existing_seams_and_never_raises(monkeypatch):
    from ui import binance_tr_bot, order_gate, pazar_korumasi, price_crosscheck

    monkeypatch.setattr(
        binance_tr_bot, "quick_signal",
        lambda s: {"decision": "AL", "price": 3_600_000.0, "rsi": 61.0,
                   "reason": "test"},
    )
    monkeypatch.setattr(
        pazar_korumasi, "maliyet_pct", lambda s=None, **k: {"toplam_pct": 0.5}
    )
    monkeypatch.setattr(
        order_gate, "status",
        lambda: {"go": False, "kaynak": "kapalı", "paper_only": True},
    )

    def _boom(*a, **k):
        raise RuntimeError("ağ yok test")

    monkeypatch.setattr(price_crosscheck, "crosscheck", _boom)
    out = ba.analiz()
    assert out["symbol"] == "BTC_TRY"
    assert out["decision"] == "AL"
    assert out["maliyet_pct"] == 0.5
    assert out["kapi"]["acik"] is False
    assert out["live_allowed"] is False


def test_calistir_ve_kaydet_state_ve_gecmis(tmp_path, monkeypatch):
    import json

    monkeypatch.setattr(ba, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(ba, "HISTORY_FILE", tmp_path / "history.jsonl")
    monkeypatch.setattr(
        ba, "analiz",
        lambda s="BTC_TRY": ba.degerlendir(
            {"decision": "AL", "price": 100.0, "rsi": 55.0}
        ),
    )
    out = ba.calistir_ve_kaydet()
    assert out["decision"] == "AL"
    durum = ba.durum_oku()
    assert durum["decision"] == "AL"
    assert durum["live_allowed"] is False
    assert durum["verdict"] == "NO-GO"
    satirlar = (tmp_path / "history.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(satirlar) == 1
    assert json.loads(satirlar[0])["decision"] == "AL"


def test_runner_bir_tur_karar_degisince_bildirir(tmp_path, monkeypatch):
    from ui import btc_asistan_runner as runner

    monkeypatch.setattr(ba, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(ba, "HISTORY_FILE", tmp_path / "history.jsonl")
    bildirimler = []
    monkeypatch.setattr(
        runner, "_bildir",
        lambda eski, yeni: bildirimler.append((eski.get("decision"), yeni.get("decision"))),
    )
    kararlar = iter(["SAT", "SAT", "AL"])
    monkeypatch.setattr(
        ba, "analiz",
        lambda s="BTC_TRY": ba.degerlendir(
            {"decision": next(kararlar), "price": 100.0, "rsi": 55.0}
        ),
    )
    runner.bir_tur()  # ilk kayıt: bildirim yok
    runner.bir_tur()  # aynı karar: bildirim yok
    runner.bir_tur()  # karar değişti: tek bildirim
    assert bildirimler == [("SAT", "AL")]
    assert runner.status()["live_allowed"] is False


def test_coklu_sembol_ayri_durum_dosyalari(tmp_path, monkeypatch):
    monkeypatch.setattr(ba, "STATE_FILE", tmp_path / "state.json")
    monkeypatch.setattr(ba, "HISTORY_FILE", tmp_path / "history.jsonl")
    monkeypatch.setattr(
        ba, "analiz",
        lambda s="BTC_TRY": ba.degerlendir(
            {"decision": "BEKLE", "price": 50.0, "rsi": 50.0}, symbol=s
        ),
    )
    ba.calistir_ve_kaydet("ETH_TRY")
    eth = ba.durum_oku("ETH_TRY")
    assert eth["symbol"] == "ETH_TRY"
    assert ba.durum_oku("BTC_TRY") == {}  # BTC dosyası ETH turundan etkilenmez
    assert ba.state_yolu("ETH_TRY").name == "btc_asistan_state_ETH_TRY.json"

