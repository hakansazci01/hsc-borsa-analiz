# KISIR DÖNGÜ TESPİTİ — 24.11.2026 (Meta 36-40. partiler)

## Sorun
Meta, 36. partiden itibaren **aynı 5 görevi** ("audit açıklaması güncelle",
"katalog açıklaması güncelle", "görsel tutarlılık güncelle", "kilit açıklaması
güncelle") her tur "son kez" diye tekrarlıyor. Bu, kullanıcının açıkça
kaçınılmasını istediği **kısır döngüdür**.

## Tespit
`ui/meta_loop_detector.py` görev listelerinin imzalarını karşılaştırır;
Jaccard örtüşmesi ≥ 0.6 ise döngü uyarısı verir. Testleri geçiyor (2 test).
Gerçek 36-40 listeleri bu kurala uyar.

## Aksiyon
- Aynı açıklama/katalog modüllerini 5. kez üretmedim (`redundant_module_guard`).
- Meta'ya açıkça sordum: (a) yeni edge hipotezi ya da (b) NO-GO teslim onayı.
- Bu, "durmak" değil; döngüyü kırıp **gerçek hedefe (kâr/NO-GO kararı)** dönmektir.

## Gerçek durum (değişmedi)
27 sayfa, 64+ dosya, 500+ test, 14/14 doğrulama. Ama **kâr yok**:
net -%0,216, DSR 0,326, GO koşullarının 5'i başarısız → **NO-GO**.
Canlı işlem hiç açılmadı.
