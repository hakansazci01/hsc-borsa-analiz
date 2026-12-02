# -*- coding: utf-8 -*-
"""::DEV113 — denetim paketi son modüllerin KANITINI da içermeli."""
from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

GEREKLILER = (
    "102_alert_feed.py", "103_alert_text.py", "104_watch_alerts.py",
    "105_test_alert_feed.py", "106_test_alert_text.py",
    "109_test_alert_notify_queue.py", "110_streamlit_app.py",
    "111_mirror_sequence_guncel.py", "116_dogrula.py",
    "117_test_audit_package.py", "119_test_exe_embedding.py",
    "121_test_alert_summary_mobile.py", "122_test_watch_symbol_ui.py",
    "124_qa_tarama.py", "125_hazirla_denetim_paketi.ps1",
    "126_test_final_integrity.py", "127_sync_durum.py",
    "128_alert_scheduler.py", "129_test_alert_scheduler.py",
    "130_test_audit_cross_lock.py", "131_test_duplicate_alert_ui.py",
    "132_disclosure.py", "133_decision_help.py", "134_deploy_checklist.py",
    "135_test_decision_help.py", "136_test_deploy_checklist.py",
    "137_net_kar_plani.py", "138_test_net_kar_plani.py",
    "139_net_kar_analizi.py", "140_NET_KAR_ANALIZI.md",
    "141_gercek_veri_paper_test.py", "142_test_gercek_veri_paper_test.py",
    "143_gercek_mod_hazirlik.py", "144_gercek_mod_hazirlik_script.py",
    "145_test_gercek_mod_hazirlik.py", "146_GERCEK_MOD_HAZIRLIK.md",
    "147_kanit_biriktirme.py", "148_test_kanit_biriktirme.py",
    "149_kanit_biriktirme_raporu.py", "150_KANIT_BIRIKTIRME.md",
    "151_derin_analiz.py", "152_DERIN_ANALIZ.md",
    "153_cost_aware_strategy.py", "154_test_cost_aware_strategy.py",
    "155_cost_aware_raporu.py", "156_MALIYET_FARKINDA_STRATEJI.md",
    "157_regime_strategy.py", "158_test_regime_strategy.py",
    "159_regime_raporu.py", "160_REJIM_STRATEJI_RAPORU.md",
    "161_bnb_public_data.py", "162_test_bnb_public_data.py",
    "163_bnb_test_raporu.py", "164_BNB_TRY_TEST.md",
    "165_tam_denetim.py", "166_TAM_DENETIM.md",
    "167_derin_arastirma.py", "168_test_derin_arastirma.py",
    "169_derin_arastirma_raporu.py", "170_EN_GENIS_VERI_TARAMASI.md",
    "171_public_klines.py", "172_test_public_klines.py",
    "173_trailing_strategy.py", "174_test_trailing_strategy.py",
    "175_purged_validation.py", "176_test_purged_validation.py",
    "177_purged_raporu.py", "178_PURGED_DOGROULAMA.md",
    "179_son_analiz_raporu.py", "180_SON_ANALIZ.md",
    "181_kar_politikasi.py", "182_test_kar_politikasi.py",
    "183_KAR_POLITIKASI.md",
    "184_basari_analizi.py", "185_test_basari_analizi.py",
    "186_basari_raporu.py", "187_BASARI_ANALIZI.md",
    "188_SISTEM_UYUMLULUK_RAPORU.md",
    "189_ml_filtre.py", "190_test_ml_filtre.py",
    "191_kar_donus.py", "192_test_kar_donus.py",
    "193_KAR_GELINCE_SAT.md", "194_KAR_ILK_DUSUS.md",
    "195_SABAH_RAPORU.md",
    "196_fee_calibration.py", "197_test_fee_calibration.py",
    "198_MALIYET_KALIBRASYONU.md", "199_olasilik_portfoy.py",
    "200_test_olasilik_portfoy.py", "201_OLASILIK_ROTASYON.md",
    "202_yukselis_takibi.py", "203_test_yukselis_takibi.py",
    "204_YUKSELIS_TAKIBI.md", "205_olasilik_portfoyu.py",
    "206_test_olasilik_portfoyu.py", "207_KULLANICI_AKIS_TESTI.md",
    "208_KULLANICI_AKIS_OLASILIK.jpg", "209_keepalive.ps1",
    "210_test_sistem_sagligi.py", "211_SISTEM_SAGLIGI.md",
    "212_olasilik_motor.py", "213_test_olasilik_motor.py",
    "214_KAGIT_ATAK_MOTORU.md", "215_olasilik_config.json",
    "216_olasilik_state.json", "217_olasilik_ledger.jsonl",
    "218_olasilik_motor.log", "219_OTONOM_CALISMA_KILAVUZU.md",
    "220_kiymetli_maden.py", "221_test_kiymetli_maden.py",
    "222_bist_maliyet.py", "223_test_bist_maliyet.py",
    "224_ALTIN_GUMUS_VE_GUNICI.md", "225_gunici_meanrev.py",
    "226_test_gunici_meanrev.py", "227_kar_odakli.py",
    "228_test_kar_odakli.py", "229_KAR_ODAKLI_BIRLESIK.md",
    "230_maker_spread.py", "231_test_maker_spread.py",
    "232_maker_spread_ledger.jsonl", "233_SON_SENARYO.md",
    "234_sistem_durumu.py", "235_test_sistem_durumu_sayfasi.py",
    "236_kullanici_karari.py", "237_test_kullanici_karari.py",
    "238_kullanici_emir.py", "239_test_kullanici_emir.py",
    "240_akilli_yaptirim.py", "241_akilli_yaptirim_sayfasi.py",
    "242_test_akilli_yaptirim.py", "243_kullanici_kurallari.py",
    "244_kurallarim_sayfasi.py", "245_test_kullanici_kurallari.py",
    "246_SISTEM_YETENEKLERI.md", "247_grid_strateji.py",
    "248_arbitraj.py", "249_grid_ve_arbitraj_sayfasi.py",
    "250_test_grid_ve_arbitraj.py", "251_sermaye_rotasyonu.py",
    "252_sermaye_rotasyonu_sayfasi.py", "253_test_sermaye_rotasyonu.py",
    "254_SERMAYE_ROTASYON_OLCUMU.md", "255_KURAL_VERME_KILAVUZU.md",
    "256_sembol_katalogu.py", "257_test_sembol_katalogu.py",
    "258_kapsamli_tarama.py", "259_kapsamli_tarama_sayfasi.py",
    "260_test_kapsamli_tarama.py", "261_acil_denetim.py",
    "262_acil_denetim_sayfasi.py", "263_test_acil_denetim.py",
    "264_otonom_durum.py", "265_test_otonom_durum_paneli.py",
    "266_bnb_try_donusum.py", "267_test_bnb_try_donusum.py",
    "268_otonom_fonlama.py", "269_test_otonom_fonlama.py",
    "270_fee_guard.py", "271_test_fee_guard.py",
    "272_kar_tahmini.py", "273_test_kar_tahmini.py",
    "274_net_edge.py", "275_test_net_edge.py",
    "276_rotasyon.py", "277_test_rotasyon.py",
    "278_akilli_giris.py", "279_test_akilli_giris.py",
    "280_gercek_varliklar.py", "281_test_gercek_varliklar.py",
    "282_varliklarim_sayfasi.py", "283_gercek_varliklar_dart",
    "284_maker_emir.py", "285_test_maker_emir.py",
    "286_statistiksel_edge.py", "287_test_statistiksel_edge.py",
    "288_firsat_avcilari.py", "289_test_firsat_avcilari.py",
    "290_coklu_test.py", "291_test_coklu_test.py",
    "292_risk_brakes_haftalik.py", "293_test_haftalik_zarar.py",
    "294_kimlik_yonetimi.py", "295_kimlik_ve_erisim.py",
    "296_test_kimlik_yonetimi.py",
    "297_sifre_kasasi.py", "298_admin_gozlem.py",
    "299_yonetim_merkezi.py", "300_test_admin_gozlem.py",
    "301_kar_odakli_strateji.py", "302_kar_stratejisi.py",
    "303_test_kar_odakli_strateji.py",
    "304_tr_book.py", "305_test_tr_book.py",
    "306_pazar_korumasi.py", "307_piyasa_korumasi.py",
    "308_test_pazar_korumasi.py",
    "309_otonom_yetki.py", "310_otonom_yetki_sayfasi.py",
    "311_test_otonom_yetki.py", "312_sistem_saglik_kontrolu.py",
    "91_DURUM_VE_GOREVLER.md", "92_HATA_VE_DENETIM_LOGU.md",
    "93_SISTEM_DURUMU.json", "95_DENETIM_VE_TEST_LOGU.md",
)


def test_audit_zip_contains_current_evidence():
    zip_path = ROOT / "DENETIM_PAKETI.zip"
    assert zip_path.exists(), "denetim paketi sıkıştırılmamış"
    with zipfile.ZipFile(zip_path) as zf:
        names = {Path(n).name for n in zf.namelist()}
    eksik = [n for n in GEREKLILER if n not in names]
    assert not eksik, f"denetim paketinde eksik kanıt: {eksik}"


def test_manifest_hashes_match_packaged_evidence():
    """::DEV181 — paketteki her kanıt dosyasının SHA256'sı doğrulanır."""
    zip_path = ROOT / "DENETIM_PAKETI.zip"
    with zipfile.ZipFile(zip_path) as zf:
        names = {Path(n).name: n for n in zf.namelist()}
        assert "000_MANIFEST.json" in names
        manifest = json.loads(zf.read(names["000_MANIFEST.json"]))
        rows = manifest.get("dosyalar", [])
        assert len(rows) >= 40
        for row in rows:
            name = str(row["dosya"])
            assert name in names, f"manifestte olup pakette olmayan kanıt: {name}"
            digest = hashlib.sha256(zf.read(names[name])).hexdigest()
            assert digest == str(row["sha256"]).lower()


def test_packaging_script_is_single_source():
    script = ROOT / "hazirla_denetim_paketi.ps1"
    assert script.exists()
    text = script.read_text(encoding="utf-8-sig")
    for needed in ("ui/alert_feed.py", "ui/alert_text.py",
                   "ui/mirror_sequence.py", "streamlit_app.py",
                   "Compress-Archive"):
        assert needed in text
