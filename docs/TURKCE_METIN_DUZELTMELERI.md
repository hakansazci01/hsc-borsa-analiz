# Türkçe metin düzeltmeleri (1.4)

Kullanıcıya görünen kalan İngilizce hata metinleri Türkçeleştirildi. Davranış değişmedi
(aynı HTTP kodu, aynı `ok: False`, aynı dönüş tipi).

| Dosya:satır (önce) | Önce | Sonra |
|---|---|---|
| `backend/app/main.py:665` | `Version not found` | `Sürüm bulunamadı` |
| `backend/app/main.py:2259` | `Invalid credentials` | `Kimlik bilgileri geçersiz` |
| `backend/app/services/experiment.py:116` | `Experiment not found` | `Deney bulunamadı` |
| `backend/app/services/experiment.py:119` | `Experiment not in planned state` | `Deney planlanmış durumda değil` |

Not: `backend/app/ws/manager.py` ve `logger.*` satırları geliştirici log metinleridir; kullanıcıya
gösterilmez. `ui/i18n.py` İngilizce sözlüğü çeviri kaynağıdır (dil=tr iken Türkçe döner).
