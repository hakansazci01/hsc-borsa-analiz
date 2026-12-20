"""Meta AI ↔ OpenCode işbirliği protokolü — denetim ve kanıt paneli.

Salt okunur: emir YOK, ağ YOK, canlı mod ASLA açılmaz. Meta'nın önerileri
`ui/meta_bridge` kapılarından, döngü sonuçları `ui/meta_loop` kurallarından
geçer; bu sayfa yalnızca kaydı gösterir.
"""

from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from ui import meta_loop
from ui import user_labels as _ul
from ui import i18n

ROOT = Path(__file__).resolve().parent.parent
STATE_FILE = ROOT / "users" / "meta_loop_state.json"

st.set_page_config(page_title=i18n.m('Meta İşbirliği'), page_icon=":material/groups:", layout="wide")

st.title(i18n.m('Meta AI ↔ OpenCode İşbirliği'))
st.caption(i18n.m('İki yapay zekâ arasındaki hipotez–test–karar döngüsünün şeffaf kaydı. Bu sayfa emir vermez, canlı modu açmaz.'))

p = meta_loop.protocol()
st.error(i18n.m('**CANLI İŞLEM: YOK** — protokolün hiçbir adımı canlı emre izin vermez (`live_allowed=False`).'), icon=":material/lock:")

with st.container(border=True):
    st.subheader(i18n.m('5 maddelik anlaşma'), divider="gray")
    for step in p["steps"]:
        who = {"OpenCode": "🛠", "Meta": "🧠", "Döngü": "🔁"}.get(step["actor"], "•")
        st.markdown(i18n.m('**{p0}. {p1} {p2} — {p3}**  \n{p4}', p0=step['n'], p1=who, p2=step['actor'], p3=step['action'], p4=step['detail']))

with st.container(border=True):
    st.subheader(i18n.m('Kabul / red kuralları'), divider="gray")
    g = p["gates"]
    c1, c2, c3 = st.columns(3)
    c1.metric(i18n.m("Min. döngü"), g["min_cycles"])
    c2.metric(i18n.m("Net eşik"), f"> {g['net_profit_try_gt']:.0f} ₺")
    c3.metric(i18n.m("Aile / toplam red"), f"{g['max_rejects_per_family']} / {g['max_total_rejects']}")
    st.caption(i18n.m("Zorunlu maliyet alanları: ") + ", ".join(g["costs_required"]) +
               i18n.m(" · log zorunlu · brüt kâr iddiası geçersiz."))

with st.container(border=True):
    st.subheader(i18n.m('Döngü kaydı'), divider="gray")
    if STATE_FILE.is_file():
        try:
            state = json.loads(STATE_FILE.read_text(encoding="utf-8"))
            rows = state.get("rounds", [])
            if rows:
                st.dataframe(
                    [{"ID": r.get("id"), i18n.m("Karar"): r.get("decision"),
                      i18n.m("Net %"): r.get("net"), i18n.m("Döngü"): r.get("cycles"),
                      i18n.m("Tıkanıklık"): r.get("bottleneck")} for r in rows],
                    width="stretch", hide_index=True,
                )
            else:
                st.info(i18n.m('Henüz kaydedilmiş tur yok.'))
            c1, c2, c3 = st.columns(3)
            c1.metric(i18n.m("Toplam red"), state.get("total_rejects", 0))
            c2.metric(i18n.m("Durum"), "DURDU" if state.get("stopped") else i18n.m("AKTİF"))
            c3.metric(i18n.m("Canlı izin"), "YOK")
        except (OSError, ValueError, TypeError) as exc:
            st.warning(i18n.m('Durum dosyası okunamadı: {p0}', p0=type(exc).__name__))
    else:
        st.info(i18n.m('Durum dosyası henüz oluşmadı (`users/meta_loop_state.json`).'))

with st.container(border=True):
    st.subheader(i18n.m('Tur 8 — eksik kontrol: ön kayıt + kilitli holdout'), divider="gray")
    st.caption(i18n.m("Meta'nın belirttiği meta-overfit riski: aynı veriyi 7 turda tekrar kullanıp sonuç gördükten sonra hipotez değiştirmek. DSR bunu görmez."))
    st.markdown(i18n.m('\n    - Hipotez, parametre ve çürütme koşulu **testten önce** kilitlenir\n    - Veri parmak izi rezerve edilir; aynı veri ikinci hipotezde kullanılamaz\n    - Test anında şart sapması (spec drift) varsa sonuç geçersiz\n    - Çürütme koşulu esnetilmez; GO-ADAYI bile olsa canlı izin YOK\n    '))
    try:
        from ui import preregistration as pr
        reg = pr.new_registry()
        fp = pr.data_fingerprint("BTC_TRY", "4h", 500, 100.0, 121.0)
        added = pr.preregister(reg, hid="DEMO", hypothesis="örnek kayıt",
                               parameter="regime_gate=40", expected_net_pct=0.3,
                               falsifier="net<=0 ise RED", fingerprint=fp)
        again = pr.preregister(reg, hid="DEMO2", hypothesis="aynı veri",
                               parameter="gap=3%", expected_net_pct=1.0,
                               falsifier="net<=0 ise RED", fingerprint=fp)
        c1, c2 = st.columns(2)
        c1.metric(i18n.m("İlk kayıt"), i18n.m("KİLİTLİ") if added["ok"] else "RED")
        c2.metric(i18n.m("Aynı veri 2. kullanım"), "ENGEL" if not again["ok"] else i18n.m("İZİN"))
        st.caption(i18n.m('Gerçek H6 ölçümü bu kont role sokulsaydı: net -%1,70, 3 işlem, DSR 0,326 → çürütme koşuluyla NO-GO.'))
    except Exception as exc:
        st.warning(i18n.m('Kontrol yüklenemedi: {p0}', p0=type(exc).__name__))

st.caption(_ul.clean(i18n.m("Kanıt: `reports/META_ISBIRLIGI_PROTOKOLU.md`, "
                     "`META_TUR2_RECENTER.md`, `META_TUR2_TEST_SONUCU.md`, "
                     "`META_TUR3_H3_SONUCU.md`, `META_TUR8_KONTROL.md` · "
                     "Kod: `ui/meta_loop.py`, `ui/meta_bridge.py`, "
                     "`ui/preregistration.py`.")))
