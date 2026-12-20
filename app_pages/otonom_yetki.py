"""OTONOM YETKİ — kanıta bağlı öz-yetkilendirme panosu (Windows ↔ Android eş).

Sistem kendi ölçtüğü kanıta göre GERÇEK ALIM yetkisini KENDİ açar/kapatır;
insan onayı/tıklaması YOKTUR. Bu sayfa yalnızca OKUR:
- yetkinin şu an açık/kapalı olduğunu,
- açtığını kapatan kriterleri,
- kanıt denetiminin (portföy kanıtı) son durumunu,
- denetim izini (ARM/DISARM/KEEP kayıtlarını).

Satış yolu bu panele bağlı değildir: açık pozisyonun stop/kâr zamanı
her zaman serbesttir (sermaye koruma).
"""
from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from ui import order_gate as og
from ui import otonom_yetki as oy
from ui import i18n

ROOT = Path(__file__).resolve().parent.parent

st.set_page_config(page_title=i18n.m('Otonom yetki'),
                   page_icon=":material/self_improvement:", layout="wide")

# Her yüklemede durumu tazele; ağırmaz (dosya okuma + kısa TTL'li değerlendirme).
try:
    oy.degerlendir()
except Exception as exc:
    st.error(i18n.m('Otonom yetki şu an değerlendirilemedi ({p0}). Fail-closed: gerçek alım kapalı.', p0=type(exc).__name__))

durum = oy.durum()
armed = bool(durum.get("armed"))
verdict = durum.get("verdict") or "NO-GO"
renk = "#22c55e" if armed else "#ef4444"

st.markdown(
    i18n.m('<div style="padding:14px 18px;border:2px solid {p0};border-radius:14px;background:rgba(0,0,0,.25);margin-bottom:12px;"><span style="font-size:26px;font-weight:800;color:{p1};letter-spacing:1px;">OTONOM YETKİ: {p2}</span><div style="font-size:14px;margin-top:4px;">Kademe: <b>{p3}</b> · Sembol: <b>{p4}</b> · Kalan: <b>{p5} dk</b> · Son kontrol: <b>{p6}</b></div></div>', p0=renk, p1=renk, p2='AÇIK' if armed else 'KAPALI', p3=durum.get('kademe'), p4=durum.get('sembol') or '—', p5=(durum.get('kalan_sn') or 0) // 60, p6=durum.get('son_kontrol_iso') or '—'),
    unsafe_allow_html=True,
)

k1, k2, k3, k4 = st.columns(4)
k1.metric(i18n.m("Gerçek emir kapısı"), verdict,
          help=i18n.m("Açıkken yeni GERÇEK ALIM mümkün; satış her zaman serbesttir."))
k2.metric(i18n.m("Yetki kaynağı"), str(durum.get("kaynak") or "—"))
k3.metric(i18n.m("Kod sürümü"), str(durum.get("code_version") or "—"))
denetim = durum.get("portfoy_denetimi") or {}
k4.metric(i18n.m("Portföy kanıtı (Kademe A)"),
          i18n.m("GEÇTİ ✅") if denetim.get("ok") else i18n.m("GEÇMEDİ ❌"),
          help=f"Son denetim: {denetim.get('checked_at') or '—'} · "
               f"ihlal: {', '.join(denetim.get('ihlaller') or []) or 'yok'}")

if durum.get("nedenler"):
    st.warning(i18n.m("Kanıt geçmediği için yetki kapalı: ")
               + "; ".join(str(n) for n in durum["nedenler"])[:400])
elif durum.get("kapama_nedeni"):
    st.caption(i18n.m("Son kapanma nedeni: ") + str(durum["kapama_nedeni"])[:300])

st.subheader(i18n.m('Kriterler (son değerlendirme)'))
krit = durum.get("kriterler") or []
if krit:
    import pandas as pd

    tablo = []
    for k in krit:
        tablo.append({
            "Kriter": k.get("ad"),
            "Geçti": "✅" if k.get("gecti") else "❌",
            "Değer": k.get("deger"),
            "Eşik": k.get("esik"),
            "Not": (str(k.get("neden") or ""))[:80],
        })
    st.dataframe(pd.DataFrame(tablo), width="stretch", hide_index=True)
else:
    st.info(i18n.m('Henüz değerlendirme yapılmadı — motor her turda kendiliğinden değerlendirir.'))

st.subheader(i18n.m('Denetim izi (son kayıtlar)'))
try:
    satirlar = []
    try:
        for line in oy.KAYIT.read_text(encoding="utf-8").splitlines()[-12:]:
            if line.strip():
                satirlar.append(json.loads(line))
    except (OSError, ValueError):
        satirlar = []
    satirlar.reverse()
    if satirlar:
        import pandas as pd

        st.dataframe(pd.DataFrame([
            {"zaman": r.get("tarih"), "olay": r.get("olay"),
             "kademe": r.get("kademe"), "sembol": r.get("sembol"),
             "neden": str(r.get("neden") or r.get("kota_neden") or "")[:90]}
            for r in satirlar]), width="stretch", hide_index=True)
    else:
        st.caption(i18n.m('Henüz ARM/DISARM kaydı yok.'))
except Exception:
    st.caption(i18n.m('Denetim defteri okunamadı.'))

# ---------------------------------------------------------------- P0-12 ARM
st.divider()
st.subheader(i18n.m('Canlı yetki (P0-12 — yalnızca insan eylemiyle)'), divider="gray")
_yetki = durum.get("yetki") or {}
_kilit = og.canli_bayraklar()
st.caption(
    i18n.m('Tek yetki kararı: **{p0}** · kaynak: **{p1}** · insan kilidi: **{p2}** · gateway kilidi: **{p3}**', p0='AÇIK' if _yetki.get('acik') else 'KAPALI', p1=_yetki.get('kaynak') or '—', p2='açık' if _kilit.get('insan') else 'kapalı', p3='açık' if _kilit.get('gateway') else 'kapalı'))
if _kilit.get("celiskiler"):
    st.warning(i18n.m("Bayrak çelişkisi (kapalı kazanır): ")
               + "; ".join(_kilit["celiskiler"])[:300])
_oneri = durum.get("oneri") or {}
if _oneri:
    st.info(i18n.m('Kanıt önerisi: Kademe **{p0}** · {p1} · {p2} dk · {p3}', p0=_oneri.get('kademe'), p1=_oneri.get('sembol') or 'portföy', p2=int(float(_oneri.get('ttl') or 0) / 60), p3=_oneri.get('neden')))
else:
    st.caption(i18n.m('Şu an arm edilecek geçerli kanıt önerisi yok — sistem yalnızca öneri üretir, yetkiyi kendi açamaz.'))
_c1, _c2 = st.columns(2)
with _c1:
    _ifade = st.text_input(i18n.m('Onay ifadesi'),
                           help=i18n.m('Beklenen ifade: "{p0}"', p0=_kilit.get('onay_ifadesi')),
                           type="password", key="oy_onay_ifadesi")
    if st.button(i18n.m('CANLI YETKİYİ ARM ET'), type="primary", key="oy_arm"):
        _r = oy.arm_canli(yol="insan_kilidi", phrase=_ifade)
        (st.success if _r.get("ok") else st.error)(
            "Yetki insan onayıyla açıldı (denetim kaydı yazıldı)."
            if _r.get("ok") else str(_r.get("reason") or "arm edilemedi"),
            icon=":material/check:" if _r.get("ok") else ":material/error:")
        if _r.get("ok"):
            st.rerun()
with _c2:
    st.caption(i18n.m("İkinci insan yolu: imzalı HUMAN_ARM token'ı (`arm_canli(yol='hmac_token', token=…)`)."))
    if st.button(i18n.m('CANLI YETKİYİ KAPAT'), key="oy_disarm"):
        oy.disarm_canli("insan kapatması")
        st.caption(i18n.m('Yetki kapatıldı; denetim kaydı yazıldı.'))
        st.rerun()

# ------------------------------------------------- Ön yetki (sen yokken)
st.divider()
st.subheader(i18n.m('Ön yetki (sen yokken kullanılsın)'), divider="gray")
st.caption(
    i18n.m("Gitmeden önce bir kez yetki ver: sistem bu token'ı **yalnızca kanıt eşikleri geçilirse** tüketir. Token süreli ve tek kullanımlıktır; kanıt geçmezse harcanmaz. Sistem kendi kendine token ÜRETEMEZ.")
)
_on = oy.on_yetki_durum()
if _on.get("var"):
    st.info(
        i18n.m('Ön yetki var · kalan ~{p0} dk · geçerli={p1} · tüketildi={p2}', p0=int(_on.get('kalan_sn', 0)) // 60, p1=_on.get('gecerli'), p2=_on.get('tuketildi')))
else:
    st.caption(i18n.m('Bekleyen ön yetki yok.'))
_c3, _c4 = st.columns(2)
with _c3:
    _ttl = st.selectbox(i18n.m('Geçerlilik süresi'), [6, 12, 24, 72], index=1,
                        format_func=lambda h: f"{h} saat", key="oy_on_ttl")
    if st.button(i18n.m('ÖN YETKİ OLUŞTUR'), key="oy_on_create"):
        _r = oy.on_yetki_olustur(ttl_saat=float(_ttl))
        (st.success if _r.get("ok") else st.error)(
            f"Ön yetki yazıldı ({_r.get('ttl_saat')} saat)."
            if _r.get("ok") else "Ön yetki yazılamadı.")
        st.rerun()
with _c4:
    st.caption(i18n.m('İptal: token hemen silinir, sistem arm edemez.'))
    if st.button(i18n.m('ÖN YETKİYİ İPTAL ET'), key="oy_on_cancel"):
        oy.on_yetki_iptal()
        st.rerun()

st.divider()
st.caption(
    i18n.m('Gerçek ALIM yetkisi artık TEK karar fonksiyonundan gelir (ui.otonom_yetki.canli_yetki): insan kilidi (config + ENV) ya da insanın arm ettiği otonom yetki. Kanıt geçince sistem yalnızca ÖNERİ üretir; kendini arm edemez. Kanıt düşünce yetki anında kilitlenir. Satış (stop/kâr/rotasyon) bu panele bağlı değildir — sermaye koruması her zaman açık kalır. Acil durdurma (kill-switch/HALT) her zaman üstündür.'))
