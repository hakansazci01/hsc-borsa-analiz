# Yol güvenliği denetimi (2.1)

- Ortak doğrulama: `ui/yol_guvenligi.py::guvenli_yol(kok, ad, izinli_uzantilar)`.
  Reddeder: boş ad, `..`, mutlak yol, sürücü harfi (`C:`), `/` ve `\` ayırıcı, null bayt,
  izinli uzantı dışı, `resolve()` sonrası kök dışına çıkış. Test: `tests/test_yol_guvenligi.py` 5 passed.
- Tarama: panel/yardımcı modüllerde kullanıcı girdisinden dosya yolu üreten yüzeyler
  (cursor dosya yükleme adları, rapor/indirme adları) sabit adlarla sınırlıdır; serbest
  yol alan API ucu yoktur. Yeni dosya adı alan kodlar bu fonksiyonu kullanmalıdır.
- Açık not: mevcut Streamlit `download_button` çağrıları sabit dosya adı kullanır; bu turda
  çağrı yerleri değiştirilmedi (davranış riski almamak için), yeni kodlar ortak fonksiyona bağlanmalı.
