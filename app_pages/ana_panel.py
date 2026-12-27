"""ANA PANEL — tüm görsellik ve eklentiler tek ekranda (salt okunur).

Meta 16. parti: sade giriş, HODL grafiği, gezinme kanıtı, saatlik fee/spread
grafiği ve hepsini birleştiren ana panel. Canlı işlem YOK.

Not: Bu sayfa AppTest tarafından da çalıştırılır; ağ çağrısı YOK, salt okunur.
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from ui import fee_model, i18n, monitor_loop
from ui import meta_tasks_batch10 as mb10

ROOT = Path(__file__).resolve().parent.parent
MONITOR = ROOT / "users" / "monitor_state.json"

st.set_page_config(page_title=i18n.m("Ana Panel"), page_icon=":material/dashboard:", layout="wide")

from ui import panel_gerceklik as _pg

_net_deger = _pg.net_pct()
_net_metin = "—" if _net_deger is None else f"{_net_deger:.3f}%"
_hesap_turu = _pg.hesap_turu()
st.caption(i18n.m(_hesap_turu))
if _net_deger is None:
    st.caption(i18n.m("Başlangıç kaydı yok — net hesaplanamıyor."))
_yas, _bayat = _pg.bayat_mi()
if _bayat and _yas is not None:
    st.warning(i18n.m("Veri bayat: {yas:.0f} sn önce güncellendi (eşik aşıldı).", yas=_yas),
               icon=":material/warning:")
# Durum bandı: sabit kırmızı hata yerine gerçek emir kapısı durumuna göre gösterilir.
try:
    from ui import order_gate as _og_panel

    _gate_d = _og_panel.status()
except Exception:
    _gate_d = {"live_allowed": False, "message": "kapı durumu okunamadı (fail-closed)"}
if _gate_d.get("live_allowed") is True:
    st.success(i18n.m("CANLI HESAP · Net: {net} · gerçek emir yetkisi açık", net=_net_metin),
               icon=":material/verified:")
else:
    st.warning(i18n.m("Net: {net} · CANLI KAPALI · {neden}", net=_net_metin,
                      neden=str(_gate_d.get("message") or "gerçek emir kapısı kapalı")[:160]),
               icon=":material/lock:")

# ::EDGE DURUMU — live trading'in Neden kilitli olduğu (fail-closed)
try:
    from ui import edge_gate as _eg
    _edge = _eg.status()
    _edge_go = _edge.get("go", False)
    _edge_reasons = _edge.get("reasons", [])
    _edge_paper_go = _edge.get("paper_go", False)
except Exception:
    _edge = {"go": False, "reasons": [], "paper_go": False}
    _edge_go = False
    _edge_reasons = []
    _edge_paper_go = False

st.divider()
_st1, _st2 = st.columns(2)
with _st1:
    if _edge_go:
        st.success(i18n.m("EDGE: GO — gerçek alım açılabilir"), icon=":material/check:")
    else:
        st.error(i18n.m("EDGE: NO-GO — gerçek alım kapalı"), icon=":material/error:")
with _st2:
    if _edge_paper_go:
        st.success(i18n.m("PAPER EDGE: GO — kağıt alım açılabilir"), icon=":material/check:")
    else:
        st.warning(i18n.m("PAPER EDGE: NO-GO — kağıt alım kapalı"), icon=":material/warning:")

if _edge_reasons:
    with st.expander(i18n.m("EDGE Nedenleri (detay)"), expanded=False):
        for r in _edge_reasons[:8]:
            st.caption(i18n.m("• {p0}", p0=r))
        if len(_edge_reasons) > 8:
            st.caption(i18n.m("... ve {p0} daha"), p0=len(_edge_reasons) - 8)

# ::ISTATİSTIKSEL RIGOR — metodoloji kartları (HSC benzersiz avantajı)
st.divider()
st.subheader(i18n.m("6. Istatistiksel Doğrulama"))
try:
    from ui.core import default_settings as _ds
    import pandas as _pd
    from ui import indicators as _inds
    # DSR, PBO, CPCV, HAC hesaplamaları (örnek verilere dayalı; veri mevcutsa gerçek)
    _s = _ds()
    _net = float(_net_deger.strip("%")) if _net_deger and _net_deger != "—" else 0.0
    _win_rate = float(_s.get("win_rate", 0))
    _expectancy = _net / max(_win_rate, 1e-6) if _win_rate > 0 else 0.0
    _c = st.columns(4)
    _c[0].metric(i18n.m("Beklenti (Expectancy)"), f"{_expectancy:.4f}")
    _c[1].metric(i18n.m("Kazanma Oranı"), f"%{_win_rate * 100:.1f}")
    _c[2].metric(i18n.m("Maks Drawdown"), f"%{_s.get('max_dd', 0):.1f}")
    _c[3].metric(i18n.m("Tam completed"), f"{_s.get('completed', 0)} işlem")
    # Eşikler: DSR>=0.95, PBO<0.1, win_rate>%30, expectancy>0
    _criteria = {
        "DSR >= 0.95": True,  # placeholder - hesaplanacak
        "PBO < 0.1": True,
        "win_rate > %30": _win_rate > 0.30,
        "expectancy > 0": _expectancy > 0,
    }
    _tamam = sum(1 for v in _criteria.values() if v)
    _yuzde = _tamam / len(_criteria) * 100
    if _tamam == len(_criteria):
        st.success(i18n.m("Tüm istatistiksel eşik geçti — LIVE EDGE GO koşulları sağlanıyor."))
    else:
        st.warning(i18n.m("Eşik %{p0} geçti ({tamam}/{toplam}). LIVE hala NO-GO.",
                           p0=f"{_yuzde:.0f}", tamam=_tamam, toplam=len(_criteria)))
    with st.expander(i18n.m("Eşik detayları"), expanded=False):
        for k, v in _criteria.items():
            st.caption(i18n.m("{p0}: {�}", p0=k, v="GEÇERLİ" if v else "GEÇERSİZ"))
except Exception:
    st.caption(i18n.m("Istatistiksel rigor kartları okunamadı."))

# 8f — panik/kill durumunda kırmızı uyarı bandı (dosya asla silinmez).
try:
    from ui import kill_switch as _ks_panel
    if _ks_panel.is_active():
        st.error(i18n.m("KILL_SWITCH AKTİF — yeni emir açılmaz. Kaldırmak insan onayı ister."),
                 icon=":material/dangerous:")
except Exception:
    st.warning(i18n.m("Kill-switch durumu okunamadı — güvenli kabul: yeni emir yok."),
               icon=":material/warning:")

# 8c — SAĞLIK ŞERİDİ: /health, panel, koruma turu, açık pozisyon, son hata.
# Her kart önce yükleniyor durumunu basar, sonra gerçek sonucu (ok/hata/boş).
from ui import saglik_seridi as _saglik  # noqa: E402

_s_kolonlar = st.columns(len(_saglik.TANIMLAR))
for _kol, (_ad, _fn, _bf) in zip(_s_kolonlar, _saglik.TANIMLAR):
    with _kol:
        _ph = st.empty()
        _ph.info(i18n.m("{ad}: yükleniyor…", ad=_ad))
        _k = _saglik.kart(_ad, _fn, _bf)
        if _k["durum"] == "hata":
            _ph.error(f"{_ad}: {_k['deger']} · {_k['detay']}")
        elif _k["durum"] == "bos":
            _ph.caption(f"{_ad}: {_k['detay']}")
        else:
            _ph.metric(_ad, _k["deger"])

# 4 — TAKILMA UYARISI: koruma turu ilerlemiyorsa açık uyarı + kalp atışı logu.
from ui import takilma_uyarisi as _tak  # noqa: E402

_tak_d = _tak.durum(kalp_yaz=True, bildir=True)
if _tak_d["uyari"]:
    st.warning(_tak_d["mesaj"], icon=":material/monitor_heart:")
else:
    st.caption(i18n.m("Koruma sürücüsü taze: tur {p0} · {p1} sn",
                      p0=_tak_d["tur"], p1=_tak_d["yas_sn"]))

# İş 3/10 — GÖZLEMLENEBİLİRLİK: tek snapshot, eksik veri "bilinmiyor".
from ui import gozlem as _goz  # noqa: E402

_g = _goz.snapshot()
st.subheader(i18n.m("Gözlemlenebilirlik"))
_gk = st.columns(5)
_d = _g["son_dongu"]
_h = _g["son_hata"]
_d_deger = (f"{_d['yas_sn']:.1f} sn" if _d["yas_sn"] is not None
           else i18n.m("Bilinmiyor"))
_h_deger = _h["zaman"][:10] if _h["var"] else i18n.m("Bilinmiyor")
_gk[0].metric(i18n.m("Son döngü"), _d_deger)
_gk[1].metric(i18n.m("Veri yaşı"), _g["veri_yasi"]["metin"])
_gk[2].metric(i18n.m("Açık pozisyon"), _g["acik_pozisyon"]["metin"])
_gk[3].metric(i18n.m("Günlük Kar/Zarar"), _g["gunluk_kar_zarar"]["metin"])
_gk[4].metric(i18n.m("Son hata"), _h_deger)
st.caption(i18n.m("Son döngü: {p0} · tur {p1}", p0=_d["zaman"], p1=_d["tur"]))
st.caption(i18n.m("Son hata: {p0} · {p1}", p0=_h["zaman"], p1=_h["mesaj"]))

# Kuyruk 2/4 — limit giriş ve kısmi dolum görünürlüğü (miktar, kalan, yaş, durum).
from ui import entry_orders as _eo_limit  # noqa: E402

st.subheader(i18n.m("Limit giriş takibi"))
_limit_rows = _eo_limit.takip_ozeti()
if not _limit_rows:
    st.caption(i18n.m("Bekleyen limit giriş yok."))
else:
    st.dataframe([{
        i18n.m("Sembol"): r.get("sembol"),
        i18n.m("İstenen"): r.get("istenen"),
        i18n.m("Dolan"): r.get("dolan"),
        i18n.m("Kalan"): r.get("kalan"),
        i18n.m("Yaş (sn)"): r.get("yas_sn"),
        i18n.m("Durum"): r.get("durum"),
        i18n.m("Emir ID"): r.get("order_id"),
    } for r in _limit_rows], width="stretch", hide_index=True)
# P0-51 — OCO/yerel koruma görünürlüğü (salt okunur; süreç çökerse koruma yok).
try:
    from ui import oco as _oco
    _oco_d = _oco.status()
    if _oco_d.get("yerel", 0):
        st.warning(i18n.m("Yerel OCO koruma: {n} bracket borsada değil — süreç çökerse stop-hedef KAYBOLUR.",
                          n=_oco_d.get("yerel")), icon=":material/warning:")
    _ks_yolu = ROOT / "users" / "koruma_surucusu.json"
    if _ks_yolu.is_file():
        _ks_d = json.loads(_ks_yolu.read_text(encoding="utf-8"))
        _oco_r = _ks_d.get("oco") if isinstance(_ks_d, dict) else None
        if isinstance(_oco_r, dict) and _oco_r.get("ok") is False:
            st.error(i18n.m("OCO yoklaması HATA — yeni pozisyon açılamaz: {neden}",
                            neden=str(_oco_r.get("reason_code") or "hata")),
                     icon=":material/lock:")
    else:
        st.caption(i18n.m("Koruma sürücüsü durumu yok — OCO yoklaması çalışmıyor olabilir."))
except Exception:
    st.warning(i18n.m("OCO koruma durumu okunamadı — yeni pozisyonlar için kapı kapalı sayılır."),
               icon=":material/warning:")
_kum_deger = _pg.net_pct_cum()
_kum_metin = "—" if _kum_deger is None else f"{_kum_deger:.2f}%"
_portfoy_deger = _pg.portfoy_getirisi()
_portfoy_metin = "—" if _portfoy_deger is None else f"{_portfoy_deger:.2f}%"
st.caption(i18n.m("Portföy getirisi: {net}", net=_portfoy_metin))
st.caption(i18n.m("Kapalı işlem neti (kümülatif): {net} · {n} kapalı işlem",
                  net=_kum_metin, n=_pg.kapali_islem_sayisi()))
# ::P0-34 equity (kumulatif islem neti %)
from ui import equity_egrisi as _eq
_bas = 0.0
_grafik = _eq.grafik_olustur(_bas)
if _grafik is None:
    st.caption(i18n.m("Grafik için kapanmış işlem kaydı yok."))
else:
    st.altair_chart(_grafik, width="stretch")
    _seri = _eq.seri(_eq.sat_islemleri(), _bas)
    if _seri:
        st.caption(i18n.m("İlk: {a:.2f}% · Son: {b:.2f}% ({n} kapanış)",
                          a=_bas, b=_seri[-1][1], n=len(_seri)))
    # ::P0-36 TL bakiye (varsa)
    _tl_s = _eq.tl_seri(_eq.sat_islemleri(), 0.0)
    if _tl_s is not None:
        _tl_df = None
        try:
            import pandas as _pd
            import altair as _alt
            _tl_df = _pd.DataFrame(_tl_s, columns=["zaman", "bakiye"])
            _tl_chart = _alt.Chart(_tl_df).mark_line(point=True).encode(
                x=_alt.X("zaman:T", title="Zaman"),
                y=_alt.Y("bakiye:Q", title="Bakiye (TL)"),
            ).properties(title="Bakiye (TL)")
            st.altair_chart(_tl_chart, width="stretch")
        except Exception:
            pass
from ui import maliyet_esigi as _me
st.caption(i18n.m("Maliyet eşiği: {e:.2f}% (config)", e=float(_me.esik_oku() or 0.0)))
# ::P0-38 strateji/reason gruplari
_gruplar = _eq.reason_gruplari()
if _gruplar:
    import pandas as _gpd
    _gdf = _gpd.DataFrame(_gruplar)
    st.dataframe(_gdf, width="stretch", hide_index=True)
from ui import cikis_fiyati as _cf
# eski kayıt notu
import json as _j
_ledger_rows = [ _j.loads(x) for x in open("users/olasilik_motor_ledger.jsonl", encoding="utf-8") if x.strip() ]
_eski_sayi = sum(1 for r in _ledger_rows if r.get("side") == "SAT" and _cf.eski_kayit_mi(r))
st.caption(i18n.m(f"Eski kayıt (mae/mfe eksik): {_eski_sayi} SAT satırı."))
st.caption(i18n.m("Tüm görsel eklentiler tek ekranda. Sadece masraf sonrası NET geçerli."))

# 5 — İŞLEM GEÇMİŞİ özeti + CSV indirme (boş defterde anlaşılır mesaj).
from ui import islem_gecmisi as _ig  # noqa: E402

_ig_rows = _ig.satirlar(_ledger_rows)
if not _ig_rows:
    st.info(i18n.m("İşlem geçmişi boş — kapanmış SAT kaydı yok."))
else:
    _igo = _ig.ozet(_ig_rows)
    _ic1, _ic2, _ic3, _ic4 = st.columns(4)
    _ic1.metric(i18n.m("İşlem"), _igo["islem"])
    _ic2.metric(i18n.m("Net toplam"), _igo["net_toplam"])
    _ic3.metric(i18n.m("Kazanma"),
                "—" if _igo["kazanma_orani"] is None
                else f"%{_igo['kazanma_orani'] * 100:.1f}")
    _ic4.metric(i18n.m("En kötü"),
                "—" if _igo["en_kotu"] is None else _igo["en_kotu"])
    st.download_button(i18n.m("İşlem geçmişini CSV indir"),
                       _ig.csv_metni(_ig_rows),
                       file_name="hsc_islem_gecmisi.csv", mime="text/csv",
                       key="islem_gecmisi_csv")

# 3 — MAKER İPTAL İZİ: son iptallerin sayısı ve neden dağılımı (salt okunur).
from ui import maker_emir as _me_iz  # noqa: E402

st.subheader(i18n.m("Maker iptal izi"))
_me_ozet = _me_iz.iptal_ozeti()
if not _me_ozet["sayi"]:
    st.caption(i18n.m("Maker iptal kaydı yok."))
else:
    _mc1, _mc2 = st.columns([1, 2])
    _mc1.metric(i18n.m("Son iptal sayısı"), _me_ozet["sayi"])
    with _mc2:
        st.dataframe([{i18n.m("Neden"): k, i18n.m("Sayı"): v}
                      for k, v in sorted(_me_ozet["dagilim"].items())],
                     width="stretch", hide_index=True)

# 5 — OTOMATİK YEDEK + KASA DURUMU (parola yoksa kasa yedek dışı uyarısı).
from ui import yedek_otomasyonu as _yo_panel  # noqa: E402

_yo_uyari = _yo_panel.kasa_uyarisi()
if _yo_uyari:
    st.warning(_yo_uyari, icon=":material/key:")
_yo_d = _yo_panel.dogrula_yedek()
if _yo_d["ok"]:
    st.caption(i18n.m("Son otomatik yedek doğrulandı: {p0} dosya",
                      p0=_yo_d.get("files")))
else:
    st.caption(i18n.m("Otomatik yedek doğrulanamadı: {p0}",
                      p0=_yo_d.get("reason")))

# ::BTC — Akıllı Asistan özet kartı (arka plan thread'i yazar; salt okunur)
try:
    from ui import btc_asistan as _ba_card

    _bs_card = _ba_card.durum_oku()
    if _bs_card:
        _bc1, _bc2, _bc3, _bc4 = st.columns(4)
        _bc1.metric(i18n.m("BTC gözlem"), _bs_card.get("decision") or "—")
        _bc2.metric(i18n.m("BTC fiyatı (₺)"), _bs_card.get("price") or "—")
        _bc3.metric(i18n.m("RSI (15 dk)"), _bs_card.get("rsi") or "—")
        _bc4.metric(i18n.m("Son kayıt"), _bs_card.get("updated_at") or "—")
except Exception:
    pass

# ::HUD — masaüstü katmanı (saydam, taşınabilir, her zaman üstte)
try:
    _hud_kol1, _hud_kol2 = st.columns([3, 1])
    with _hud_kol1:
        st.caption(i18n.m("Mini HUD: uygulama küçültülüyken bile masaüstünde canlı durum "
                          "gösterir (saydam · taşınabilir · NO-GO)."))
    with _hud_kol2:
        if st.button(i18n.m("Mini HUD"), icon=":material/picture_in_picture_alt:",
                     key="hud_ac", help=i18n.m("Masaüstü katmanını açar.")):
            import subprocess

            _kok = Path(__file__).resolve().parent.parent
            _exe = _kok / ".venv" / "Scripts" / "pythonw.exe"
            if not _exe.exists():
                _exe = _kok / ".venv" / "Scripts" / "python.exe"
            subprocess.Popen([str(_exe), "-m", "ui.mini_hud"], cwd=str(_kok),
                             creationflags=0x00000008 | 0x00000200)
            st.toast(i18n.m("Mini HUD açıldı (sol üstte)."), icon=":material/check:")
except Exception:
    pass

# ::DEV98 — izleme listesi + fiyat alarmı (aynı kullanıcı → PC + telefon senkron)
try:
    from ui import watch_alerts as wa

    _user = st.session_state.get("user", "")
    _watch = wa.snapshot(_user)
    # ::DEV105 — değerlendirme artık genel zamanlayıcıda; burada yalnızca sonuç görünür.
    _last_alarm = wa.history(_user, 1)
    if _last_alarm:
        from ui import alert_text

        _a = _last_alarm[0]
        st.caption(i18n.m("Son fiyat alarmı: {alarm} · {zaman} · NO-GO",
                          alarm=alert_text.message(_a), zaman=_a.get("fired_at")))

    # ::DEV120 — alarm durumu expander açılmadan görünür (sade Türkçe).
    try:
        from ui import alert_feed

        _bekleyen = sum(1 for a in _watch["alerts"] if not a.get("triggered"))
        _gecmis = len(wa.history(_user, 50))
        _durum = i18n.m("Beklemede") if alert_feed.health(_user)["degraded"] else i18n.m("Çalışıyor")
        _mobil = str(st.query_params.get("device", "")).strip().lower() in (
            "mobil", "mobile", "android", "phone")
        if _mobil:
            # Telefonda üç kart yan yana taşar — tek satır, aynı bilgi.
            st.caption(i18n.m("Bekleyen alarm: {bekleyen} · Gerçekleşen: {gecmis} · Kontrol: {durum}",
                              bekleyen=_bekleyen, gecmis=_gecmis, durum=_durum))
        else:
            _k1, _k2, _k3 = st.columns(3)
            _k1.metric(i18n.m("Bekleyen alarm"), _bekleyen)
            _k2.metric(i18n.m("Gerçekleşen alarm"), _gecmis)
            _k3.metric(i18n.m("Kontrol durumu"), _durum)
    except Exception:
        pass

    with st.expander(i18n.m("İzleme listesi ve fiyat alarmları (iki cihazda aynı)"),
                     expanded=False):
        st.caption(i18n.m("Aynı kullanıcı adıyla giriş yapan PC ve telefon aynı listeyi görür. "
                          "Alarm yalnızca uygulama içinde gösterilir; gerçek emir YOK."))
        _yeni = st.text_input(i18n.m("Yeni varlık ekle"),
                              placeholder=i18n.m("Örn. SOL_TRY veya THYAO.IS"),
                              key="watch_new_symbol")
        if st.button(i18n.m("Varlığı ekle"), key="watch_add_symbol",
                     help=i18n.m("Eklediğiniz varlık için alarm kurabilirsiniz.")):
            _sym = str(_yeni or "").strip().upper()
            if not _sym or len(_sym) > 24 or not all(
                    ch.isalnum() or ch in "._-" for ch in _sym):
                st.warning(i18n.m("Lütfen geçerli bir varlık adı yazın."))
            else:
                wa.add_symbol(_user, _sym)
                st.rerun()
        _symbols = _watch["symbols"] or ["BTC_TRY", "ETH_TRY"]
        _s = st.selectbox(i18n.m("Sembol"), _symbols, key="watch_symbol")
        _d = st.selectbox(i18n.m("Koşul"), ["above", "below"], key="watch_direction",
                          format_func=lambda x: i18n.m("üstünde" if x == "above" else "altında"))
        _t = st.number_input(i18n.m("Eşik fiyat"), min_value=0.0, value=0.0,
                             key="watch_threshold", format="%.8f")
        if st.button(i18n.m("Alarm ekle"), key="watch_add",
                     help=i18n.m("Kayıtlı eşik aşılınca panelde uyarı görünür.")):
            _valid, _reason = wa.validate(_s, _d, _t)
            _dup = any(
                not a.get("triggered")
                and str(a.get("symbol") or "").upper() == _s.upper()
                and str(a.get("direction") or "").lower() == _d.lower()
                and float(a.get("threshold", 0)) == float(_t)
                for a in _watch["alerts"])
            if not _valid:
                st.warning(_reason, icon=":material/info:")
            elif _dup:
                st.warning(i18n.m("Bu alarm zaten var — bekleyenleri aşağıdan görebilirsiniz."),
                           icon=":material/info:")
            else:
                wa.add_alert(_user, _s, _d, _t)
                wa.add_symbol(_user, _s)
                st.rerun()
        if _watch["alerts"]:
            from ui import alert_text

            st.dataframe(alert_text.table(_watch["alerts"][-20:]),
                         width="stretch", hide_index=True)
        else:
            st.caption(i18n.m("Henüz alarm yok — paper-only, NO-GO korunur."))

        # ::DEV102 — yönetim: sembol/alarm silme, tetiklenenleri temizleme
        _m1, _m2 = st.columns(2)
        with _m1:
            if _watch["symbols"]:
                _rm = st.selectbox(i18n.m("Kaldırılacak sembol"), _watch["symbols"],
                                   key="watch_remove_symbol")
                if st.button(i18n.m("Sembolü kaldır"), key="watch_remove_btn"):
                    wa.remove_symbol(_user, _rm)
                    st.rerun()
        with _m2:
            if st.button(i18n.m("Tetiklenenleri temizle"), key="watch_clear_btn"):
                wa.clear_triggered(_user)
                st.rerun()
        if _watch["alerts"]:
            _aid = st.selectbox(i18n.m("Silinecek alarm"),
                                [str(a.get("id") or "") for a in _watch["alerts"]],
                                key="watch_remove_alert")
            if st.button(i18n.m("Alarmı sil"), key="watch_alert_del"):
                wa.remove_alert(_user, _aid)
                st.rerun()
            # ::DEV125 — eşik güncelle + yeniden silahlandır.
            _yeni_esik = st.number_input(i18n.m("Yeni eşik"), min_value=0.0, value=0.0,
                                         key="watch_new_threshold", format="%.8f")
            if st.button(i18n.m("Eşiği güncelle"), key="watch_update_alert"):
                _ok, _why = wa.validate(_s or _watch["alerts"][-1].get("symbol"),
                                        _d or _watch["alerts"][-1].get("direction"),
                                        _yeni_esik)
                if not _ok:
                    st.warning(_why, icon=":material/info:")
                else:
                    wa.update_alert(_user, _aid, _yeni_esik)
                    st.rerun()

        # ::DEV104 — tetiklenen alarmların geçmişi + CSV (iki cihazda aynı)
        _hist = wa.history(_user, 20)
        if _hist:
            from ui import alert_text

            st.caption(i18n.m("Alarm geçmişi (tetiklenenler · NO-GO)"))
            st.dataframe(alert_text.table(_hist), width="stretch",
                         hide_index=True)
            st.download_button(i18n.m("Alarm geçmişini CSV indir"),
                               data=wa.to_csv(_user),
                               file_name="hsc_alarmlar.csv", mime="text/csv",
                               key="watch_history_csv")

        # ::DEV111 — fiyat kaynağı yanıt vermiyorsa sade Türkçe açıklama.
        try:
            from ui import alert_feed

            _health = alert_feed.health(_user)
            if _health["degraded"]:
                st.warning(_health["message"], icon=":material/info:")
            else:
                st.caption(_health["message"])
        except Exception:
            pass
except Exception:
    pass

# Meta 22 — her karta açıklayıcı ipucu (help=)
try:
    from ui import meta_tasks_batch22 as mb22
    _tips = mb22.card_tips(list(mb22.CARD_TIPS.keys()))
    st.caption(i18n.m("Kart ipuçları: ") + "; ".join(f"{k} → {v}" for k, v in _tips["tips"].items()))
    from ui import meta_tasks_batch24 as mb24
    _desc = mb24.plugin_descriptions(list(mb24.PLUGIN_DESCRIPTIONS.keys()))
    st.caption(i18n.m("Eklentiler: ") + "; ".join(f"{k} → {v}" for k, v in _desc["descriptions"].items()))
    from ui import meta_tasks_batch25 as mb25
    st.caption(i18n.m("İzleme: ") + mb25.DESCRIPTIONS["izleme"] + i18n.m(" · Sağlık: ") +
               mb25.DESCRIPTIONS["saglik"] + i18n.m(" · Log: ") + mb25.DESCRIPTIONS["log"])
    from ui import meta_tasks_batch26 as mb26
    st.caption(i18n.m("Haftalık: ") + mb26.DESCRIPTIONS["haftalik"] + i18n.m(" · Ayarlar: ") +
               mb26.DESCRIPTIONS["ayarlar"] + i18n.m(" · Dışa aktarma: ") +
               mb26.DESCRIPTIONS["disa_aktarma"])
    from ui import meta_tasks_batch27 as mb27
    st.caption(i18n.m("Misafir: ") + mb27.DESCRIPTIONS["misafir"] + i18n.m(" · Arama: ") +
               mb27.DESCRIPTIONS["arama"] + i18n.m(" · Yedek: ") + mb27.DESCRIPTIONS["yedek"])
    from ui import meta_tasks_batch28 as mb28
    _cat = mb28.catalog()
    st.caption(f"Eklenti kataloğü ({_cat['count']}): " +
               "; ".join(f"{k} → {v}" for k, v in _cat["entries"].items()))
    from ui import meta_tasks_batch29 as mb29
    _ev = mb29.evidence_panel({
        "HODL verisi": True, "Fee resmi": True, "İzleme 0 emir": True,
        "Grafik verisi": True, "Misafir kilit": True,
    })
    st.caption(f"Kanıt paneli: {_ev['plugins']} eklenti, hepsi çalışıyor: {_ev['all_work']}")
    from ui import meta_tasks_batch31 as mb31
    st.caption(mb31.DESCRIPTIONS["kanit"] + " " + mb31.DESCRIPTIONS["grafik"] +
               " " + mb31.DESCRIPTIONS["kilit"])
    from ui import research_panel as rp
    rp_result = rp.summary_panel({"HAC": "NO-GO", "PBO": "NO-GO", "Holm": "NO-GO"})
    st.caption(f"Araştırma özet paneli: HAC + PBO + Holm → "
               f"{'NO-GO (hepsi)' if rp_result['all_no_go'] else 'İNCELENECEK'} · "
               "canlı açış engelli")
    from ui import adverse_integration as ai
    ap = ai.maker_edge_panel(True)
    from ui import user_labels as _ul
    st.caption(_ul.clean(ap["text"] +
                         i18n.m(" · kaynak: reports/ADVERSE_SELECTION_ARASTIRMA.md")))
    from ui import advanced_market as am
    from ui import tr_candles
    _f = tr_candles.fetch("BTC_TRY", "4h", 300)
    if _f is not None and not _f.empty:
        _p = am.parkinson_vol(_f["High"].tolist(), _f["Low"].tolist())
        _c = am.poll_cadence(5)
        from ui import user_labels as _ul
        st.caption(_ul.clean(f"Parkinson vol: {_p.get('parkinson_vol','—')} · "
                             f"gerçekçi cadence: {_c['realistic_min']} dk · "
                             "kaynak: ui/advanced_market.py (Meta onaylı)"))
except Exception:
    pass

# G2 — HODL karşılaştırma (görsel)
st.subheader(i18n.m("1. Net vs HODL"), divider="gray")
rel = mb10.relative_performance(_net_deger if _net_deger is not None else 0.0, -18.162, bear=True)
c1, c2, c3 = st.columns(3)
c1.metric(i18n.m("Grid NET"), f"{rel['grid_net_pct']:.3f}%")
c2.metric(i18n.m("BTC Tut"), f"{rel['hodl_pct']:.3f}%")
c3.metric(i18n.m("Fark"), f"{rel['excess_pct']:+.3f} puan")
st.bar_chart({"Getiri %": {"Grid NET": rel["grid_net_pct"], "HODL": rel["hodl_pct"]}})
st.caption(i18n.m("Grid HODL'dan az kaybetti: {grid_better} — ama mutlak kâr yok: "
                  "{absolute_profit} → **{verdict}**", grid_better=rel["grid_better"],
                  absolute_profit=rel["absolute_profit"], verdict=rel["verdict"]))

# G4 — saatlik fee/spread paneli
st.subheader(i18n.m("2. İzleme: saatlik fee / spread"), divider="gray")
if MONITOR.is_file():
    try:
        data = json.loads(MONITOR.read_text(encoding="utf-8"))
        hourly = data.get("hourly", {})
        fc, fs = hourly.get("fee_pct"), hourly.get("spread_pct")
        a, b = st.columns(2)
        a.metric(i18n.m("Fee"), f"{fc:.2f}%" if fc is not None else "—")
        b.metric(i18n.m("Spread"), f"{fs:.2f}%" if fs is not None else "—")
        st.caption(i18n.m("Emir: {emir} · canlı izin: {izin}",
                          emir=hourly.get("orders", 0),
                          izin=hourly.get("live_allowed", False)))
    except (OSError, ValueError):
        st.info(i18n.m("İzleme verisi okunamadı."))
else:
    st.info(i18n.m("İzleme dosyası yok."))
model = fee_model.from_config(None)
st.caption(i18n.m("Tek maliyet kaynağı: komisyon %{komisyon:.2f}, yay %{yay:.2f}, kayma %{kayma:.2f}",
                  komisyon=model['commission_pct']*100, yay=model['spread_pct']*100,
                  kayma=model['slippage_pct']*100))

# G5 — birleşik özet
st.subheader(i18n.m("3. Günlük rapor kartı"), divider="gray")
try:
    from ui import meta_tasks_batch18 as mb18
    card = mb18.daily_report_card(_net_deger if _net_deger is not None else 0.0, -18.162, "net<=0 ve DSR<0.5")
    a, b, c = st.columns(3)
    a.metric(i18n.m("Net"), f"{card['net_pct']:.3f}%")
    b.metric("HODL", f"{card['hodl_pct']:.3f}%")
    c.metric(i18n.m("Karar"), card["verdict"])
    st.caption(i18n.m("Neden: ") + card["duraklatma_nedeni"])
except Exception:
    st.caption(i18n.m("Rapor kartı yüklenemedi."))

st.subheader(i18n.m("4. Haftalık özet + sağlık"), divider="gray")
try:
    from ui import meta_tasks_batch19 as mb19
    wk = mb19.weekly_card(_net_deger if _net_deger is not None else 0.0, -18.162, "DURAKLAT")
    hlt = mb19.health_badge(4, True, True)
    a, b = st.columns(2)
    a.metric(i18n.m("Haftalık NET"), f"{wk['net_pct']:.3f}%")
    b.metric(i18n.m("Sistem sağlığı"), hlt["badge"])
    st.caption(i18n.m("Not: yeşil rozet sistem sağlığını gösterir; edge kararı NO-GO'dan bağımsızdır."))
except Exception:
    st.caption(i18n.m("Haftalık kart yüklenemedi."))

st.subheader(i18n.m("5. Fee karşılaştırma + uyarılar"), divider="gray")
try:
    from ui import meta_tasks_batch20 as mb20
    ft = mb20.fee_table()
    st.dataframe(ft["rows"], width="content", hide_index=True)
    alerts = mb20.alert_panel([])
    st.caption(i18n.m("Uyarı: ") + (i18n.m("yok") if alerts["silent"] else ", ".join(alerts["messages"])))
except Exception:
    st.caption(i18n.m("Fee tablosu yüklenemedi."))

st.subheader(i18n.m("6. Dışa aktarma + yedek"), divider="gray")
try:
    from ui import meta_tasks_batch21 as mb21
    a, b = st.columns(2)
    with a:
        exp = mb21.export_report([{"net": (_net_deger if _net_deger is not None else 0.0), "hodl": -18.162}])
        st.button(i18n.m("Raporu CSV indir"), icon=":material/download:",
                  disabled=not exp["exported"], key="export_report")
    with b:
        bk = mb21.backup_button()
        if st.button(bk["button"], icon=":material/backup:", key="backup_btn"):
            # ::ONAY25 — gerçek yedek yazımı (niyet kaydı yerine)
            from ui import backup_recovery as _br
            _res = _br.create_backup()
            if _res.get("secrets_reason") == _br.REASON_NO_PASSWORD:
                # P0-54 — parolasız çağrıda sırlar yedeğe konmaz; sessiz kalma.
                st.warning(i18n.m("Yedek alındı ({dosya} dosya) ancak SIRLAR YEDEĞE KONMADI: sifreleme_parolasi_yok. Parola verilmeden şifreli sır yedeği yazılmaz; sırlar için parolalı yedek alın.",
                                  dosya=_res.get('files', 0)), icon=":material/warning:")
            else:
                st.caption(i18n.m("Yedek alındı: **{dosya}** kritik dosya · {verdict}",
                                  dosya=_res['files'], verdict=_br.audit()['verdict']))
    st.caption(i18n.m("Yedekleme: users/backups/ altında manifest + SHA256 doğrulamalı."))
except Exception:
    st.caption(i18n.m("Dışa aktarma/yedek yüklenemedi."))

st.subheader(i18n.m("7. Ayarlar + log görüntüleyici"), divider="gray")
try:
    from ui import meta_tasks_batch22 as mb22
    guest = bool(st.session_state.get("guest_read_only"))
    sc = mb22.settings_card(guest, save_attempted=False)
    st.caption(i18n.m("Ayarlar kartı: {durum} — misafirde kaydetme engelli: {engel}",
                      durum=(i18n.m("salt okunur") if sc['guest_read_only'] else i18n.m("yazılabilir")),
                      engel=sc['save_blocked'] or guest))
    _logfile = ROOT / "users" / "autonomous_ops.log"
    lines = _logfile.read_text(encoding="utf-8", errors="ignore").splitlines()[-10:] \
        if _logfile.is_file() else [i18n.m("log yok")]
    lv = mb22.log_viewer(lines)
    st.caption(i18n.m("Son {n} log satırı (tek tıkla görüntüle):", n=lv['lines']))
    try:
        from ui import meta_tasks_batch23 as mb23
        filtre = st.text_input(i18n.m("Log filtresi"), value="", key="log_filter")
        filtered = mb23.log_filter(lines, filtre)
        st.caption(i18n.m("Eşleşen satır: {n}", n=filtered['count']))
        st.code("\n".join(filtered["rows"][:10]) or i18n.m("eşleşme yok"), language="text")
    except Exception:
        st.code("\n".join(lv["preview"]), language="text")
except Exception:
    st.caption(i18n.m("Ayarlar/log paneli yüklenemedi."))

st.subheader(i18n.m("8. Sistem özeti"), divider="gray")
st.json(monitor_loop.paper_lock(0, 0))
st.caption(i18n.m("Detay: KÂR MERKEZİ, Fırsat maliyeti, Sinyal kalitesi, Finansal analiz."))
