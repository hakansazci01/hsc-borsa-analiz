"""ÇOK DİLLİLİK ALTYAPISI (F0) — panel çeviri katmanı.

Kullanım:
    from ui import i18n
    i18n.dil_ayarla("en")
    i18n.cevir("panel.giris", kullanici="hakan")   # -> "Welcome, hakan"

Kurallar:
- Eksik çeviri önce Türkçeye, o da yoksa anahtarın kendisine düşer.
- Dil tercihi `users/dil.json` dosyasında saklanır (git dışı).
- `locales/<dil>.json` varsa yerleşik sözlüğün üzerine birleştirilir.
- Ağ yok, emir yok; salt metin.
"""
from __future__ import annotations

import json
import pathlib
from typing import Any

ROOT = pathlib.Path(__file__).resolve().parent.parent
USERS = ROOT / "users"
TERCIH = USERS / "dil.json"
LOCALES = ROOT / "locales"

VARSAYILAN = "tr"
DILLER = ("tr", "en")

#: Başlangıç sözlüğü (F1'de genişletilir). İngilizce anahtarlar Türkçeyle aynı.
_SOZLUK: dict[str, dict[str, str]] = {
    "tr": {
        "uygulama.ad": "HSC Borsa Analiz",
        "panel.giris": "Hoş geldin, {kullanici}",
        "panel.cikis": "Çıkış",
        "ortak.evet": "Evet",
        "ortak.hayir": "Hayır",
        "ortak.yukleniyor": "Yükleniyor…",
        "ortak.hata": "Hata",
        "para.bakiye": "Bakiye",
        "para.kar": "Kâr/Zarar",
        "emir.gercek_kapali": "Gerçek alım-satım emri gönderilmez (NO-GO)",
        "dil.secim": "Dil",
    },
    "en": {
        "uygulama.ad": "HSC Borsa Analiz",
        "panel.giris": "Welcome, {kullanici}",
        "panel.cikis": "Sign out",
        "ortak.evet": "Yes",
        "ortak.hayir": "No",
        "ortak.yukleniyor": "Loading…",
        "ortak.hata": "Error",
        "para.bakiye": "Balance",
        "para.kar": "Profit/Loss",
        "emir.gercek_kapali": "Real orders are never sent (NO-GO)",
        "dil.secim": "Language",
        # --- F1: Ana Panel (app_pages/ana_panel.py) ---
        "Ana Panel": "Main Panel",
        "### DURAKLAT · Net: -0,216% · CANLI KAPALI": "### PAUSED · Net: -0.216% · LIVE OFF",
        "Tüm görsel eklentiler tek ekranda. Sadece masraf sonrası NET geçerli.":
            "All visual add-ons on one screen. Only NET after costs counts.",
        "BTC gözlem": "BTC watch",
        "BTC fiyatı (₺)": "BTC price (₺)",
        "RSI (15 dk)": "RSI (15 min)",
        "Son kayıt": "Last update",
        "Mini HUD: uygulama küçültülüyken bile masaüstünde canlı durum gösterir (saydam · taşınabilir · NO-GO).":
            "Mini HUD: shows live status on the desktop even when the app is minimized (transparent · movable · NO-GO).",
        "Masaüstü katmanını açar.": "Opens the desktop overlay.",
        "Mini HUD açıldı (sol üstte).": "Mini HUD opened (top left).",
        "Son fiyat alarmı: {alarm} · {zaman} · NO-GO":
            "Last price alert: {alarm} · {zaman} · NO-GO",
        "Beklemede": "Waiting",
        "Çalışıyor": "Running",
        "Mini HUD": "Mini HUD",
        "Grid NET": "Grid NET",
        "1. Net vs HODL": "1. Net vs HODL",
        "Bekleyen alarm: {bekleyen} · Gerçekleşen: {gecmis} · Kontrol: {durum}":
            "Pending alerts: {bekleyen} · Triggered: {gecmis} · Check: {durum}",
        "Bekleyen alarm": "Pending alerts",
        "Gerçekleşen alarm": "Triggered alerts",
        "Kontrol durumu": "Check status",
        "İzleme listesi ve fiyat alarmları (iki cihazda aynı)":
            "Watchlist and price alerts (same on both devices)",
        "Aynı kullanıcı adıyla giriş yapan PC ve telefon aynı listeyi görür. Alarm yalnızca uygulama içinde gösterilir; gerçek emir YOK.":
            "PC and phone logged in with the same user name see the same list. Alerts are shown only inside the app; no real orders.",
        "Yeni varlık ekle": "Add new asset",
        "Örn. SOL_TRY veya THYAO.IS": "e.g. SOL_TRY or THYAO.IS",
        "Varlığı ekle": "Add asset",
        "Eklediğiniz varlık için alarm kurabilirsiniz.":
            "You can set alerts for the asset you add.",
        "Lütfen geçerli bir varlık adı yazın.": "Please enter a valid asset name.",
        "Sembol": "Symbol",
        "Koşul": "Condition",
        "üstünde": "above",
        "altında": "below",
        "Eşik fiyat": "Threshold price",
        "Alarm ekle": "Add alert",
        "Kayıtlı eşik aşılınca panelde uyarı görünür.":
            "A warning appears in the panel when the saved threshold is crossed.",
        "Bu alarm zaten var — bekleyenleri aşağıdan görebilirsiniz.":
            "This alert already exists — see pending ones below.",
        "Henüz alarm yok — paper-only, NO-GO korunur.":
            "No alerts yet — paper-only, NO-GO kept.",
        "Kaldırılacak sembol": "Symbol to remove",
        "Sembolü kaldır": "Remove symbol",
        "Tetiklenenleri temizle": "Clear triggered",
        "Silinecek alarm": "Alert to delete",
        "Alarmı sil": "Delete alert",
        "Yeni eşik": "New threshold",
        "Eşiği güncelle": "Update threshold",
        "Alarm geçmişi (tetiklenenler · NO-GO)":
            "Alert history (triggered · NO-GO)",
        "Alarm geçmişini CSV indir": "Download alert history as CSV",
        "BTC Tut": "BTC Hold",
        "Fark": "Difference",
        "Grid HODL'dan az kaybetti: {grid_better} — ama mutlak kâr yok: {absolute_profit} → **{verdict}**":
            "Grid lost less than HODL: {grid_better} — but no absolute profit: {absolute_profit} → **{verdict}**",
        "2. İzleme: saatlik fee / spread": "2. Monitoring: hourly fee / spread",
        "Emir: {emir} · canlı izin: {izin}": "Orders: {emir} · live allowed: {izin}",
        "İzleme verisi okunamadı.": "Monitoring data could not be read.",
        "İzleme dosyası yok.": "No monitoring file.",
        "Tek maliyet kaynağı: komisyon %{komisyon:.2f}, yay %{yay:.2f}, kayma %{kayma:.2f}":
            "Single cost source: commission {komisyon:.2f}%, spread {yay:.2f}%, slippage {kayma:.2f}%",
        "3. Günlük rapor kartı": "3. Daily report card",
        "Karar": "Decision",
        "Neden: ": "Reason: ",
        "Rapor kartı yüklenemedi.": "Report card could not be loaded.",
        "4. Haftalık özet + sağlık": "4. Weekly summary + health",
        "Haftalık NET": "Weekly NET",
        "Sistem sağlığı": "System health",
        "Not: yeşil rozet sistem sağlığını gösterir; edge kararı NO-GO'dan bağımsızdır.":
            "Note: the green badge shows system health; the edge decision is independent of NO-GO.",
        "Haftalık kart yüklenemedi.": "Weekly card could not be loaded.",
        "5. Fee karşılaştırma + uyarılar": "5. Fee comparison + warnings",
        "Uyarı: ": "Warning: ",
        "yok": "none",
        "Fee tablosu yüklenemedi.": "Fee table could not be loaded.",
        "6. Dışa aktarma + yedek": "6. Export + backup",
        "Raporu CSV indir": "Download report as CSV",
        "Yedek alındı: **{dosya}** kritik dosya · {verdict}":
            "Backup created: **{dosya}** critical files · {verdict}",
        "Yedekleme: users/backups/ altında manifest + SHA256 doğrulamalı.":
            "Backup: under users/backups/ with manifest + SHA256 verification.",
        "Dışa aktarma/yedek yüklenemedi.": "Export/backup could not be loaded.",
        "7. Ayarlar + log görüntüleyici": "7. Settings + log viewer",
        "Ayarlar kartı: {durum} — misafirde kaydetme engelli: {engel}":
            "Settings card: {durum} — saving blocked for guests: {engel}",
        "salt okunur": "read-only",
        "yazılabilir": "writable",
        "log yok": "no log",
        "Son {n} log satırı (tek tıkla görüntüle):":
            "Last {n} log lines (click to view):",
        "Log filtresi": "Log filter",
        "Eşleşen satır: {n}": "Matching lines: {n}",
        "eşleşme yok": "no match",
        "Ayarlar/log paneli yüklenemedi.": "Settings/log panel could not be loaded.",
        "8. Sistem özeti": "8. System summary",
        "Detay: KÂR MERKEZİ, Fırsat maliyeti, Sinyal kalitesi, Finansal analiz.":
            "Details: PROFIT CENTER, Opportunity cost, Signal quality, Financial analysis.",
    },
}


def _ozel_sozluk(dil: str) -> dict[str, str]:
    try:
        veri = json.loads((LOCALES / f"{dil}.json").read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in veri.items()} if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


def sozluk(dil: str) -> dict[str, str]:
    """Bir dilin birleşik sözlüğü (yerleşik + locales dosyası)."""
    return {**_SOZLUK.get(dil, {}), **_ozel_sozluk(dil)}


def dil() -> str:
    """Etkin dil (users/dil.json > varsayılan)."""
    try:
        v = str(json.loads(TERCIH.read_text(encoding="utf-8")).get("dil") or "")
    except (OSError, ValueError):
        v = ""
    return v if v in DILLER else VARSAYILAN


def dil_ayarla(dil_: str) -> str:
    """Dili seç ve kalıcı sakla; geçersizse varsayılana döner."""
    secili = dil_ if dil_ in DILLER else VARSAYILAN
    try:
        TERCIH.parent.mkdir(parents=True, exist_ok=True)
        TERCIH.write_text(json.dumps({"dil": secili}, ensure_ascii=False),
                          encoding="utf-8")
    except OSError:
        pass
    return secili


def cevir(anahtar: str, dil_: str | None = None, **kw: Any) -> str:
    """Anahtarı çevir: hedef dil → Türkçe → anahtar. {alanlar} biçimlenir."""
    hedef = dil_ if dil_ in DILLER else dil()
    metin = (sozluk(hedef).get(anahtar)
             or sozluk(VARSAYILAN).get(anahtar)
             or anahtar)
    if kw:
        try:
            metin = metin.format(**kw)
        except (KeyError, IndexError, ValueError):
            pass
    return metin


def m(metin: str, **kw: Any) -> str:
    """Serbest sayfa metnini çevir (Türkçe kaynak metin anahtar olarak kullanılır).

    Sözlükte çevirisi yoksa metin AYNEN döner (Türkçe davranış bozulmaz).
    Örnek: ``i18n.m("Bekleyen alarm: {n}", n=3)``.
    """
    return cevir(str(metin), **kw)


def kapsam() -> dict[str, Any]:
    """Diller arası eksik anahtarlar (F1 çeviri kapsamı testi için)."""
    tr = set(sozluk("tr"))
    sonuc: dict[str, Any] = {"diller": list(DILLER), "eksik": {}}
    for d in DILLER:
        if d == "tr":
            continue
        sonuc["eksik"][d] = sorted(tr - set(sozluk(d)))
    return sonuc
