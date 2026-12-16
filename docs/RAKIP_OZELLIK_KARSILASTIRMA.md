# Rakip Özellik Karşılaştırması (Araştırma Raporu)

Tarih: 2026-12-15 · Kaynaklar: TradingView özellik sayfası, Midas ana sayfası
(borsağımsız inceleme; her özellik bizde var mı diye panelin 49 sayfasıyla karşılaştırıldı)

## Bizde ZATEN olan rakip özellikleri
| Özellik | Rakip | Bizde |
|---|---|---|
| Fiyat uyarıları / alarm | TradingView, Midas | ✅ uyarı zamanlayıcı |
| Tarayıcı (screener) | TradingView | ✅ Kapsamlı Tarama |
| Ekonomik takvim | TradingView | ✅ ekonomik takvim |
| Geri test / strateji testi | TradingView | ✅ walk-forward + paper raporu |
| Çoklu zaman dilimi analizi | TradingView | ✅ 9 zaman dilimi |
| Fikir/sinyal paylaşımı | TradingView ideas | ✅ sinyal pazarı (yayın/abone/takip) |
| Kâğıt işlem (paper trading) | TradingView | ✅ çekirdek tasarım |
| Isı haritası benzeri görünüm | TradingView | ✅ Dünya Borsaları |
| Grafikler | TradingView | ✅ çoklu grafik |

## Bizde OLMAYAN / zayıf olan özellikler (öncelik sırasıyla)
1. **Grafik üzerinde çizim araçları** (trend çizgisi, fibonacci, yatay seviye)
   - Etki: yüksek · Efor: orta · Not: chart kütüphanesi seçimine bağlı.
2. **Bar Replay** (geçmişi oynatma)
   - Etki: yüksek · Efor: orta · Not: mevcut mum verisiyle bir oynatıcı yapılabilir.
3. **VİOP / opsiyon / varant görünümü**
   - Etki: yüksek (Türkiye piyasası) · Efor: yüksek · Not: borsapy veri kapsamına bağlı.
4. **Kripto ve Avrupa borsaları tek uygulamada** (Midas'ta var)
   - Etki: orta · Efor: düşük · Not: global_markets genişletilebilir.
3. **Fiyat seviyesi çizimleri ve alarmları bunlara bağlama**
   - Etki: orta · Efor: düşük.
6. **Masaüstü terminal (Atlas benzeri)**
   - Etki: orta · Efor: yüksek · Not: Windows exe zaten var (dist_windows).

## Yasal fark (bilinçli)
- Midas/TradingView aracı kurum entegrasyonuyla GERÇEK emir gönderir.
- Bizde merkezi emir kapısı NO-GO'dur: kanıt eşikleri ve insan arm anahtarı
  olmadan gerçek para emri açılmaz (PROJE_ANAYASASI). Bu bir eksik değil,
  güvenlik tasarımıdır.

## Sonraki adımlar için öneri
1. Bar Replay oynatıcısı (mevcut mum verisiyle, düşük risk)
2. Çizim araçları (chart kütüphanesiyle)
3. VİOP/opsiyon sayfası (veri kaynağı araştırması gerekli)
