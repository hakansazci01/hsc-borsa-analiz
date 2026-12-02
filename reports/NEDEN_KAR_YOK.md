# GRID NEDEN KÂR ETMİYOR? — Meta 9. parti GÖREV3

**Sadece masraf sonrası NET geçerlidir. Brüt kâr yazılmaz.**

| Ölçüm | Değer |
|---|---|
| En iyi NET (Döngü2 T1) | **-%0,071** |
| Aynı dönem HODL (BTC) | **-%18,162** |
| Döngü maliyeti | **%0,6** (komisyon+yay+kayma) |
| İşlem | 12 (T1), 30–59 (diğer turlar) |
| DSR | 0,326 (eşik 0,95) |

## Nedenler
1. Maliyet %0,6; grid aralığı %1,5 → teorik marj %0,9. Ama gerçek dolumda
   kayma ve ters seçim var; marj eriyor.
2. HODL -%18,16 olsa bile strateji net -%0,071 → **mutlak kâr yok**. Aynı dönemde
   nakit %0 ile kıyaslandığında da üstün değil.
3. Walk-forward OOS yalnızca 3 işlem, DSR 0,326 → kanıt eşiğinin altında.
4. 5/5 RED: Hiçbir tek değişiklik (ATR filtresi, dinamik aralık, stop-loss,
   seans, TP) net > 0 ve DSR ≥ 0,5 birlikte sağlamadı.

## Karar
**NO-GO.** Canlı işlem kapalı, açılmayacak. Sistem kâr uydurmak yerine NO-GO diyor.

_(Kaynak: ui/meta_tasks_batch9.py::NO_PROFIT)_
