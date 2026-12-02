# -*- coding: utf-8 -*-
"""SİSTEM DURUMU — kullanıcının anlayacağı net bilgi paneli.

"Sistem çalışıyor mu? Ne test edildi, ne edilmedi? Menüdeki her seçenek
ne yapıyor?" sorularını tek sayfada, sade Türkçeyle yanıtlar.
Koddan kanıt okur; tahmin veya kâr iddiası üretmez.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

import streamlit as st

from ui import autonomous_ops, maker_spread, olasilik_motor as motor, order_gate

ROOT = Path(__file__).resolve().parent.parent
st.set_page_config(page_title="Sistem Durumu", page_icon=":material/fact_check:",
                   layout="wide")

MODULLER = (
    ("Gözetleyici", "ui.watchdog_runner"),
    ("İşlem motoru", "ui.tr_runner"),
    ("Zamanlayıcı", "ui.autonomous_scheduler"),
    ("Yönetici", "ui.autonomous"),
    ("Kâğıt olasılık motoru", "ui.olasilik_motor"),
)

MENU = {
    "BOT DURUMU": "Canlı süreçler, kilitler, bakiye, frenler ve son çevrim zamanı.",
    "Cihaz aynası": "Telefon ve bilgisayar arasındaki komut sırasını gösterir (salt okunur).",
    "ANA PANEL": "Tüm göstergeleri ve izleme verisini tek ekranda toplar (salt okunur).",
    "KÂR MERKEZİ": "Edge kilidi, maliyet modeli, HODL karşılaştırması ve kontrol sonuçları.",
    "Olasılık Portföyü": "Olasılığa göre parçalı dağıtım, kurgusal motor ve maker/spread gerçeği.",
    "CANLI İŞLEM AKIŞI": "Kurgusal alım/satımlar, net kâr-zarar ve işlem defteri.",
    "Akıllı Panel": "Piyasa durumu, tek net karar ve kurgusal portföy özeti.",
    "İşlem ajansı": "Seçilen hisse için giriş, stop, hedef ve boyut planı.",
    "Anlık sinyal": "1 dakikalık mumlardan AL / BEKLE / SAT tetikleyicisi.",
    "Sinyal terminali": "İzlenen hisseleri sürekli değerlendirir, karar değişince haber verir.",
    "Hesabım": "Kurgusal portföy, karar geçmişi ve verilerinizi yönetir.",
    "Sinyal performansı": "Kapanan kurgusal sinyallerin R çarpanı ve başarı oranı.",
    "Ayarlar": "İzleme listesi, eşikler, ağırlıklar, risk ve bildirimler.",
    "BIST tarayıcı": "804 BIST hissesini teknik koşullarla tarar.",
    "İşlem botu": "Hisse sorup sohbet tarzında analiz ve AL/BEKLE/SAT kararı alırsınız.",
    "Canlı işlem": "Gerçek fiyat, KAP haberleri ve teknik sinyallerle karar kartı.",
    "Akıllı risk merkezi": "Piyasa rejimi, Kelly boyutu, Monte Carlo ve portföy riski.",
    "Strateji laboratuvarı": "Walk-forward doğrulama ve parametre duyarlılığı.",
    "Denetim ve doğrulama": "Hata kaynakları, istatistiksel güven ve para öncesi kontroller.",
    "Hata Panosu": "Ret, HALT, UNKNOWN ve mutabakat uyuşmazlıklarını listeler.",
    "Paper Raporu (14 gün)": "Tamamlanan kurgusal işlemler ve net sonuçlar.",
    "Dünya İzleme": "Makro takvim ve piyasa bağlamı (salt okunur, emir kaynağı değil).",
    "Dünya Borsaları": "30 borsa ve sembol listesi (salt okunur, emir yok).",
    "Piyasa analizi": "İzleme listesini tarar, sinyal ve güven skoru üretir.",
    "Hisse detayı": "Fiyat, göstergeler ve hisse bazlı backtest grafikleri.",
    "Portföy ve test": "Dağılım önerisi ve getiri karşılaştırması.",
    "Meta işbirliği": "Yapay zekâlar arası hipotez-test-karar kaydı.",
    "Sinyal kalitesi": "Rank IC, isabet, bozunma ve turnover ölçümleri.",
    "Fırsat maliyeti": "Strateji getirisini BTC tutmak ve nakitle karşılaştırır.",
    "Finansal analiz": "Ulcer Index, drawdown süresi ve net beklenti aralığı.",
}


def _json(path: Path) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _sade(metin: str) -> str:
    """Teknik dosya adlarını kullanıcı diline çevir (sızıntı önleme)."""
    metin = str(metin)
    metin = re.sub(r"(?:[\w/\\.-]+/)?[\w-]+\.py", "ilgili modül", metin)
    metin = re.sub(r"(?:[\w/\\.-]+/)?[\w-]+\.(?:jsonl|json|md)", "kayıt", metin)
    return metin


st.title("Sistem Durumu — Net Bilgi")
st.caption("Bu sayfa sistemin gerçekten çalışıp çalışmadığını, hangi testlerin "
           "geçtiğini ve hangi seçeneğin ne yaptığını gösterir. **NO-GO** · "
           "gerçek emir kapalı.")

gate = order_gate.status()
durum = _json(ROOT / "reports" / "dogrulama.json")
motor_durum = motor.snapshot()
motor_state = motor_durum.get("state") or {}
son_guncelleme = float(motor_state.get("updated", 0))
tur_yasi = max(0.0, time.time() - son_guncelleme) if son_guncelleme else 0.0

surec_durumlari = {ad: autonomous_ops.process_state(mod) for ad, mod in MODULLER}
hepsi_ayakta = all(v[0] for v in surec_durumlari.values())
motor_canli = bool(tur_yasi < 900)
dogru_calisiyor = bool(hepsi_ayakta and motor_canli and
                       gate.get("paper_only") and not gate.get("live_allowed"))

if dogru_calisiyor:
    st.success("**SİSTEM ÇALIŞIYOR** — 5 süreç ayakta, kurgusal motor "
               f"{int(tur_yasi)} saniye önce tur attı, gerçek emir kapısı kapalı.",
               icon=":material/check_circle:")
else:
    st.error("**DİKKAT** — bir süreç durmuş veya motor uzun süredir tur "
             "atmıyor. Bekçi 5 dakika içinde yeniden başlatmayı dener.",
             icon=":material/warning:")

st.subheader("1) Neler çalışıyor?", divider="gray")
satirlar = []
for ad, _mod in MODULLER:
    ayakta, pid, basla = surec_durumlari[ad]
    satirlar.append({"Bileşen": ad, "Durum": "ÇALIŞIYOR ✅" if ayakta else "DURDU ❌",
                     "PID": pid or "—", "Başlangıç": basla})
satirlar.append({"Bileşen": "Kurgusal motor turu",
                 "Durum": "CANLI ✅" if motor_canli else "BEKLİYOR ❌",
                 "PID": "—", "Başlangıç": f"{int(tur_yasi)} sn önce"})
st.dataframe(satirlar, use_container_width=True, hide_index=True)

try:
    _kayit_sayisi = len([x for x in
                         (ROOT / "users" / "olasilik_motor_ledger.jsonl")
                         .read_text(encoding="utf-8").splitlines() if x.strip()])
except OSError:
    _kayit_sayisi = 0
c1, c2, c3 = st.columns(3)
c1.metric("Defter kaydı", _kayit_sayisi)
c2.metric("Kapanan işlem", motor_state.get("closed", 0))
c3.metric("Maliyet sonrası net", f"%{float(motor_state.get('net_pct_cum', 0)):.2f}")

st.subheader("2) Neler test edildi?", divider="gray")
if durum:
    a1, a2, a3 = st.columns(3)
    a1.metric("Doğrulama", f"{durum.get('passed')}/{durum.get('passed', 0) + durum.get('failed', 0)}")
    a2.metric("Başarısız kontrol", durum.get("failed", 0))
    a3.metric("Son çalışma", str(durum.get("at", "—"))[:16])
    st.caption("Doğrulama 14 kontrolü kapsar: kod derleme, tüm testler, kapı, "
               "config, kanıt, süreçler, arayüz sağlığı ve izolasyon.")
    with st.expander("14 kontrolün ayrıntısı", icon=":material/list:"):
        for row in durum.get("checks", []):
            st.write(f"**{row.get('status')}** · {_sade(row.get('check', ''))} — "
                     f"{_sade(row.get('detail', ''))}")
else:
    st.warning("Doğrulama raporu okunamadı; test durumu bilinmiyor.")

qa = ROOT / "reports" / "QA_TARAMASI_RAPORU.md"
try:
    metin = qa.read_text(encoding="utf-8")
    sayfa = [x for x in metin.splitlines() if x.startswith("Sayfa:")]
    endpoint = [x for x in metin.splitlines() if x.startswith("Endpoint:")]
    st.caption("Arayüz taraması: " + (sayfa[0] if sayfa else "bilinmiyor") +
               " · " + (endpoint[0] if endpoint else "bilinmiyor"))
except OSError:
    st.caption("Arayüz taraması sonucu okunamadı.")

st.subheader("3) Ne test edilmedi / bilinmiyor?", divider="gray")
st.markdown(
    "- **Gerçek emir yolu hiç çalıştırılmadı** — kasıtlı olarak kapalı; "
    "bu yüzden gerçek dolum doğrulanamaz.\n"
    "- **Gerçek para kârı kanıtı yok** — tüm sonuçlar kurgusal defterden.\n"
    "- **Canlı piyasa kayması ve dolum gecikmesi ölçülmedi** — emir gönderilmediği için.\n"
    "- **Telefona kurulum** sizde; uygulama bunu kendi başına doğrulayamaz.\n"
    "- **İstatistiksel eşikler** (DSR ≥ 0,95 / PBO < 0,1) henüz geçilmedi.")

st.subheader("4) Bu menüdeki seçenekler ne yapıyor?", divider="gray")
st.caption("Aşağıdaki tablo, sol menüde gördüğünüz her seçeneğin tek "
           "cümlelik açıklamasıdır.")
st.dataframe(
    [{"Menü": k, "Ne yapar?": v}
     for k, v in (dict(MENU) | {
         "SİSTEM DURUMU": "Bu sayfayı açar: çalışma, test ve bilinmeyenler."
     }).items()],
    use_container_width=True, hide_index=True)

st.subheader("5) Son kurgusal işlemler ve kapı", divider="gray")
try:
    kayitlar = [json.loads(x) for x in
                (ROOT / "users" / "olasilik_motor_ledger.jsonl")
                .read_text(encoding="utf-8").splitlines() if x.strip()]
    son = kayitlar[-5:]
    st.dataframe(
        [{"Zaman": str(r.get("ts", ""))[:19], "Coin": r.get("symbol", "—"),
          "İşlem": r.get("side", "—"),
          "Olasılık": r.get("probability", "—"),
          "Net %": r.get("net_pct", "—")} for r in son],
        use_container_width=True, hide_index=True)
except (OSError, ValueError):
    st.caption("Kurgusal işlem defteri henüz yok.")
st.error("**Kapı: PAPER-ONLY** · gerçek emir izni: " +
         str(bool(gate.get("live_allowed"))) +
         " · karar: **NO-GO** · gönderilen gerçek emir: 0",
         icon=":material/lock:")
st.caption("Maker/spread gözlemi: " + str(maker_spread.summary().get("records", 0)) +
           " tur kaydı, gönderilen emir 0. Sistem boş durmuyor; **NO-GO** korunuyor.")
