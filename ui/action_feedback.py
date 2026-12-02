# -*- coding: utf-8 -*-
"""İŞLEM GERİ BİLDİRİMİ — Meta + Gemini ::DEV80.

Kullanıcı bir düğmeye bastığında dört şeyi NET görür:
    1) Ne yaptım?  2) Nasıl yaptım?  3) Ne olması gerekiyor?  4) Sonuç ne oldu?
Tek bir sözleşme; Windows (Streamlit) ve Android (Flutter) AYNI alanları kullanır.
Teknik dosya yolu /endpoint kullanıcıya gösterilmez; denetim kayıtlarında kalır.
Salt okunur, GO vermez, gerçek emir YOK.
"""
from __future__ import annotations

from typing import Any

import streamlit as st

ACTIONS: dict[str, dict[str, str]] = {
    "install.link": {
        "title": "Kurulum bağlantısı hazır",
        "what": "Telefonunuza kurulum bağlantısı ve SMS metni hazırlandı.",
        "how": "Bilgisayar kendi adresini buldu; bağlantı tek kullanımlık ve 10 dakika geçerli.",
        "expected": "SMS'i gönderip bağlantıyı telefonda açın, 'APK'yı indir' düğmesine basın, sonra yükleyin.",
        "next": "Telefonda 'Bilinmeyen kaynaklardan yükleme' onayını siz verirsiniz.",
    },
    "install.copy": {
        "title": "Bağlantı kopyalandı",
        "what": "Kurulum bağlantısı bilgisayarınızın panosuna kopyalandı.",
        "how": "Yerel pano kullanıldı; internete veya bir servise gönderilmedi.",
        "expected": "Bağlantıyı bir mesaja yapıştırıp telefonda açmanız.",
        "next": "Bağlantı 10 dakika sonra kendiliğinden geçersiz olur.",
    },
    "install.sms": {
        "title": "SMS uygulaması açıldı",
        "what": "Telefon numaranızla SMS uygulamasına geçildi.",
        "how": "Mesaj metni hazır geldi; hiçbir API anahtarı kullanılmadı.",
        "expected": "GÖNDER düğmesine sizin basmanız.",
        "next": "SMS'i gönderdikten sonra bağlantıyı telefondan açın.",
    },
    "install.reset": {
        "title": "Yeni bağlantı hazırlanabilir",
        "what": "Önceki bağlantı ekrandan kaldırıldı.",
        "how": "Eski tek kullanımlık kod silinmedi; sadece ekran sıfırlandı.",
        "expected": "Yeni bir bağlantı oluşturmanız.",
        "next": 'İsterseniz "Yeni bağlantı oluştur" ile tekrar deneyin.',
    },
    "analysis.scan": {
        "title": "Tarama tamamlandı",
        "what": "Seçili hisseler için sinyal ve risk verileri okundu.",
        "how": "Gerçek piyasa verisi kullanıldı; sonuçlar maliyet sonrası NET olarak hesaplandı.",
        "expected": "Sinyal kartlarını inceleyip kararı sizin vermeniz.",
        "next": "Kanıt doğrulanmadan sistem GO vermez; gerçek emir gönderilmez.",
    },
    "exchange.refresh": {
        "title": "Dünya borsaları güncellendi",
        "what": "Bölge → borsa → sembol listesi yenilendi.",
        "how": "Ücretsiz veri kaynağı kullanıldı; API anahtarı istenmedi.",
        "expected": "Listeyi incelemeniz; fiyatlar gecikmeli olabilir.",
        "next": "Veri yoksa panel 'VERİ-YOK' der; asla tahmin üretmez.",
    },
    "portfolio.refresh": {
        "title": "Kurgusal portföy yenilendi",
        "what": "Paper portföyünüzdeki kurgusal işlemler güncellendi.",
        "how": "Yalnızca kayıtlı kurgusal veri okundu; bakiye değişmedi.",
        "expected": "NET sonucu ve HODL karşılaştırmasını görmeniz.",
        "next": "Maliyet sonrası NET kanıtı yoksa NO-GO korunur.",
    },
    "evidence.save": {
        "title": "Kanıt kaydedildi",
        "what": "Deney kanıtı denetim defterine eklendi.",
        "how": "Kayıt salt okunur deftere yazıldı; değiştirilemez.",
        "expected": "Kanıtın doğrulanmasını beklemeniz.",
        "next": "Doğrulanmadan GO verilmez; gerçek emir çıkmaz.",
    },
    "paper.order": {
        "title": "Kurgusal işlem kaydedildi",
        "what": "İşlem yalnızca paper defterine yazıldı.",
        "how": "Gerçek borsaya hiçbir emir gönderilmedi.",
        "expected": "Maliyet sonrası NET sonucu görmeniz.",
        "next": "NO-GO korunur; karar yine sizde.",
    },
}


def card(action_id: str, ok: bool = True, detail: str = "") -> dict[str, Any]:
    """Tek platform sözleşmesi — her zaman aynı alanlar döner."""
    a = ACTIONS.get(str(action_id or "").strip())
    result = str(detail or "").strip()
    if a is None:
        return {"action_id": str(action_id or ""), "ok": False,
                "title": "İşlem tanınmadı",
                "what": "Bu işlem için açıklama bulunamadı.",
                "how": "Hiçbir değişiklik yapılmadı.",
                "expected": "Bilinen bir işlem seçmeniz.",
                "result": result or "İşlem tamamlanamadı.",
                "next": "NO-GO korunur; gerçek emir YOK.",
                "go": False, "verdict": "NO-GO", "live_allowed": False}
    return {
        "action_id": action_id, "ok": bool(ok), "title": a["title"],
        "what": a["what"], "how": a["how"], "expected": a["expected"],
        "result": result or ("İşlem tamamlandı." if ok else "İşlem tamamlanamadı."),
        "next": a["next"], "go": False, "verdict": "NO-GO", "live_allowed": False,
    }


def render(action_id: str, ok: bool = True, detail: str = "") -> dict[str, Any]:
    """Windows tarafında kullanıcıya dört alanı da gösterir."""
    c = card(action_id, ok, detail)
    with st.container(border=True):
        if c["ok"]:
            st.success(f"**{c['title']}**", icon=":material/check:")
        else:
            st.error(f"**{c['title']}**", icon=":material/error:")
        st.markdown(f"**Ne yaptım?** {c['what']}")
        st.markdown(f"**Nasıl?** {c['how']}")
        st.markdown(f"**Beklenen:** {c['expected']}")
        st.markdown(f"**Sonuç:** {c['result']}")
        st.caption(f"Sıradaki adım: {c['next']} · NO-GO · gerçek emir YOK")
    return c


def snapshot() -> dict[str, Any]:
    return {"ok": True, "actions": sorted(ACTIONS),
            "fields": ["title", "what", "how", "expected", "result", "next"],
            "go": False, "verdict": "NO-GO", "live_allowed": False}
