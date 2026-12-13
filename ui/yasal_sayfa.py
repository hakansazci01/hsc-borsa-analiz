"""YASAL SAYFALAR (F3) — gizlilik politikası ve kullanım koşulları HTML.

Mağaza gereksinimi olan "barındırılan gizlilik politikası URL'si" için
backend ``/privacy`` ve ``/terms`` uçları bu modülü kullanır (tünel
üzerinden https URL olarak da erişilebilir).

- TR/EN içerik; ``dil`` parametresi desteklenmeyen dilde Türkçeye düşer.
- Tüm değerler ``html.escape`` ile kaçırılır (XSS yok).
- Taslaktır: hukuk incelemesi ve veri sorumlusu bilgisi yayın öncesi gerekir.
Emir üretmez, kapıyı açmaz.
"""
from __future__ import annotations

import html as _html
from typing import Any

DILLER = ("tr", "en")
BASLIK = {
    "privacy": {"tr": "Gizlilik Politikası", "en": "Privacy Policy"},
    "terms": {"tr": "Kullanım Koşulları", "en": "Terms of Use"},
}
ICERIK: dict[str, dict[str, list[tuple[str, str]]]] = {
    "privacy": {
        "tr": [
            ("İşlenen veriler",
             "Hesap adı, şifre özeti (ters çevrilemez PBKDF2), işlem/portföy kayıtları, "
             "cihaz bağlantı bilgisi ve ayarlar. API anahtarları yalnızca yerel şifreli kasada tutulur."),
            ("Amaç", "Hizmeti sunmak, analiz, güvenlik ve denetim kayıtları."),
            ("Aktarım", "Üçüncü taraflara satış/aktarım YOK. Borsa API'leri yalnızca sizin "
                        "anahtarınızla, sizin adınıza sorgulanır."),
            ("Saklama", "Yerel olarak siz silene kadar; yerel dosyalar cihazınızda kalır."),
            ("Haklarınız (KVKK/GDPR)", "Erişme, düzeltme, silme, taşıma ve işlemeye itiraz. "
                                       "Talepler: yerel hesap yönetimi ekranı ya da veri sorumlusu."),
            ("Çerez/oturum", "Yalnızca oturum için gerekli yerel çerezler kullanılır."),
            ("Çocuklar", "18 yaş altı hedeflenmez."),
            ("Veri sorumlusu", "Hukuki kuruluş bilgisi yayın öncesi doldurulacaktır."),
        ],
        "en": [
            ("Data processed",
             "Account name, password digest (irreversible PBKDF2), trade/portfolio records, "
             "device connection info and settings. API keys are stored only in the local encrypted vault."),
            ("Purpose", "Providing the service, analytics, security and audit records."),
            ("Sharing", "None sold or shared with third parties. Exchange APIs are queried only "
                        "with your key and on your behalf."),
            ("Retention", "Locally until you delete it; local files stay on your device."),
            ("Your rights (GDPR/KVKK)", "Access, rectification, erasure, portability and objection. "
                                        "Requests via the local account screen or the data controller."),
            ("Cookies/session", "Only strictly necessary local session cookies are used."),
            ("Children", "Not directed to anyone under 18."),
            ("Data controller", "Legal entity details will be completed before publication."),
        ],
    },
    "terms": {
        "tr": [
            ("Hizmet", "Bu uygulama analiz ve karar-destek aracıdır; finansal danışmanlık değildir."),
            ("Hesap güvenliği", "Şifre, cihaz ve API anahtarlarınızın güvenliğinden siz sorumlusunuz."),
            ("Gerçek emir yetkisi", "Yalnızca sistemin kanıt eşikleri ve insan onayı mekanizması "
                                    "geçtiğinde etkinleşebilir; varsayılan durum KAPALI (NO-GO)."),
            ("Yasal kullanım", "Hizmeti yasa dışı amaçla kullanamazsınız; bulunduğunuz ülkenin "
                               "düzenlemelerine uymak sizin sorumluluğunuzdadır."),
            ("Yaş", "18 yaşından küçük kullanıcılara yönelik değildir."),
            ("Risk", "Kripto varlıklar yüksek oynaklık taşır; sermayenin tamamı kaybedilebilir. "
                     "Yatırım tavsiyesi değildir."),
            ("Sorumluluk", "Hizmet 'olduğu gibi' sunulur; dolaylı zararlar dahil sorumluluk "
                           "yasaların izin verdiği azami ölçüde kabul edilmez."),
        ],
        "en": [
            ("Service", "This application is an analysis and decision-support tool; it is not financial advice."),
            ("Account security", "You are responsible for your password, device and API keys."),
            ("Real-order authority", "It can only activate when the system's evidence thresholds and the "
                                     "human authorization mechanism pass; the default is CLOSED (NO-GO)."),
            ("Lawful use", "You may not use the service for unlawful purposes; you are responsible for "
                           "complying with the regulations of your jurisdiction."),
            ("Age", "Not directed to users under 18."),
            ("Risk", "Crypto assets are highly volatile; you may lose all capital. Not investment advice."),
            ("Liability", "The service is provided 'as is'; liability for indirect damages is excluded "
                          "to the maximum extent permitted by law."),
        ],
    },
}


def dil_sec(dil: str | None) -> str:
    d = str(dil or "tr").lower()[:2]
    return d if d in DILLER else "tr"


def sayfa(bolum: str, dil: str | None = None) -> str:
    """Tam HTML sayfa (kaçırılmış içerik). Bilinmeyen bölüm -> privacy."""
    b = bolum if bolum in ICERIK else "privacy"
    d = dil_sec(dil)
    baslik = _html.escape(BASLIK[b][d])
    maddeler = "".join(
        f"<section><h2>{_html.escape(ad)}</h2><p>{_html.escape(metin)}</p></section>"
        for ad, metin in ICERIK[b][d])
    return f"""<!doctype html>
<html lang="{d}" dir="{'rtl' if d == 'ar' else 'ltr'}">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{baslik} · HSC Borsa Analiz</title>
<style>body{{font-family:system-ui,sans-serif;max-width:760px;margin:2rem auto;padding:0 1rem;line-height:1.55;color:#1f2937}}
h1{{font-size:1.6rem}} h2{{font-size:1.05rem;margin-top:1.4rem}} .not{{background:#f3f4f6;padding:.75rem;border-radius:8px;font-size:.9rem}}</style>
</head>
<body>
<h1>{baslik}</h1>
<p class="not">{_html.escape('Taslak metin: hukuk incelemesi ve veri sorumlusu bilgisi yayın öncesi tamamlanacaktır.' if d == 'tr' else 'Draft text: legal review and data controller details will be completed before publication.')}</p>
{maddeler}
<p class="not">HSC Borsa Analiz · NO-GO · {_html.escape('Yatırım tavsiyesi değildir.' if d == 'tr' else 'Not investment advice.')}</p>
</body></html>"""


def analiz() -> dict[str, Any]:
    return {"bolumler": sorted(ICERIK), "diller": list(DILLER),
            "taslak": True, "verdict": "NO-GO", "live_allowed": False}


__all__ = ["DILLER", "BASLIK", "ICERIK", "dil_sec", "sayfa", "analiz"]
