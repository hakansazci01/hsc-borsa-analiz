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
DILLER = ("tr", "en", "de", "ar")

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
        "para.kar": "Kar/Zarar",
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
        "### DURAKLAT · Net: {net} · CANLI KAPALI": "### PAUSED · Net: {net} · LIVE OFF",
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
        # --- F1: Ayarlar (app_pages/ayarlar.py) ---
        "Ayarlar": "Settings",
        "Değişiklikler **Kaydet**'e bastığınızda analiz sayfalarına yansır ve tarayıcıda saklanır. Her ayarın üzerine fareyi getirerek neyi değiştirdiğinizi görebilirsiniz.":
            "Changes apply to analysis pages when you press **Save** and are stored in the browser. Hover over each setting to see what it changes.",
        "Ayarlarda nereye ne yazmalı?": "What goes where in Settings?",
        "**İzleme listesi:** Hisse ekle alanına `THYAO` veya `GARAN` yazıp Ekleyin; tam liste BIST tarayıcı sayfasındadır.":
            "**Watchlist:** Type `THYAO` or `GARAN` in the add-stock field and press Add; the full list is on the BIST screener page.",
        "**Risk profili:** Temkinli/Dengeli/Atak seçimi sinyal eşiklerini ve pozisyon boyutunu değiştirir.":
            "**Risk profile:** Cautious/Balanced/Aggressive changes signal thresholds and position size.",
        "**Bildirim kanalları:** ntfy/Telegram/e-posta tamamen opsiyoneldir; anahtar olmadan da çalışır.":
            "**Notification channels:** ntfy/Telegram/email are fully optional; the app works without keys.",
        "**Kaydet:** Değişiklikler Kaydet'e basıldığında geçerli olur; Varsayılana dön geri alır.":
            "**Save:** Changes take effect when you press Save; Reset to defaults undoes them.",
        "**Veri sıfırlama:** Hesabım sayfasındaki Verilerimi sıfırla ayarları, portföyü ve performans defterini temizler.":
            "**Data reset:** Reset my data on the Account page clears settings, portfolio and the performance journal.",
        "Nereye ne yazmalı?": "What goes where?",
        "Varsayılan ayarlar nelerdir?": "What are the default settings?",
        "Uygulama ilk açıldığında veya **Varsayılana dön**'e basıldığında bu değerler kullanılır. Kişisel ayarlarınız kaydedilmediği sürece varsayılanlar geçerlidir.":
            "These values are used when the app first opens or when **Reset to defaults** is pressed. Defaults apply until your personal settings are saved.",
        "Ayar": "Setting",
        "Varsayılan": "Default",
        "Açıklama": "Description",
        "İzleme listesi": "Watchlist",
        "Veri aralığı": "Data range",
        "Risk profili": "Risk profile",
        "Güçlü AL / AL eşiği": "Strong BUY / BUY threshold",
        "SAT / Güçlü SAT eşiği": "SELL / Strong SELL threshold",
        "RSI eşikleri": "RSI thresholds",
        "Pozisyon büyüklüğü": "Position size",
        "Stop / Hedef": "Stop / Target",
        "Başlangıç sermayesi": "Initial capital",
        "Azami pozisyon": "Max positions",
        "Uygulamanın varsayılan ayarları ve açıklamaları":
            "The app's default settings and their descriptions",
        "Takip edilecek hisseler": "Stocks to follow",
        "Özel sembol ekle": "Add a custom symbol",
        "Örn. BIMAS.IS veya MSFT": "e.g. BIMAS.IS or MSFT",
        "Ekle": "Add",
        "Yazdığınız sembolü izleme listesine ekler.":
            "Adds the symbol you typed to the watchlist.",
        "{sym} listeye eklendi.": "{sym} added to the list.",
        "Veri ayarları ve risk profili": "Data settings and risk profile",
        "Veri periyodu": "Data period",
        "Zaman aralığı": "Time interval",
        "Sinyal eşikleri": "Signal thresholds",
        "Güçlü AL ≥": "Strong BUY ≥",
        "AL ≥": "BUY ≥",
        "SAT ≤": "SELL ≤",
        "Güçlü SAT ≤": "Strong SELL ≤",
        "Nötr": "Neutral",
        "RSI aşırı düşük": "RSI oversold",
        "RSI aşırı yüksek": "RSI overbought",
        "Gösterge ağırlıkları": "Indicator weights",
        "Risk yönetimi": "Risk management",
        "Maksimum açık pozisyon": "Maximum open positions",
        "İşlem başına sermaye %": "Capital per trade %",
        "Stop-loss %": "Stop-loss %",
        "Take-profit %": "Take-profit %",
        "Performans defterinde maliyetleri düş":
            "Subtract costs in the performance journal",
        "Spread varsayımı %": "Spread assumption %",
        "İşlem koruma kuralları": "Trade protection rules",
        "Cooldown (bar)": "Cooldown (bars)",
        "Stop uyarısı (adet)": "Stop warning (count)",
        "Günlük zarar limiti %": "Daily loss limit %",
        "Drawdown durma %": "Drawdown halt %",
        "Bildirim kanalları": "Notification channels",
        "Telegram botu nasıl oluşturulur? (3 adım)":
            "How to create a Telegram bot? (3 steps)",
        "1. Telegram'da **@BotFather**'a git, `/newbot` yaz. Botun adını ve kullanıcı adını belirle; sana uzun bir **token** verir. Onu aşağıdaki *Bot token* alanına yapıştır.\n2. Token'ı aldıktan sonra yeni botuna Telegram'dan bir mesaj gönder (örn. `/start`).\n3. Aşağıdaki **Chat ID'yi otomatik algıla** düğmesine bas; ID kendiliğinden dolar. Alternatif olarak @userinfobot'a `/start` yazıp ID'ni kopyalayabilirsin.":
            "1. In Telegram go to **@BotFather** and type `/newbot`. Choose the bot's name and username; it gives you a long **token**. Paste it into the *Bot token* field below.\n2. After getting the token, send a message to your new bot on Telegram (e.g. `/start`).\n3. Press **Detect Chat ID automatically** below; the ID fills in by itself. Alternatively type `/start` to @userinfobot and copy your ID.",
        "Bot görüşmeleri Telegram sunucularında saklanır. Token/chat ID yalnızca bu makinedeki secrets.toml dosyasına kaydedilir.":
            "Bot conversations are stored on Telegram servers. The token/chat ID is saved only to secrets.toml on this machine.",
        "Telegram bildirimlerini etkinleştir": "Enable Telegram notifications",
        "Bot token": "Bot token",
        "BotFather'dan alınan token": "Token from BotFather",
        "Chat ID": "Chat ID",
        "Örn. 123456789": "e.g. 123456789",
        "Chat ID'yi otomatik algıla": "Detect Chat ID automatically",
        "Botunuza Telegram'dan mesaj gönderdikten sonra ID'yi otomatik bulur.":
            "Finds the ID automatically after you message your bot on Telegram.",
        "Chat ID bulundu: {found}": "Chat ID found: {found}",
        "Telegram bilgilerini kaydet": "Save Telegram details",
        "Token ve chat id'yi secrets.toml dosyasına yazar.":
            "Writes the token and chat id to secrets.toml.",
        "Telegram bilgileri kaydedildi (değerler gösterilmez). Kontrol komutları (/bakiye /durum /durdur), işçiler yeniden başladığında etkinleşir — Sistem Durumu sayfasından doğrulayın.":
            "Telegram details saved (values are not shown). Control commands (/balance /status /stop) become active when the workers restart — verify on the System Status page.",
        "Telegram test bildirimi": "Telegram test notification",
        "Alternatif 1: ntfy.sh push bildirimi (hesapsız)":
            "Alternative 1: ntfy.sh push notification (no account)",
        "ntfy bildirimlerini etkinleştir": "Enable ntfy notifications",
        "ntfy konusu": "ntfy topic",
        "Rastgele konu oluştur": "Create a random topic",
        "Yeni konu oluşturuldu.": "New topic created.",
        "ntfy aboneliğini aç: {topic}": "Open the ntfy subscription: {topic}",
        "ntfy bilgilerini kaydet": "Save ntfy details",
        "ntfy konusu kaydedildi.": "ntfy topic saved.",
        "ntfy test bildirimi": "ntfy test notification",
        "Alternatif 2: e-posta bildirimi (Gmail)":
            "Alternative 2: email notification (Gmail)",
        "E-posta bildirimlerini etkinleştir": "Enable email notifications",
        "Gmail adresi": "Gmail address",
        "Uygulama şifresi (16 haneli)": "App password (16 characters)",
        "Alıcı (boşsa gönderen)": "Recipient (sender if empty)",
        "E-posta bilgilerini kaydet": "Save email details",
        "E-posta ayarları kaydedildi.": "Email settings saved.",
        "E-posta test bildirimi": "Email test notification",
        "Ayarları kaydet": "Save settings",
        "Misafir modu salt okunur — ayarlar kaydedilemez.":
            "Guest mode is read-only — settings cannot be saved.",
        "En az bir hisse sembolü seçmelisiniz.":
            "You must select at least one stock symbol.",
        "Ayarlar kaydedildi ve analizler yenilendi.":
            "Settings saved and analyses refreshed.",
        "Varsayılana dön": "Reset to defaults",
        "Mevcut ayarların JSON görünümü (gizli alanlar maskeli)":
            "JSON view of current settings (secrets masked)",
        # --- F1: Kâr Merkezi kâr atfı bölümü ---
        "Kâr atfı — kayıplar nereden geliyor?":
            "Profit attribution — where do losses come from?",
        "İşlem": "Trades",
        "Toplam net": "Total net",
        "Kazanma oranı": "Win rate",
        "Kâr faktörü": "Profit factor",
        "Tanısal analiz; emir üretmez, NO-GO değişmez.":
            "Diagnostic analysis; it does not create orders and does not change NO-GO.",
        # --- F1: Laboratuvar parametre optimizasyonu ---
        "Parametre optimizasyonu (walk-forward)":
            "Parameter optimization (walk-forward)",
        "En iyi parametre TÜM veride değil, eğitim diliminde seçilir ve görülmemiş test diliminde ölçülür. OOS kanıtı olmadan parametre kullanılmaz; NO-GO korunur.":
            "The best parameter is chosen on the training slice, not all data, and measured on the unseen test slice. Without OOS evidence the parameter is not used; NO-GO stays.",
        "En iyi parametre": "Best parameter",
        "Eğitim net %": "Train net %",
        "OOS net %": "OOS net %",
        "Aşırı-uydurma işareti: eğitimde iyi, testte kötü. Bu parametre kullanılmamalı.":
            "Overfitting sign: good in training, bad in test. This parameter should not be used.",
        "OOS pozitif ve şans eşiğinin üzerinde; yine de tek dilim kanıt değildir (NO-GO).":
            "OOS is positive and above the chance threshold; still, one slice is not proof (NO-GO).",
        "OOS kanıtı yok: parametre seçimi yapılmadı, NO-GO korunur.":
            "No OOS evidence: parameter selection not made, NO-GO kept.",
        "Optimizasyon çalıştırılamadı: {p0}":
            "Optimization could not run: {p0}",
        # --- F1: AI yorumu (yerel model) ---
        "AI yorumu (yerel model)": "AI commentary (local model)",
        "Yorum üret": "Generate commentary",
        "Yerel model yanıtı": "Local model response",
        "AI yanıtı alınamadı: {p0}": "AI response unavailable: {p0}",
    },
}


def _ozel_sozluk(dil: str) -> dict[str, str]:
    try:
        veri = json.loads((LOCALES / f"{dil}.json").read_text(encoding="utf-8"))
        return {str(k): str(v) for k, v in veri.items()} if isinstance(veri, dict) else {}
    except (OSError, ValueError):
        return {}


# Yeni panel sayfalarının İngilizce karşılıkları (F1 kapsam testi).
_SOZLUK["en"].update({
    # P0-73 — ana_panel ve karar_ekrani İngilizce kapsamı.
    "Karar Ekranı": "Decision Screen",
    "Edge": "Edge",
    "Koruma": "Protection",
    # Kuyruk 2/3 — karar ekranı serbest metinleri.
    "Pozisyon sayısı:": "Position count:",
    "beklenen kazanç < min_edge_pct → geçmedi":
        "expected gain < min_edge_pct → not passed",
    "Açık pozisyon sayısı:": "Open position count:",
    "Kapanan işlem:": "Closed trades:",
    "Kümülatif net (%):": "Cumulative net (%):",
    "Başlangıç kasa:": "Initial capital:",
    "Veri tazeliği: kaynak yoksa —": "Data freshness: — if no source",
    "Açık pozisyon yok → BEKLE": "No open position → WAIT",
    # Kuyruk 2/4 — limit giriş görünürlüğü.
    "Limit giriş takibi": "Limit entry tracking",
    "Bekleyen limit giriş yok.": "No pending limit entry.",
    "Sembol": "Symbol",
    "İstenen": "Requested",
    "Dolan": "Filled",
    "Kalan": "Remaining",
    "Yaş (sn)": "Age (s)",
    "Durum": "Status",
    "Emir ID": "Order ID",
    "Koruma sürücüsü taze: tur {p0} · {p1} sn":
        "Protection driver fresh: round {p0} · {p1} s",
    "Tanılama paketi": "Diagnostic package",
    "Sırlar maskelenir; yalnız özet, durum istatistiği ve son log satırları. Paket diske yazılmaz.":
        "Secrets are masked; only a summary, state statistics and recent log "
        "lines. The package is not written to disk.",
    "Tanılama paketi indir": "Download diagnostic package",
    "Tanılama paketi üretilemedi: {p0}":
        "Diagnostic package could not be produced: {p0}",
    "İşlem geçmişi boş — kapanmış SAT kaydı yok.":
        "Trade history is empty — no closed SELL record.",
    "İşlem": "Trades",
    "Net toplam": "Net total",
    "Kazanma": "Win rate",
    "En kötü": "Worst",
    "İşlem geçmişini CSV indir": "Download trade history CSV",
    "Maker iptal izi": "Maker cancel trail",
    "Maker iptal kaydı yok.": "No maker cancel record.",
    "Son iptal sayısı": "Recent cancel count",
    "Bildirimler": "Notifications",
    "Okunmamış: {p0}": "Unread: {p0}",
    "Kritik okunmamış bildirim: {p0}": "Unread critical notifications: {p0}",
    "Tümünü okundu işaretle": "Mark all as read",
    "Son otomatik yedek doğrulandı: {p0} dosya":
        "Latest automatic backup verified: {p0} files",
    "Otomatik yedek doğrulanamadı: {p0}":
        "Automatic backup could not be verified: {p0}",
    "{ad}: yükleniyor…": "{ad}: loading…",
    # 8d — ortak yükleme/hata/boş durum metinleri
    "Yükleniyor…": "Loading…",
    "Veri yok": "No data",
    "Hata: {p0}": "Error: {p0}",
    "Yeniden dene": "Retry",
    "KILL_SWITCH AKTİF — yeni emir açılmaz. Kaldırmak insan onayı ister.":
        "KILL_SWITCH ACTIVE — no new orders. Removing it requires human approval.",
    "Kill-switch durumu okunamadı — güvenli kabul: yeni emir yok.":
        "Kill-switch status unreadable — treated as safe: no new orders.",
    # P0-74 — 2FA yönetimi
    "İki adımlı doğrulama (2FA)": "Two-step verification (2FA)",
    "2FA yönetimi için giriş yapın.": "Sign in to manage 2FA.",
    "2FA AÇIK · kalan kurtarma kodu: {p0}": "2FA ON · recovery codes left: {p0}",
    "Mevcut 2FA veya kurtarma kodu": "Current 2FA or recovery code",
    "2FA kapat": "Turn off 2FA",
    "2FA kapatıldı.": "2FA turned off.",
    "Kod geçersiz.": "Invalid code.",
    "2FA kapalı. Authenticator ile açabilirsiniz.":
        "2FA is off. You can enable it with an authenticator.",
    "2FA kur": "Set up 2FA",
    "Authenticator uygulamasına bu anahtarı girin (veya URI):":
        "Enter this key (or URI) in your authenticator app:",
    "Authenticator kodu (6 hane)": "Authenticator code (6 digits)",
    "Doğrula ve etkinleştir": "Verify and enable",
    "2FA etkinleştirildi.": "2FA enabled.",
    "Kurtarma kodları BİR KEZ gösterilir; güvenli yere yazın:":
        "Recovery codes are shown ONCE; store them safely:",
    "Kodları gördüm, gizle": "I have seen the codes, hide them",
    "Başlangıç kaydı yok — net hesaplanamıyor.":
        "No initial capital record — net cannot be computed.",
    "Grafik için kapanmış işlem kaydı yok.":
        "No closed trades for the chart.",
    "Kapalı işlem neti (kümülatif): {net} · {n} kapalı işlem":
        "Closed trade net (cumulative): {net} · {n} closed trades",
    "Koruma sürücüsü durumu yok — OCO yoklaması çalışmıyor olabilir.":
        "No protection driver status — OCO polling may not be running.",
    "Maliyet eşiği: {e:.2f}% (config)": "Cost threshold: {e:.2f}% (config)",
    "OCO koruma durumu okunamadı — yeni pozisyonlar için kapı kapalı sayılır.":
        "OCO protection status unreadable — the gate is treated as closed "
        "for new positions.",
    "OCO yoklaması HATA — yeni pozisyon açılamaz: {neden}":
        "OCO polling ERROR — new positions cannot be opened: {neden}",
    "Portföy getirisi: {net}": "Portfolio return: {net}",
    "Veri bayat: {yas:.0f} sn önce güncellendi (eşik aşıldı).":
        "Stale data: last updated {yas:.0f} s ago (threshold exceeded).",
    "Yedek alındı ({dosya} dosya) ancak SIRLAR YEDEĞE KONMADI: "
    "sifreleme_parolasi_yok. Parola verilmeden şifreli sır yedeği yazılmaz; "
    "sırlar için parolalı yedek alın.":
        "Backup taken ({dosya} files) but SECRETS WERE NOT INCLUDED: "
        "sifreleme_parolasi_yok. Encrypted secret backup is not written "
        "without a password; take a password-protected backup for secrets.",
    "Yerel OCO koruma: {n} bracket borsada değil — süreç çökerse "
    "stop-hedef KAYBOLUR.":
        "Local OCO protection: {n} brackets not on the exchange — if the "
        "process crashes, stop/target are LOST.",
    "İlk: {a:.2f}% · Son: {b:.2f}% ({n} kapanış)":
        "First: {a:.2f}% · Last: {b:.2f}% ({n} closes)",
    "Araçlar": "Tools",
    "Bar Replay": "Bar Replay",
    "Bar replay": "Bar replay",
    "Başa sar": "Rewind",
    "Bot Durumu": "Bot Status",
    "Durdur": "Stop",
    "Geri": "Back",
    "Grafik Stüdyo": "Chart Studio",
    "Grafik stüdyo": "Chart studio",
    "Grafik & Oynatma": "Charts & Playback",
    "Hisse Analizi": "Stock Analysis",
    "Hızlı erişim": "Quick access",
    "Kaynak": "Source",
    "Mum konumu": "Candle position",
    "Oynat": "Play",
    "Oynatma hızı (mum/sn)": "Playback speed (candles/s)",
    "Piyasalar": "Markets",
    "Portföy & Risk": "Portfolio & Risk",
    "Risk": "Risk",
    "SMA(20): {p0} · Konum {p1}/{p2}": "SMA(20): {p0} · Position {p1}/{p2}",
    "Sona git": "Go to end",
    "Veri yok. Sembolü kontrol et veya farklı aralık seç.":
        "No data. Check the symbol or pick another interval.",
    "İleri": "Forward",
    "Geçmiş mumları adım adım oynat: her adımda RSI/SMA yeniden hesaplanır. "
    "Salt okunur analizdir; gerçek emir gönderilmez, **NO-GO** korunur.":
        "Play past candles step by step: RSI/SMA are recomputed at each "
        "step. Read-only analysis; no real orders, **NO-GO** stays.",
    "**Fibonacci**": "**Fibonacci**",
    "**Trend çizgisi**": "**Trend line**",
    "**Yatay seviye**": "**Horizontal level**",
    "Başlangıç": "Start",
    "Başlangıç fiyatı": "Start price",
    "Başlangıç tarihi": "Start date",
    "Bitiş": "End",
    "Bitiş fiyatı": "End price",
    "Bitiş tarihi": "End date",
    "Etiket": "Label",
    "Fibonacci çiz": "Draw Fibonacci",
    "Geçersiz fiyat.": "Invalid price.",
    "Mum grafiği üzerine yatay seviye, Fibonacci ve trend çizgisi ekle. "
    "Salt okunur analizdir; gerçek emir gönderilmez, **NO-GO** korunur.":
        "Add horizontal levels, Fibonacci and trend lines on the candle "
        "chart. Read-only analysis; no real orders, **NO-GO** stays.",
    "Seviye ekle": "Add level",
    "Seçileni sil": "Delete selected",
    "Silinecek seviye": "Level to delete",
    "Trend için iki farklı nokta gerekir.":
        "A trend needs two distinct points.",
    "Trend çiz": "Draw trend",
    "Tüm çizimleri temizle": "Clear all drawings",
    "Çizim araçları": "Drawing tools",
    "Alarm kur": "Set alert",
    "BIST HİSSELERİNİ TARA": "SCAN BIST STOCKS",
    "BIST hisseleri borsapy üzerinden günlük mumlarla taranır: trend "
    "(SMA20/50), 20 günlük getiri, RSI ve hacim canlılığı skorlanır. "
    "Salt okunur analizdir; **NO-GO**.":
        "BIST stocks are scanned with daily candles via borsapy: trend "
        "(SMA20/50), 20-day return, RSI and volume activity are scored. "
        "Read-only analysis; **NO-GO**.",
    "Bekleyen/son alarmlar:": "Pending/recent alerts:",
    "En fazla 100 sembol taranır; liste kırpıldı.":
        "At most 100 symbols are scanned; the list was trimmed.",
    "Eşik fiyat (TL)": "Threshold price (TRY)",
    "Hata": "Error",
    "Okunamayanlar: {p0}": "Unreadable: {p0}",
    "Okunan": "Read",
    "Piyasa": "Market",
    "Semboller": "Symbols",
    "Semboller (virgülle)": "Symbols (comma-separated)",
    "Skor bir karşılaştırma bulgusudur, kâr garantisi değildir. "
    "**NO-GO** · CANLI İŞLEM KAPALI.":
        "Score is a comparison finding, not a profit guarantee. "
        "**NO-GO** · LIVE TRADING OFF.",
    "Tarama için düğmeye basın; her sembol tek tek gerçek veriyle okunur.":
        "Press the button to scan; each symbol is read with real data "
        "one by one.",
    "Taramadan alarm kur": "Set alert from scan",
    "{p0} alarm kuruldu. Eşik aşılınca panelde uyarı görünür; "
    "gerçek emir YOK (NO-GO).":
        "{p0} alert(s) created. When the threshold is crossed a warning "
        "appears in the panel; no real orders (NO-GO).",
    "İstenen": "Requested",
    "Tüm analiz sayfalarına tek yerden erişim. Salt okunur panel; "
    "gerçek emir gönderilmez, **NO-GO** korunur.":
        "Access all analysis pages from one place. Read-only panel; "
        "no real orders, **NO-GO** stays.",
    "VİOP": "VIOP",
    "Ara (kod veya sözleşme adı)": "Search (code or contract name)",
    "Borsa İstanbul türev piyasası sözleşmeleri. Veri İş Yatırım "
    "kaynaklı ve **~15 dakika gecikmelidir**. Salt okunur analizdir; "
    "gerçek emir gönderilmez, **NO-GO** korunur.":
        "Borsa İstanbul derivatives contracts. Data from İş Yatırım, "
        "**delayed ~15 minutes**. Read-only analysis; no real orders, "
        "**NO-GO** stays.",
    "En hacimli sözleşmeler": "Most traded contracts",
    "Hacim (kontrat)": "Volume (contracts)",
    "Kategori": "Category",
    "Sözleşme": "Contract",
    "Toplam hacim (kontrat)": "Total volume (contracts)",
    "Tümü": "All",
    "VİOP verisi alınamadı: {p0}": "Could not fetch VIOP data: {p0}",
    "VİOP verisi boş döndü; kaynak geçici olarak yanıt vermiyor olabilir.":
        "VIOP data came back empty; the source may be temporarily "
        "unavailable.",
    "VİOP · vadeli ve opsiyon": "VIOP · futures and options",
    "{p0} sözleşme listeleniyor.": "Listing {p0} contracts.",
    "Kanıt raporları": "Evidence reports",
    "Rapor": "Report",
    "BIST Isı Haritası": "BIST Heatmap",
    "BIST ısı haritası": "BIST heatmap",
    "Hisseler günlük değişime göre renklenir: yeşil yükseliş, kırmızı düşüş. "
    "Gerçek borsapy verisiyle taranır; salt okunur analizdir, **NO-GO**.":
        "Stocks are colored by daily change: green up, red down. "
        "Scanned with real borsapy data; read-only analysis, **NO-GO**.",
    "Isı haritasını yenile": "Refresh heatmap",
    "Hiç sembol okunamadı: {p0}": "No symbol could be read: {p0}",
    "20 gün %": "20-day %",
    "Yükselen": "Rising",
    "Düşen": "Falling",
    "Isı haritası bir bulgu tablosudur, alım-satım önerisi değildir. "
    "**NO-GO** · CANLI İŞLEM KAPALI.":
        "The heatmap is a findings table, not a buy/sell recommendation. "
        "**NO-GO** · LIVE TRADING OFF.",
    "Tarama süresi: {p0} sn": "Scan duration: {p0} s",
    "GRID kanıt özeti": "GRID evidence summary",
    "OOS pozitif": "OOS positive",
    "p=0,3 dolumda pozitif": "positive at p=0.3 fill",
    "Opsiyon zinciri özeti": "Options chain summary",
    "Kullanım fiyatı bilinen": "Known strike",
    "En hacimli dayanaklar": "Most traded underlyings",
    "XU100 listesini doldur": "Fill XU100 list",
    "XU100 listesi alınamadı.": "Could not fetch the XU100 list.",
    "En fazla 120 sembol taranır; liste kırpıldı.":
        "At most 120 symbols are scanned; the list was trimmed.",
    "Al-Sat": "Buy/Sell",
    "Bu sayfa kâğıt (kurgusal) al-sat yapar. Gerçek emir gönderilmez: BIST "
    "emirleri aracı kurum üzerinden gider; sistem yalnızca analiz ve emir "
    "fişi üretir. **NO-GO**":
        "This page does paper (simulated) trading. No real orders are sent: "
        "BIST orders go through a broker; the system only produces analysis "
        "and an order ticket. **NO-GO**",
    "Giriş gerekli: önce kullanıcı adı ve şifreyle giriş yapın.":
        "Login required: sign in with username and password first.",
    "Canlı fiyat alınamadı; fiyatı elle girin.":
        "Live price unavailable; enter the price manually.",
    "Canlı fiyat": "Live price",
    "Yön": "Side",
    "AL (kâğıt aç)": "BUY (open paper)",
    "SAT (kâğıt kapat)": "SELL (close paper)",
    "Miktar (lot)": "Quantity (lots)",
    "Fiyat (TL)": "Price (TRY)",
    "Stop (opsiyonel)": "Stop (optional)",
    "Hedef (opsiyonel)": "Target (optional)",
    "Gerekçe": "Reason",
    "kullanıcı kararı": "user decision",
    "Kapatılacak pozisyon yok.": "No position to close.",
    "Pozisyon": "Position",
    "Bu işlem KÂĞIT işlemdir: gerçek para hareket etmez ve gerçek emir "
    "gönderilmez. Gösterilen analiz yatırım tavsiyesi değildir. Gerçek "
    "işlem kararı ve sorumluluğu tamamen size aittir; gerçek emri aracı "
    "kurum uygulamanızdan elle iletirsiniz.":
        "This is a PAPER trade: no real money moves and no real order is "
        "sent. The analysis shown is not investment advice. The real "
        "trading decision and its consequences are entirely yours; you "
        "place the real order manually in your broker app.",
    "Riskleri anladım; sorumluluk bana aittir.":
        "I understand the risks; responsibility is mine.",
    "İşlemi onayla (kâğıt)": "Confirm trade (paper)",
    "İşlem yapıldı (kâğıt).": "Trade executed (paper).",
    "Pozisyon kapatılamadı.": "Could not close the position.",
    "Hata: {p0}": "Error: {p0}",
    "Gerçek emir fişi": "Real order ticket",
    "Bu bilgilerle aracı kurum uygulamasından emir verebilirsiniz. "
    "Sistem gerçek emir göndermez.":
        "You can place the order in your broker app with these details. "
        "The system does not send real orders.",
    "Al": "Buy",
    "Sat": "Sell",
    "Tahmini tutar (TL)": "Estimated amount (TRY)",
    "Açık kâğıt pozisyonlar": "Open paper positions",
    "Açık pozisyon yok.": "No open position.",
})


def sozluk(dil: str) -> dict[str, str]:
    """Bir dilin birleşik sözlüğü (yerleşik + locales dosyası)."""
    return {**_SOZLUK.get(dil, {}), **_ozel_sozluk(dil)}


def html(metin: str) -> str:
    """HTML/CSS isaretlemesini koruyarak yalnızca metin düğümlerini çevir."""
    import re as _re

    if not isinstance(metin, str):
        return metin
    parcalar = _re.split(r"(<[^>]*>)", metin)
    iceride = False
    out: list[str] = []
    for p in parcalar:
        if p.startswith("<"):
            low = p.lower()
            if low.startswith(("<style", "<script")):
                iceride = True
            elif low.startswith(("</style", "</script")):
                iceride = False
            out.append(p)
            continue
        if iceride or not p.strip():
            out.append(p)
            continue
        bas = p[:len(p) - len(p.lstrip())]
        son = p[len(p.rstrip()):]
        out.append(bas + cevir(p.strip()) + son)
    return "".join(out)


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


# ---- A.6: i18n bütünlük denetimi + kalıcı dil seçici ----------------------
def dogrula() -> dict[str, Any]:
    """Tüm dillerde eksik veya boş çeviri var mı? (tr referans)."""
    tr = sozluk(VARSAYILAN)
    eksik: dict[str, list[str]] = {}
    bos: dict[str, list[str]] = {}
    for d in DILLER:
        s = sozluk(d)
        if d != VARSAYILAN:
            eksik[d] = sorted(k for k in tr if k not in s)
        bos[d] = sorted(k for k, v in s.items() if not str(v).strip())
    temiz = not any(eksik.values()) and not any(bos.values())
    return {"ok": temiz, "eksik": eksik, "bos": bos, "diller": list(DILLER)}


def dil_secici(anahtar: str = "dil_secici") -> str:
    """Panelde kalıcı dil seçici (Streamlit). Seçim users/dil.json'a yazılır."""
    import streamlit as st

    secenekler = list(DILLER)
    mevcut = dil()
    secili = st.selectbox(
        m("dil.secim"), secenekler, index=secenekler.index(mevcut),
        format_func=lambda x: {"tr": "Türkçe", "en": "English",
                               "de": "Deutsch", "ar": "العربية"}.get(x, x),
        key=anahtar)
    if secili != mevcut:
        dil_ayarla(secili)
    return secili
