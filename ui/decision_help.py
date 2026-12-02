# -*- coding: utf-8 -*-
"""KARAR EĞİTİM KARTLARI — karmaşık kanıt terimlerini sade Türkçe anlatır.

Mevcut `help_texts.py` gösterge/tooltip'lerini anlatır; burada ise kullanıcının
karar verirken gördüğü NET, DSR, PBO, HODL, drawdown, edge ve NO-GO gibi
kavramlar açıklanır. Global arayüzde, dolayısıyla Android WebView'de de aynı
kartlar görünür. Salt okunur; gerçek emir YOK.
"""
from __future__ import annotations

from typing import Any

import streamlit as st

CONCEPTS: dict[str, dict[str, str]] = {
    "NET sonuç": {
        "plain": "Komisyon ve spread düştükten sonra kalan gerçek kâr/zarar.",
        "why": "Brüt kâr yanıltıcıdır; ücretler çıkarsa işlem zararda olabilir.",
        "next": "Bu sistemde yalnızca NET pozitif olan sonuçlar dikkate alınır.",
    },
    "NO-GO": {
        "plain": "Gerçek para ile işlem için gerekli kanıt henüz yok demektir.",
        "why": "Eksik/bayat kanıtla gerçek emir verilmemesi için kilitlidir.",
        "next": "Kanıt doğrulanmadan sistem GO vermez; karar yine sizde.",
    },
    "DSR": {
        "plain": "Deflate edilmiş Sharpe oranı: test edilen çok sayıda fikrin rastgele şansını indirimli hesaplar.",
        "why": "Çok denemede birinin tesadüfen iyi çıkması yanıltıcıdır.",
        "next": "Eşik altındaysa strateji kanıtlı sayılmaz, paper mod korunur.",
    },
    "PBO": {
        "plain": "Olasılıksal eğri uydurma: iç örneklemde iyi görünen sonucun dış örneklemde bozulma olasılığı.",
        "why": "Geçmişe fazla uyum sağlayan strateji gelecekte çalışmaz.",
        "next": "PBO yüksekse GO kapalı kalır.",
    },
    "HODL": {
        "plain": "Hiç işlem yapmayıp aynı süre boyunca coin tutmak.",
        "why": "Stratejinin gerçekten katma değer yaratıp yaratmadığını kıyaslamak için gerekir.",
        "next": "Strateji NET'i HODL'u yenemiyorsa işlem açmaya değer yoktur.",
    },
    "Drawdown": {
        "plain": "En yüksek seviyeden görülen en büyük düşüş yüzdesi.",
        "why": "Kâr toplamı iyi olsa bile büyük düşüş riski gösterir.",
        "next": "Limit aşılınca sistem alımı durdurur (fren).",
    },
    "Edge kanıtı": {
        "plain": "Maliyet sonrası NET beklentinin istatistiksel olarak doğrulandığı kayıt.",
        "why": "Gerçek paraya geçmeden önce tek kanıt kaynağı budur.",
        "next": "Yoksa/bayatsa bütün yazma emirleri kapıda RED edilir.",
    },
    "Veri tazeliği": {
        "plain": "Fiyatın ne kadar güncel olduğu; ücretsiz kaynaklarda ~15 dakika gecikme olabilir.",
        "why": "Bayat fiyatla üretilen sinyal ve kanıt geçersizdir.",
        "next": "Veri yoksa 'VERİ-YOK' denir, tahmin üretilmez.",
    },
    "Fiyat alarmı": {
        "plain": "Belirlediğiniz fiyata ulaşıldığında panelde görünen haber bildirimi.",
        "why": "Alarm yalnızca haber vermek içindir; alım/satım emri değildir.",
        "next": "Karşı cihazda da görünür; karar ve işlem yine sizdedir (NO-GO).",
    },
    "Paper vs gerçek": {
        "plain": "Kurgusal hesaptaki sonuç, gerçek parayla aynı sonucu vereceğinizi göstermez.",
        "why": "Simüle dolumlar gerçek koşullardan daha iyi olabilir; gerçek stres yoktur.",
        "next": "Bu panel yalnızca çalışma alanıdır; gerçek karar ve sorumluluk sizdedir.",
    },
}


def card(name: str) -> dict[str, str]:
    c = CONCEPTS.get(str(name), {})
    return {"kavram": str(name), "ne_demek": c.get("plain", "Açıklama yok."),
            "neden_onemli": c.get("why", ""), "sonraki_adim": c.get("next", ""),
            "verdict": "NO-GO"}


def render(key: str | None = None) -> None:
    """Bir expander içinde sade açıklama gösterir."""
    name = str(key or list(CONCEPTS)[0])
    c = card(name)
    with st.expander(f"Ne demek? {name}", expanded=False):
        st.write(c["ne_demek"])
        if c["neden_onemli"]:
            st.caption("Neden önemli: " + c["neden_onemli"])
        if c["sonraki_adim"]:
            st.caption("Sıradaki adım: " + c["sonraki_adim"])
        st.caption("NO-GO · gerçek emir YOK")


def snapshot() -> dict[str, Any]:
    return {"ok": True, "concepts": sorted(CONCEPTS), "go": False,
            "verdict": "NO-GO", "live_allowed": False}
