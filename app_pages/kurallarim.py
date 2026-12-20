"""KURALLARIM — kullanıcı koşullu alım/satım kuralları ve hatırlatmalar."""
from __future__ import annotations

import time

import streamlit as st

from ui import akilli_yaptirim as ay
from ui import kullanici_kurallari as kk
from ui import olasilik_portfoy as op
from ui import order_gate
from ui import sembol_katalogu as sk
from ui import bnb_public_data, public_klines
from ui import i18n

st.set_page_config(page_title=i18n.m('Kurallarım'), page_icon=":material/rule:",
                   layout="wide")

st.title(i18n.m('Kurallarım — Koşullu Al / Sat / Bekle'))
st.caption(i18n.m('Kendi koşullarınızı yazın: fiyat şu seviyeye gelirse al, öngörü şunu gösterirse sat, limit sapması, hatırlatma. **NO-GO** · kurallar otomatik gerçek emir göndermez.'))

gate = order_gate.status()
if not gate.get("paper_only") or gate.get("live_allowed"):
    st.error(i18n.m('Gerçek emir kapısı açık — kural motoru durduruldu.'),
             icon=":material/lock:")

kullanici = st.session_state.get("user", "misafir")


def _coin_verisi(sembol: str) -> dict | None:
    """Seçili coin için GERÇEK fiyat, olasılık ve performans istatistiği."""
    try:
        global_sembol = sembol.replace("_TRY", "USDT")
        fiyat = sk.guncel_fiyat(sembol)
        p = sk.fiyat_serisi(sembol, interval="1h", total=400)
        if len(p) < 120 or not fiyat.get("ok"):
            return None
        probs = op.probabilities({global_sembol: p})
        olasilik = float(probs[global_sembol][-1]) if global_sembol in probs else None
        stats = ay.symbol_stats(global_sembol)
        if olasilik is None:
            oneri = "BEKLE"
        elif olasilik >= 0.56:
            oneri = "AL"
        elif olasilik <= 0.49:
            oneri = "SAT"
        else:
            oneri = "BEKLE"
        return {"fiyat": float(fiyat["fiyat"]), "ts": fiyat.get("ts"),
                "olasilik": olasilik,
                "degisim_24": (p[-1] / p[-25] - 1) * 100 if len(p) > 25 else 0.0,
                "grafik": p[-48:], "oneri": oneri,
                "net": stats.get("net_pct", 0.0),
                "kazanma": stats.get("win_rate", 0.0) * 100,
                "ga_alt": stats.get("ci_low"), "ga_ust": stats.get("ci_high"),
                "seviye": stats.get("level", "YOK"),
                "islem": stats.get("trades", 0)}
    except Exception:
        return None


st.subheader(i18n.m('Yeni kural'), divider="gray")
k1, k2 = st.columns(2)
_katalog = sk.semboller()
st.caption(i18n.m('Katalog: **{p0} coin** · fiyat 60 saniyede bir yenilenir (1 dakikalık gerçek mum). Listede arama yapmak için kutuya yazın.', p0=len(_katalog)))
sembol = k1.selectbox(i18n.m("Coin"), _katalog, key="kk_sembol")

with st.popover(i18n.m('Bu coinin gerçek verisi'), icon=":material/insights:",
                use_container_width=True):
    if st.button(i18n.m('GERÇEK VERİYİ GETİR'), key=f"kk_veri_{sembol}",
                 icon=":material/refresh:"):
        st.session_state["kk_veri"] = {
            "sembol": sembol, "veri": _coin_verisi(sembol)}
    _v = st.session_state.get("kk_veri") or {}
    if _v.get("sembol") == sembol and _v.get("veri"):
        d = _v["veri"]
        v1, v2, v3 = st.columns(3)
        v1.metric(i18n.m("Gerçek fiyat"), f"₺{d['fiyat']:,.2f}")
        v2.metric(i18n.m("Yükseliş olasılığı"),
                  f"%{d['olasilik']*100:.1f}" if d["olasilik"] is not None else "—")
        v3.metric(i18n.m("Son 24s"), f"%{d['degisim_24']:.2f}")
        if d.get("ts"):
            st.caption(i18n.m("Son güncelleme: ") +
                       time.strftime("%H:%M:%S", time.localtime(d["ts"])))
        st.caption(i18n.m('Model önerisi: **{p0}** · {p1} kapanan işlem · net %{p2:.2f} · kazanma %{p3:.1f}', p0=d['oneri'], p1=d['islem'], p2=d['net'], p3=d['kazanma']))
        st.caption(i18n.m('Güven aralığı: {p0} … {p1} · yaptırım seviyesi: {p2}', p0=d['ga_alt'], p1=d['ga_ust'], p2=d['seviye']))
        st.line_chart(d["grafik"])
        st.caption(i18n.m('Olasılık geçmiş fiyatlardan ölçülür; %50 üstü tek başına kâr demek değildir. Maliyeti aşan hareket gerekir. **NO-GO** · veri gerçek, emir yok.'))
    else:
        st.caption(i18n.m('Fiyat, olasılık ve istatistikleri görmek için düğmeye basın.'))

_v = st.session_state.get("kk_veri") or {}
if _v.get("sembol") == sembol and _v.get("veri"):
    _d = _v["veri"]
    st.caption(i18n.m('**{p0}** · gerçek fiyat ₺{p1:,.2f} · olasılık %{p2:.1f} · öneri **{p3}** — eşikleri buna göre yazabilirsiniz.', p0=sembol, p1=_d['fiyat'], p2=_d['olasilik'] * 100, p3=_d['oneri']))

kosul_etiket = k2.selectbox(
    i18n.m("Koşul"), [i18n.m("Fiyat şu değerin altına inerse"),
              i18n.m("Fiyat şu değerin üstüne çıkarsa"),
              i18n.m("Yükseliş olasılığı şu % değerin üstündeyse"),
              i18n.m("Yükseliş olasılığı şu % değerin altındaysa"),
              i18n.m("Öngörü AL (50) / SAT (49) / BEKLE")],
    key="kk_kosul")
TIPLER = {i18n.m("Fiyat şu değerin altına inerse"): "price_below",
          i18n.m("Fiyat şu değerin üstüne çıkarsa"): "price_above",
          i18n.m("Yükseliş olasılığı şu % değerin üstündeyse"): "prob_above",
          i18n.m("Yükseliş olasılığı şu % değerin altındaysa"): "prob_below",
          i18n.m("Öngörü AL (50) / SAT (49) / BEKLE"): "forecast"}
deger = st.number_input(i18n.m('Eşik değer'), min_value=0.0, value=0.0, step=0.01,
                        key="kk_deger",
                        help=i18n.m('Fiyat ₺ veya olasılık % cinsinden; öngörü için 50/49/0'))
a1, a2, a3 = st.columns(3)
aksiyon = a1.selectbox(i18n.m("Ne yapsın?"), list(kk.AKSİYONLAR), key="kk_aksiyon")
limit = a2.number_input(i18n.m("Limit sapması %"), min_value=0.0, value=0.0,
                        step=0.1, key="kk_limit",
                        help=i18n.m("AL/SAT için mevcut fiyata göre limit farkı"))
miktar = a3.number_input(i18n.m("Adet"), min_value=0.0, value=0.0, step=0.000001,
                         format="%.8f", key="kk_miktar")
b1, b2 = st.columns(2)
tek_sefer = b1.checkbox(i18n.m("Tek seferlik"), value=True, key="kk_tek")
bildirim = b2.checkbox(i18n.m("Tetiklenince bildirim gönder"), value=True,
                       key="kk_bildir")

if st.button(i18n.m("KURAL EKLE"), type="primary", icon=":material/add:", key="kk_ekle"):
    r = kk.ekle(kullanici, symbol=sembol, condition_type=TIPLER[kosul_etiket],
                value=deger, action=aksiyon, limit_pct=limit, qty=miktar,
                one_shot=tek_sefer, notify=bildirim)
    (st.success if r.get("ok") else st.error)(
        "Kural eklendi: " + str(r.get("rule", {}).get("id"))
        if r.get("ok") else r.get("reason", ""),
        icon=":material/check:" if r.get("ok") else ":material/error:")
    if r.get("ok"):
        st.rerun()

st.subheader(i18n.m('Kayıtlı kurallar'), divider="gray")
kurallar = kk.listele(kullanici)
if kurallar:
    for r in kurallar:
        c1, c2, c3, c4 = st.columns([3, 2, 2, 2])
        c1.write(f"**{r['symbol']}** · {r['condition']['type']} "
                 f"≥/≤ {r['condition']['value']} → **{r['action']}** · "
                 f"limit %{r.get('limit_pct', 0)} · tetik "
                 f"{r.get('trigger_count', 0)}")
        if c2.button(i18n.m("AÇ") if r.get("enabled") else "KAPALI",
                     key=f"kk_tog_{r['id']}"):
            kk.guncelle(kullanici, r["id"], enabled=not r.get("enabled"))
            st.rerun()
        if c3.button(i18n.m("SİNYAL GÖSTER"), key=f"kk_gos_{r['id']}"):
            st.info(i18n.m('Bu kural için son sinyaller aşağıdaki geçmişte listelenir.'))
        if c4.button(i18n.m("SİL"), key=f"kk_sil_{r['id']}"):
            kk.sil(kullanici, r["id"])
            st.rerun()
else:
    st.info(i18n.m('Henüz kural yok. Yukarıdan ekleyin.'))

st.subheader(i18n.m('Son tetiklenen sinyaller'), divider="gray")
gecmis = kk.gecmis(kullanici)
if gecmis:
    st.dataframe([{
        i18n.m("Zaman"): time.strftime("%H:%M:%S", time.localtime(g["ts"])),
        i18n.m("Coin"): g["symbol"], i18n.m("Aksiyon"): g["action"],
        i18n.m("Fiyat"): round(float(g["price"]), 4),
        i18n.m("Olasılık"): g.get("probability"),
        i18n.m("Öngörü"): g.get("forecast"),
        i18n.m("Gerçek emir"): str(g.get("order_sent")),
    } for g in gecmis[-20:]], use_container_width=True, hide_index=True)
else:
    st.caption(i18n.m('Henüz tetiklenen sinyal yok.'))

if st.button(i18n.m('ŞİMDİ DEĞERLENDİR'), icon=":material/play_arrow:",
             key="kk_simdi"):
    try:
        oran = float(bnb_public_data.usdtry())
        fiyatlar: dict[str, float] = {}
        for s in {r["symbol"] for r in kurallar}:
            satirlar = public_klines.fetch(s.replace("_TRY", "USDT"),
                                           "1h", total=2)
            if satirlar:
                fiyatlar[s] = float(satirlar[-1][4]) * oran
        tetik = kk.degerlendir(kullanici, prices=fiyatlar, bildir=False)
        st.success(i18n.m('Değerlendirme tamamlandı: {p0} sinyal.', p0=len(tetik)),
                   icon=":material/check:")
        for t in tetik:
            st.write(i18n.m('**{p0}** → {p1} @ {p2:.4f} (gerçek emir gönderilmedi)', p0=t['symbol'], p1=t['action'], p2=t['price']))
    except Exception as exc:
        st.warning(i18n.m('Değerlendirilemedi: {p0}', p0=type(exc).__name__),
                   icon=":material/warning:")

st.caption(i18n.m('Kurallar yalnızca hatırlatma/sinyal üretir. Gerçek emir için Kullanıcı Kararı sayfasındaki onaylı yol kullanılır. **NO-GO** · CANLI İŞLEM KAPALI.'))
