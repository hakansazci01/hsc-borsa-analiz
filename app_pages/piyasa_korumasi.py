"""PİYASA KORUMASI — sermayeyi eriten sessiz hataların canlı panosu.

Bu sayfa yalnızca OKUR: emir göndermez, bakiye değiştirmez, GO vermez.
Amaç: alım/satım kararlarının hangi ölçülmüş kapılardan geçtiğini ve
bugün neyin engellendiğini tek ekranda göstermek.
"""
from __future__ import annotations

import streamlit as st

from ui import pazar_korumasi as pk

st.set_page_config(page_title="Piyasa koruması",
                   page_icon=":material/security:", layout="wide")
st.error("### CANLI İŞLEM KAPALI — koruma panosu, otomatik GO YOK / NO-GO",
         icon=":material/lock:")

st.header("Sermaye erime kalkanı", divider="gray")
st.caption("Her alım ve isteğe bağlı satış bu eşiklerden geçer. Veri yoksa "
           "yeni risk açılmaz; koruyucu çıkışlar (stop, zaman aşımı) muaftır.")

try:
    d = pk.durum()
except Exception as exc:
    st.warning(f"Koruma verisi şu an okunamadı ({type(exc).__name__}). "
               "Karar tarafı fail-closed çalışmaya devam eder.")
    d = {"semboller": [], "kayma": {}, "maliyet": {}, "esikler": {},
         "engeller": [], "bugun": {"toplam": 0, "dagilim": {}},
         "tarama_yas_sn": None}

kayma = d.get("kayma") or {}
maliyet = d.get("maliyet") or {}
esik = d.get("esikler") or {}

c1, c2, c3, c4 = st.columns(4)
n_ornek = int(kayma.get("n") or 0)
medyan = kayma.get("medyan_pct")
c1.metric("Ölçülen kayma (medyan)",
          ("—" if medyan is None else f"%{float(medyan):+.3f}"),
          help="Gerçekleşen dolum fiyatlarından ölçülür; lehine kayma "
               "maliyete eklenmez.")
c2.metric("Tur maliyeti",
          (f"%{float(maliyet.get('toplam_pct') or 0):.3f}"
           if maliyet else "—"),
          help="2×komisyon + ölçülen kayma + güvenlik marjı.")
c3.metric("Kayma örneği", f"{n_ornek} dolum",
          help="Yeterli örnek yoksa temkinli varsayım kullanılır.")
c4.metric("Kaynak", str(kayma.get("kaynak") or "—"))

st.caption(f"Komisyon tarafı: {maliyet.get('komisyon_pct', '—')}% · "
           f"kayma: {maliyet.get('kayma_pct', '—')}% · "
           f"marj: {maliyet.get('marj_pct', '—')}% · "
           f"kaynak: {maliyet.get('komisyon_kaynagi', '—')}")

st.header("Uygulanan kapılar", divider="gray")
kurallar = [
    ("TR primi", f"≤ %{float(esik.get('tr_prim_max_pct', 0)):.2f}",
     ("Borsa, dünya fiyatından (global USDT × canlı USDTRY) bu kadar pahalıysa "
     "alım yapılmaz.")),
    ("Makas / edge", f"≤ %{float(esik.get('makas_edge_orani_max', 0))*100:.0f}",
     "Gerçek emir defteri makası, beklenen brüt edge'in bu oranını geçemez."),
    ("Mutlak makas", f"≤ {float(esik.get('makas_mutlak_max_pct', 0))*100:.0f} bp",
     "Çok geniş makas = zayıf likidite; alım yapılmaz."),
    ("Derinlik", f"≤ %{float(esik.get('derinlik_katilim_max', 0))*100:.0f}",
     "Pozisyon, ilk 5 seviye alış derinliğinin bu oranını geçemez."),
    ("Net beklenti", f"≥ %{float(esik.get('net_edge_min_pct', 0)):.2f}",
     "Komisyon + kayma + marj sonrası net beklenti pozitif olmalı."),
    ("Veri tazeliği", "zorunlu",
     "Kur, TR emir defteri ve tarama önbelleği taze değilse alım yapılmaz."),
    ("Satış iskontosu", f"> -%{float(esik.get('satis_iskonto_max_pct', 0)):.2f}",
     ("İsteğe bağlı satışta geçici iskonto varsa beklenir; derin zararda "
     "koruma öncelik kazanır.")),
]
for ad, sinir, aciklama in kurallar:
    with st.container(border=True):
        st.markdown(f"**{ad}** · sınır: `{sinir}` — {aciklama}")

st.header("Açık pozisyonlar ve aday fiyatlar", divider="gray")
satirlar = d.get("semboller") or []
if satirlar:
    tablo = []
    for r in satirlar:
        tablo.append({
            "Sembol": r.get("sembol"),
            "En iyi alış": r.get("bid"),
            "Orta fiyat": r.get("mid"),
            "Dünya fiyatı": r.get("adil"),
            "Prim %": r.get("prim_pct"),
            "Makas (bp)": r.get("spread_bps"),
            "Giriş": r.get("giris"),
            "K/Z %": r.get("pl_pct"),
            "Durum": r.get("verdict"),
        })
    st.dataframe(tablo, width="stretch", hide_index=True)
else:
    st.info("Şu an okunabilen sembol yok. Fiyat kaynağı gelmediğinde alım "
            "yapılmaz (fail-closed).")
st.caption("Prim pozitifse borsa dünya fiyatından pahalıdır. K/Z, en iyi "
           "alış fiyatına göre hesaplanır; komisyon hariçtir.")

st.header("Bugün engellenen kararlar", divider="gray")
bugun = d.get("bugun") or {}
b1, b2 = st.columns(2)
b1.metric("Bugün engellenen", int(bugun.get("toplam") or 0))
dagilim = bugun.get("dagilim") or {}
b2.write("**Sebep dağılımı:** " +
         (", ".join(f"{k}: {v}" for k, v in dagilim.items()) or "kayıt yok"))
engeller = d.get("engeller") or []
if engeller:
    st.dataframe([
        {"Zaman": e.get("tarih"), "Karar": e.get("karar"),
         "Sembol": e.get("sembol"), "Neden": e.get("neden")}
        for e in reversed(engeller[-15:])
    ], width="stretch", hide_index=True)
else:
    st.caption("Henüz engellenen karar kaydı yok. Kayıtlar yalnızca bir kapı "
               "engellediğinde yazılır.")

with st.expander("Eşikler neden bu değerlerde?"):
    st.markdown(
        "- **TR primi %0,60:** ölçülen kur sapması tek başına ~%0,20; üstüne "
        "borsa primi bindiğinde tur maliyeti peşinen yenir.\n"
        "- **Makas ≤ edge'in %35'i:** kalan %65, komisyon ve kaymaya rağmen "
        "net kâr payı bırakır.\n"
        "- **Mutlak 50 bp:** üstü likidite zayıflığıdır; küçük emirde bile "
        "kayma büyür.\n"
        "- **Derinlik %5:** kendi emirimiz defteri hareket ettirmesin.\n"
        "- **Net beklenti %0,05:** sıfırın üstünde küçük bir tampon; ölçüm "
        "hatasına yer bırakır.\n"
        "- **Satış iskontosu %1,00:** normal TR iskontosu ~%0,2; %1 üstü "
        "geçici panik satışıdır, beklemek sermayeyi korur.")

st.divider()
st.caption("Bu pano salt okunurdur; emir göndermez, bakiye değiştirmez. "
           "Karar: NO-GO · gerçek emir kapalı.")
