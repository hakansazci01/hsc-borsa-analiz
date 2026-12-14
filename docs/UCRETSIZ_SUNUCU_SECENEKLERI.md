# ÜCRETSİZ SUNUCU SEÇENEKLERİ (Araştırma: 13.12.2026)

> Kaynaklar doğrudan resmi dokümanlardan okundu: Oracle OCI Free Tier,
> Google Cloud Free Tier, Fly.io Pricing, Koyeb Pricing.
> Emir kapısı NO-GO; barındırma bunu değiştirmez.

## Karşılaştırma

| Sağlayıcı | Ücretsiz olan | Sınırlar / dikkat | Bizim için |
|---|---|---|---|
| **Oracle Cloud Always Free** | Ampere ARM: 4 OCPU / 24 GB RAM (deneme sonrası 2/12), 2 AMD mikro VM, 200 GB disk, 10 TB/ay çıkış | Kayıtta telefon + kart doğrulaması (ücret çekilmez); bölge kapasitesi bazen dolu ("out of capacity") | ⭐ **En uygun**: Streamlit + backend + motor rahat sığar |
| **Google Cloud Free Tier** | 1 adet `e2-micro` VM (1 GB RAM, paylaşımlı vCPU), 30 GB disk — yalnız ABD bölgeleri (us-west1/us-central1/us-east1); 90 gün 300$ deneme kredisi | 1 GB RAM: iki servis için sıkı; kalıcı ücretsiz ama süresiz | 🥈 **Yedek**: hafif kurulum için yeterli |
| **Fly.io Free plan** | Karta bağlayınca ayda **5$ kullanım kredisi**, 3 makineye kadar | En ucuz sürekli makine 2.19$/ay (256 MB); 1 GB makine ~6.7$/ay → kredi yetmez | 🥉 Küçük/tek servis için |
| **Koyeb** | Kalıcı ücretsiz compute planı yok (Pro 29$/ay; Postgres 5 saat ücretsiz) | — | ❌ Uygun değil |
| **AWS / Azure** | 12 ay deneme (küçük VM) + kısa süreli krediler | Süre sonunda ücretli | ⏳ Geçici |

## Öneri
1. **Oracle Always Free** (birincil) — kapasite bulunursa en güçlüsü.
2. **Google Cloud e2-micro** (yedek) — Oracle kapasite vermezse hemen buraya geç.
3. Fly.io yalnızca çok hafif bir tek servis gerekirse.

## Senin yapman gerekenler (sağlayıcıya göre)

### Oracle (önerilen)
1. https://signup.cloud.oracle.com → hesap (e-posta, telefon, kart doğrulaması).
2. **Home region**: Frankfurt (TR'ye en yakın).
3. Compute → Create Instance → **Ubuntu 24.04 ARM**, Ampere A1, **SSH public key** yükle.
4. Güvenlik listesi: 22 portu yalnız kendi IP'ne.
5. Bana ver: instance **IP** + **özel SSH anahtarının yolu** (şifre değil).

### Google Cloud (yedek)
1. https://console.cloud.google.com/freetrial → hesap (kart doğrulaması, 1$ geçici tutar).
2. Compute Engine → Create VM → **e2-micro**, bölge `us-central1` (ücretsiz olan yerlerden biri), Ubuntu 24.04, SSH anahtarı ekle.
3. 30 GB standart disk sınırını aşma.
4. Bana ver: IP + SSH anahtar yolu.

## Benim yapacağım otonom işler (SSH verildikten sonra)
- `scripts/oracle_kurulum.sh` (Ubuntu ARM/x86 uyumlu) ile Python ortamı, servis, nginx kurulumu.
- `launch_all.py` systemd servisi, sağlık kontrolü, log izleme.
- Cloudflare Quick Tunnel veya nginx + Let's Encrypt ile ücretsiz HTTPS.
- APK/panel erişim adreslerinin yapılandırılması.

## Not
Hesap oluşturma ve giriş adımları kimlik doğrulaması gerektirdiği için senin tarafında kalır;
ben şifreyle konsola girmem. SSH erişimi verdiğinde kurulumun tamamını otonom yaparım.

## 13.12.2026 ek araştırma (resmi dokümanlar)
- **Hugging Face Spaces**: Gradio/Docker Space oluşturmak artık ücretli plan (PRO) gerektiriyor;
  yalnızca statik Space ücretsiz. → Panelimiz için uygun değil.
- **PythonAnywhere ücretsiz (Beginner)**: 1 web uygulaması, 1 web worker, 2 konsol, SSH yok,
  zamanlanmış/sürekli görev yok, dış internet beyaz liste, 512 MB disk, günde 100 CPU-sn.
  → 7/24 motor için uygun değil.
- **Kalan ücretsiz seçenekler**: Cloudflare Tunnel (hesapsız, kullanılıyor),
  GitHub Releases/Pages (kullanılıyor), Railway (kart istemez, 5$/ay), Fly.io (kartla 5$/ay kredi).
- Hazır araç: `scripts/tunel_baslat.ps1` iki tüneli başlatır ve adresleri `users/tunel_urls.txt`'e yazar.

## 13.12.2026 7/24 barındırma karşılaştırması (güncel fiyat sayfalarından)
| Seçenek | Ücret | 7/24 mü? | RAM | Kalıcı disk | Not |
|---|---|---|---|---|---|
| **Railway Free** | 0$ ($5/ay kredi) | ⚠️ servis 5-10 dk trafiksiz uyur; motor sürekli istek atarsa uyanık kalır | 0,5 GB/servis | 0,5 GB | Kart istemez; RAM dar |
| **Railway Hobby** | 5$/ay (5$ kullanım dahil) | ✅ always-on | 48 GB'a kadar | 5 GB | Basit dağıtım |
| **Fly.io** | Kartla 5$/ay kredi | ✅ | 256 MB–1 GB | Bölüm başına 0,15$/GB | 512 MB makine ~3,69$/ay |
| **Hetzner Cloud** | ~€5,49–5,99/ay | ✅ | 2–4 GB | 40 GB+ | Tam VM; en stabil/hesaplı |
| **GCP e2-micro** | 0$ (Always Free) | ✅ | 1 GB | 30 GB | Billing doğrulaması tamamlanınca |
| **Oracle Always Free** | 0$ | ✅ | 12–24 GB ARM | 200 GB | Hesap vermiyor |
| **Azure Free (12 ay)** | 0$ (12 ay) | ✅ | 750 saat B1s/B2pts v2 (1 GB) | 64 GB | Kart + telefon; TR destekleniyor; sonra ücretli |
| **AWS Free (6 ay)** | 0$ (100$+100$ kredi) | ✅ | t3/t4 küçük VM | 30 GB | 6 ay sonra hesap kapanır; kalıcı değil |
| **Hugging Face Spaces** | Gradio/Docker artık ücretli | ❌ | — | Kalıcı değil | Yalnızca statik ücretsiz |
| **PythonAnywhere Free** | 0$ | ❌ | 1 web uygulaması | 512 MB | SSH/sürekli görev yok, dış internet kısıtlı |
| **Koyeb** | Kalıcı ücretsiz compute yok | ❌ | — | — | Pro 29$/ay |

**Sıralama (bizim ~700 MB RAM + kalıcı disk + 7/24 ihtiyacımız için):**
1. **Oracle Always Free** (en güçlü, hesap sorunu çözülürse)
2. **GCP e2-micro** (süresiz, 1 GB; swap ile)
3. **Azure B1s** (12 ay ücretsiz, sonra ücretli)
4. **AWS Free** (6 ay kredi)
5. **Fly.io** (~1,7$/ay etkin, 1 GB)
6. **Railway Free** (kart yok ama 0,5 GB → yalnız hafif servis)
7. **Hetzner** (~€6/ay, en stabil)

## Blomp (ücretsiz nesne depolama) — 40 GB ücretsiz
- Kullanım: **şifreli yedeklerin uzak kopyası**, denetim arşivi, APK/AAB sürüm arşivi. Sunucu DEĞİL.
- S3 ayarları (resmi doküman): endpoint `https://storage.blomp.com` · bölge `us-east-1` ·
  path-style · imza V4 · kova adı = Blomp e-postası (@ → `-at-`).
- Hazır araçlar: `scripts/blomp_yedek.ps1` (şifreli `users/backups` klasörünü yükler),
  `scripts/blomp_s3.example.json` (ayar şablonu).
- Kurulum: panel → S3 keys sayfasından anahtar oluştur → `users/blomp_s3.json` dosyasına yaz
  (repoya girmez) → `powershell -File scripts\blomp_yedek.ps1`.

> Güvenlik: Blomp'a yalnızca **şifreli** yedekler yüklenir. Keystore yedeği düz dosya olduğu
> için buluta konulmaz; USB/başka cihazda tutulur.



**Öneri:**
- **Kart istemeyen ücretsiz deneme:** Railway Free (0,5 GB ile hafif servis).
- **En stabil ve ucuz sürekli çalışma:** Hetzner Cloud (~€6/ay, tam VM) → SSH verilirse kurulum betiği hazır.
- **Zaten açtığın GCP:** billing doğrulanınca e2-micro ücretsiz.

