"""KAPSAMLI TARAMA — tüm coinlerin gerçek verisiyle taranması."""
from __future__ import annotations

import streamlit as st

from ui import kapsamli_tarama as kt
from ui import sembol_katalogu as sk
from ui import i18n

st.set_page_config(page_title=i18n.m('Kapsamlı Tarama'),
                   page_icon=":material/travel_explore:", layout="wide")
st.title(i18n.m('Kapsamlı Tarama — Tüm Coinler'))
st.caption(i18n.m('Katalogdaki **tüm coinlerin** gerçek fiyat, oynaklık, hacim ve olasılık verisi taranır; popüler olmayan/düşük hacimli adaylar da değerlendirilir. **NO-GO** · emir gönderilmez.'))

c1, c2 = st.columns(2)
c1.metric(i18n.m("Katalogdaki coin"), len(sk.semboller()))
c2.metric(i18n.m("Tur maliyeti"), "%0,5")
st.caption(i18n.m('Tarama 1 dakikalık/günlük mumlardan gerçek veri okur; her aday için maliyeti aşacak hareket ve likidite kontrol edilir.'))

piyasa = st.radio(i18n.m('Piyasa'), [i18n.m("Kripto"), i18n.m("BIST hisse")],
                  horizontal=True, key="kt_piyasa")

if piyasa == i18n.m("BIST hisse"):
    from ui import bist_tarama as bst

    st.caption(i18n.m(
        'BIST hisseleri borsapy üzerinden günlük mumlarla taranır: trend '
        '(SMA20/50), 20 günlük getiri, RSI ve hacim canlılığı skorlanır. '
        'Salt okunur analizdir; **NO-GO**.'))
    varsayilan = ("THYAO, GARAN, AKBNK, ASELS, SISE, EREGL, TUPRS, "
                  "KCHOL, SAHOL, BIMAS")

    def _xu100_doldur() -> None:
        from ui import bist_tarama as _bst

        _liste = _bst.endeks_sembolleri()
        st.session_state["kt_bist_semboller"] = (
            ", ".join(_liste) if _liste else "")
        st.session_state["kt_xu100_hata"] = not bool(_liste)

    st.button(i18n.m('XU100 listesini doldur'), icon=":material/list:",
              key="kt_xu100", on_click=_xu100_doldur)
    if st.session_state.get("kt_xu100_hata"):
        st.warning(i18n.m('XU100 listesi alınamadı.'))
    metin = st.text_area(i18n.m('Semboller (virgülle)'), varsayilan,
                         key="kt_bist_semboller")
    semboller = [s.strip().upper() for s in
                 metin.replace(";", ",").split(",") if s.strip()]
    if len(semboller) > 120:
        st.warning(i18n.m('En fazla 120 sembol taranır; liste kırpıldı.'))
        semboller = semboller[:120]
    if st.button(i18n.m('BIST HİSSELERİNİ TARA'), type="primary",
                 icon=":material/play_arrow:", key="kt_bist_tara"):
        with st.spinner(i18n.m('Gerçek veriler okunuyor...')):
            st.session_state["kt_bist_sonuc"] = bst.tara(semboller)
    bsonuc = st.session_state.get("kt_bist_sonuc")
    if bsonuc:
        x, y, z = st.columns(3)
        x.metric(i18n.m('İstenen'), bsonuc["istenen"])
        y.metric(i18n.m('Okunan'), bsonuc["okunan"])
        z.metric(i18n.m('Hata'), len(bsonuc["hatalar"]))
        if bsonuc["adaylar"]:
            st.dataframe(bsonuc["adaylar"], use_container_width=True,
                         hide_index=True)
            from ui import watch_alerts as _wa

            _kullanici = st.session_state.get("user", "")
            _secenekler = [a["sembol"] for a in bsonuc["adaylar"]]
            _ilk_fiyat = float(bsonuc["adaylar"][0]["fiyat"])
            with st.expander(i18n.m('Taramadan alarm kur'),
                             expanded=False):
                _sec = st.multiselect(i18n.m('Semboller'), _secenekler,
                                      default=_secenekler[:3],
                                      key="kt_alarm_sec")
                _yon = st.selectbox(
                    i18n.m('Koşul'), ["above", "below"],
                    format_func=lambda x: i18n.m(
                        'üstünde' if x == 'above' else 'altında'),
                    key="kt_alarm_yon")
                _esik = st.number_input(i18n.m('Eşik fiyat (TL)'),
                                        min_value=0.0, value=_ilk_fiyat,
                                        key="kt_alarm_esik")
                if st.button(i18n.m('Alarm kur'), key="kt_alarm_ekle"):
                    _eklenen = 0
                    for _s in _sec:
                        _ok, _neden = _wa.validate(_s, _yon, _esik)
                        if _ok:
                            _wa.add_alert(_kullanici, _s, _yon, _esik)
                            _wa.add_symbol(_kullanici, _s)
                            _eklenen += 1
                        else:
                            st.warning(f"{_s}: {_neden}")
                    if _eklenen:
                        st.success(i18n.m(
                            '{p0} alarm kuruldu. Eşik aşılınca panelde uyarı '
                            'görünür; gerçek emir YOK (NO-GO).', p0=_eklenen))
                _watch = _wa.snapshot(_kullanici)
                if _watch.get("alerts"):
                    from ui import alert_text

                    st.caption(i18n.m('Bekleyen/son alarmlar:'))
                    st.dataframe(alert_text.table(_watch["alerts"][-10:]),
                                 use_container_width=True, hide_index=True)
        if bsonuc["hatalar"]:
            st.caption(i18n.m('Okunamayanlar: {p0}',
                              p0=", ".join(f"{k} ({v})" for k, v in
                                           bsonuc["hatalar"].items())))
    else:
        st.info(i18n.m('Tarama için düğmeye basın; her sembol tek tek gerçek veriyle okunur.'))
    st.caption(i18n.m('Skor bir karşılaştırma bulgusudur, kâr garantisi değildir. **NO-GO** · CANLI İŞLEM KAPALI.'))
    st.stop()


if st.button(i18n.m('TÜM COINLERİ TARA'), type="primary",
             icon=":material/play_arrow:", key="kt_tara"):
    with st.spinner(i18n.m('Gerçek veriler okunuyor...')):
        sonuc = kt.tara()
    st.session_state["kt_sonuc"] = sonuc

sonuc = st.session_state.get("kt_sonuc")
if not sonuc:
    st.info(i18n.m('Tarama için düğmeye basın. Önbellek yok, her seferinde gerçek veri okunur.'))
elif not sonuc.get("ran"):
    st.warning(str(sonuc.get("reason", i18n.m("taranamadı"))))
else:
    a, b, c = st.columns(3)
    a.metric(i18n.m("Taranan"), sonuc["taranan"])
    b.metric(i18n.m("Okunan"), sonuc["okunan"])
    c.metric(i18n.m("Uygun aday"), len(sonuc["uygun"]))
    uygun = sonuc["uygun"]
    if uygun:
        st.subheader(i18n.m('Alınabilirlik ilkesi — ilk 10 aday'), divider="gray")
        st.caption(i18n.m('Puan: olasılık üstünlüğü + maliyeti aşan hareket + likidite + trend uyumu − aşırı kovalama cezası. Kâr vaadi değildir.'))
        st.dataframe([{
            i18n.m("Coin"): r["sembol"], i18n.m("Alınabilirlik"): r["alinabilirlik"],
            i18n.m("Olasılık %"): r["olasilik_pct"],
            i18n.m("Fiyat"): r["fiyat"], i18n.m("24s %"): r["degisim24"],
            i18n.m("Oynaklık %"): r["oynaklik_pct"],
            i18n.m("Likidite $"): r["likidite_usd"],
            i18n.m("Düşük hacim"): r["dusuk_hacim"],
        } for r in uygun[:10]], use_container_width=True, hide_index=True)
        st.caption(i18n.m('Diğer uygun adaylar (11–40):'))
        st.dataframe([{
            i18n.m("Coin"): r["sembol"], i18n.m("Alınabilirlik"): r["alinabilirlik"],
            i18n.m("Olasılık %"): r["olasilik_pct"], i18n.m("Fiyat"): r["fiyat"],
            i18n.m("24s %"): r["degisim24"], i18n.m("Likidite $"): r["likidite_usd"],
            i18n.m("Düşük hacim"): r["dusuk_hacim"],
        } for r in uygun[10:40]], use_container_width=True, hide_index=True)
        alt = sonuc["dusuk_hacimli"]
        st.subheader(i18n.m('Popüler olmayan / düşük hacimli adaylar'), divider="gray")
        if alt:
            st.dataframe([{
                i18n.m("Coin"): r["sembol"], i18n.m("Olasılık %"): r["olasilik_pct"],
                i18n.m("Likidite $"): r["likidite_usd"], i18n.m("Oynaklık %"): r["oynaklik_pct"],
            } for r in alt[:40]], use_container_width=True, hide_index=True)
            st.warning(i18n.m('Düşük hacimli coinlerde spread ve kayma yüksek olabilir; liste bulgudur, alım önerisi değildir. **NO-GO**'),
                       icon=":material/warning:")
        else:
            st.caption(i18n.m('Uygun düşük hacimli aday bulunamadı.'))
    else:
        st.info(i18n.m('Maliyet eşiğini ve olasılık eşiğini geçen aday yok — işlem açmamak doğru davranıştır.'))

st.caption(i18n.m('Sonuçlar gerçek veriye dayanır ama kâr garantisi değildir. Sistem otomatik emir göndermez. **NO-GO** · CANLI İŞLEM KAPALI.'))
