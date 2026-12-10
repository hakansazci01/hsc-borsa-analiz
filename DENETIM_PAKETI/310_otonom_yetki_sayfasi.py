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

ROOT = Path(__file__).resolve().parent.parent

st.set_page_config(page_title="Otonom yetki",
                   page_icon=":material/self_improvement:", layout="wide")

# Her yüklemede durumu tazele; ağırmaz (dosya okuma + kısa TTL'li değerlendirme).
try:
    oy.degerlendir()
except Exception as exc:
    st.error(f"Otonom yetki şu an değerlendirilemedi "
             f"({type(exc).__name__}). Fail-closed: gerçek alım kapalı.")

durum = oy.durum()
armed = bool(durum.get("armed"))
verdict = durum.get("verdict") or "NO-GO"
renk = "#22c55e" if armed else "#ef4444"

st.markdown(
    f'<div style="padding:14px 18px;border:2px solid {renk};border-radius:14px;'
    f'background:rgba(0,0,0,.25);margin-bottom:12px;">'
    f'<span style="font-size:26px;font-weight:800;color:{renk};letter-spacing:1px;">'
    f'OTONOM YETKİ: {"AÇIK" if armed else "KAPALI"}</span>'
    f'<div style="font-size:14px;margin-top:4px;">'
    f'Kademe: <b>{durum.get("kademe")}</b> · '
    f'Sembol: <b>{durum.get("sembol") or "—"}</b> · '
    f'Kalan: <b>{(durum.get("kalan_sn") or 0) // 60} dk</b> · '
    f'Son kontrol: <b>{durum.get("son_kontrol_iso") or "—"}</b>'
    f'</div></div>',
    unsafe_allow_html=True,
)

k1, k2, k3, k4 = st.columns(4)
k1.metric("Gerçek emir kapısı", verdict,
          help="Açıkken yeni GERÇEK ALIM mümkün; satış her zaman serbesttir.")
k2.metric("Yetki kaynağı", str(durum.get("kaynak") or "—"))
k3.metric("Kod sürümü", str(durum.get("code_version") or "—"))
denetim = durum.get("portfoy_denetimi") or {}
k4.metric("Portföy kanıtı (Kademe A)",
          "GEÇTİ ✅" if denetim.get("ok") else "GEÇMEDİ ❌",
          help=f"Son denetim: {denetim.get('checked_at') or '—'} · "
               f"ihlal: {', '.join(denetim.get('ihlaller') or []) or 'yok'}")

if durum.get("nedenler"):
    st.warning("Kanıt geçmediği için yetki kapalı: "
               + "; ".join(str(n) for n in durum["nedenler"])[:400])
elif durum.get("kapama_nedeni"):
    st.caption("Son kapanma nedeni: " + str(durum["kapama_nedeni"])[:300])

st.subheader("Kriterler (son değerlendirme)")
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
    st.info("Henüz değerlendirme yapılmadı — motor her turda kendiliğinden "
            "değerlendirir.")

st.subheader("Denetim izi (son kayıtlar)")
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
        st.caption("Henüz ARM/DISARM kaydı yok.")
except Exception:
    st.caption("Denetim defteri okunamadı.")

# ---------------------------------------------------------------- P0-12 ARM
st.divider()
st.subheader("Canlı yetki (P0-12 — yalnızca insan eylemiyle)", divider="gray")
_yetki = durum.get("yetki") or {}
_kilit = og.canli_bayraklar()
st.caption(
    f"Tek yetki kararı: **{'AÇIK' if _yetki.get('acik') else 'KAPALI'}** · "
    f"kaynak: **{_yetki.get('kaynak') or '—'}** · "
    f"insan kilidi: **{'açık' if _kilit.get('insan') else 'kapalı'}** · "
    f"gateway kilidi: **{'açık' if _kilit.get('gateway') else 'kapalı'}**")
if _kilit.get("celiskiler"):
    st.warning("Bayrak çelişkisi (kapalı kazanır): "
               + "; ".join(_kilit["celiskiler"])[:300])
_oneri = durum.get("oneri") or {}
if _oneri:
    st.info(f"Kanıt önerisi: Kademe **{_oneri.get('kademe')}** · "
            f"{_oneri.get('sembol') or 'portföy'} · "
            f"{int(float(_oneri.get('ttl') or 0) / 60)} dk · "
            f"{_oneri.get('neden')}")
else:
    st.caption("Şu an arm edilecek geçerli kanıt önerisi yok — sistem yalnızca "
               "öneri üretir, yetkiyi kendi açamaz.")
_c1, _c2 = st.columns(2)
with _c1:
    _ifade = st.text_input("Onay ifadesi",
                           help=f'Beklenen ifade: "{_kilit.get("onay_ifadesi")}"',
                           type="password", key="oy_onay_ifadesi")
    if st.button("CANLI YETKİYİ ARM ET", type="primary", key="oy_arm"):
        _r = oy.arm_canli(yol="insan_kilidi", phrase=_ifade)
        (st.success if _r.get("ok") else st.error)(
            "Yetki insan onayıyla açıldı (denetim kaydı yazıldı)."
            if _r.get("ok") else str(_r.get("reason") or "arm edilemedi"),
            icon=":material/check:" if _r.get("ok") else ":material/error:")
        if _r.get("ok"):
            st.rerun()
with _c2:
    st.caption("İkinci insan yolu: imzalı HUMAN_ARM token'ı "
               "(`arm_canli(yol='hmac_token', token=…)`).")
    if st.button("CANLI YETKİYİ KAPAT", key="oy_disarm"):
        oy.disarm_canli("insan kapatması")
        st.caption("Yetki kapatıldı; denetim kaydı yazıldı.")
        st.rerun()

# ------------------------------------------------- Ön yetki (sen yokken)
st.divider()
st.subheader("Ön yetki (sen yokken kullanılsın)", divider="gray")
st.caption(
    "Gitmeden önce bir kez yetki ver: sistem bu token'ı **yalnızca kanıt "
    "eşikleri geçilirse** tüketir. Token süreli ve tek kullanımlıktır; "
    "kanıt geçmezse harcanmaz. Sistem kendi kendine token ÜRETEMEZ."
)
_on = oy.on_yetki_durum()
if _on.get("var"):
    st.info(
        f"Ön yetki var · kalan ~{int(_on.get('kalan_sn', 0)) // 60} dk · "
        f"geçerli={_on.get('gecerli')} · tüketildi={_on.get('tuketildi')}")
else:
    st.caption("Bekleyen ön yetki yok.")
_c3, _c4 = st.columns(2)
with _c3:
    _ttl = st.selectbox("Geçerlilik süresi", [6, 12, 24, 72], index=1,
                        format_func=lambda h: f"{h} saat", key="oy_on_ttl")
    if st.button("ÖN YETKİ OLUŞTUR", key="oy_on_create"):
        _r = oy.on_yetki_olustur(ttl_saat=float(_ttl))
        (st.success if _r.get("ok") else st.error)(
            f"Ön yetki yazıldı ({_r.get('ttl_saat')} saat)."
            if _r.get("ok") else "Ön yetki yazılamadı.")
        st.rerun()
with _c4:
    st.caption("İptal: token hemen silinir, sistem arm edemez.")
    if st.button("ÖN YETKİYİ İPTAL ET", key="oy_on_cancel"):
        oy.on_yetki_iptal()
        st.rerun()

st.divider()
st.caption(
    "Gerçek ALIM yetkisi artık TEK karar fonksiyonundan gelir "
    "(ui.otonom_yetki.canli_yetki): insan kilidi (config + ENV) ya da insanın "
    "arm ettiği otonom yetki. Kanıt geçince sistem yalnızca ÖNERİ üretir; "
    "kendini arm edemez. Kanıt düşünce yetki anında kilitlenir. "
    "Satış (stop/kâr/rotasyon) bu panele bağlı değildir — sermaye koruması "
    "her zaman açık kalır. Acil durdurma (kill-switch/HALT) her zaman üstündür.")
