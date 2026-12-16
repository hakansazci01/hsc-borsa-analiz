"""1.1 — Yardım merkezi: Türkçe sorun giderme başlıkları + arama.
Sır sormaz; yalnız yerel belge ve adım metni döndürür."""
from __future__ import annotations

KONULAR = (
    {"baslik": "Bağlantı yok", "belge": "docs/MOBIL_KULLANIM_KILAVUZU.md",
     "adimlar": ["Bilgisayarın açık olduğunu kontrol edin.", "Backend'in 8010 portunda çalıştığını bakın.",
                 "Telefon ve bilgisayarın aynı Wi-Fi'de olduğunu doğrulayın.", "Güvenlik duvarında 8010 izinli mi bakın.",
                 "Adresi yeniden girip 'Yeniden dene'ye basın."],
     "etiketler": ["bağlantı", "wifi", "port", "8010"]},
    {"baslik": "Yedek başarısız", "belge": "docs/KULLANIM_KILAVUZU.md",
     "adimlar": ["Diskte yeterli boş yer var mı bakın.", "HSC_BACKUP_PAROLA ortam değişkeninin ayarlı olduğunu doğrulayın.",
                 "Yedek klasörünün yazılabilir olduğunu kontrol edin.", "`scripts/yedek_kopyala.py` ile ikinci kopyayı deneyin."],
     "etiketler": ["yedek", "backup", "parola"]},
    {"baslik": "2FA açıkken giriş", "belge": "docs/KULLANIM_KILAVUZU.md",
     "adimlar": ["Telefon saatinin doğru olduğunu kontrol edin.", "6 haneli kodu tekrar kullanmayın; yeni kod bekleyin.",
                 "Kod kabul edilmezse zaman sapmasını kontrol edin.", "Kurtarma kodunu bir kez kullanın, sonra yeni kod üretin."],
     "etiketler": ["2fa", "totp", "giriş", "kod"]},
    {"baslik": "Kasa çözülemedi", "belge": "docs/SECRET_ROTATION.md",
     "adimlar": ["Doğru kasa parolasını girdiğinizden emin olun.", "`keys/admin_master.key` dosyasının yerinde olduğunu bakın.",
                 "Parola değiştiyse `scripts/parola_degistir.py` çıktısındaki `.eski` yedeğiyle geri dönün.",
                 "Kasa dosyasının bozulmadığını backup manifestinden kontrol edin."],
     "etiketler": ["kasa", "vault", "şifre", "parola"]},
    {"baslik": "Defter doğrulanamadı", "belge": "docs/P0_23_PAPER_MOTORU.md",
     "adimlar": ["`users/olasilik_motor_ledger.jsonl` dosyasının varlığını kontrol edin.",
                 "Son satırın yarım kalmadığını bakın.", "Hash zincirinin ilk satırdan başladığını doğrulayın.",
                 "Yedekten `users/backups/` içindeki temiz kopyayı geri yükleyin."],
     "etiketler": ["defter", "ledger", "hash", "doğrulama"]},
    {"baslik": "Panel açılmıyor", "belge": "docs/KULLANIM_KILAVUZU.md",
     "adimlar": ["`launch_all.py` çalıştırın.", "`users/autostart.log` son satırına bakın.",
                 "8501 portunun dinlendiğini kontrol edin.", "Gerekirse `streamlit run streamlit_app.py` ile elle başlatın."],
     "etiketler": ["panel", "streamlit", "8501", "açılmıyor"]},
    {"baslik": "Veri çekilemedi", "belge": "docs/BAGLANTI_HATA_ANALIZI.md",
     "adimlar": ["İnternet bağlantısını kontrol edin.", "Borsa sitesinin erişilebilir olduğunu bakın.",
                 "Hız sınırı (429) varsa birkaç dakika bekleyin.", "Alternatif veri kaynağını deneyin."],
     "etiketler": ["veri", "fiyat", "borsa", "429"]},
)


def ara(sorgu: str = "") -> list[dict]:
    q = str(sorgu or "").strip().lower()
    if not q:
        return [dict(k) for k in KONULAR]
    out = []
    for k in KONULAR:
        metin = (k["baslik"] + " " + " ".join(k["adimlar"]) + " " + " ".join(k["etiketler"])).lower()
        if q in metin:
            out.append(dict(k))
    return out


def konu_sayisi() -> int:
    return len(KONULAR)
