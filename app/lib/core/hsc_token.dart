// Oturum token'ının süreç içi tek kaynağı (HTTP + WS katmanları okur).
//
// Token dosyada MobileAuthStore ile saklanır; bu sınıf yalnızca çalışma anında
// taşır. Giriş/çıkışta main.dart günceller.
class HscToken {
  HscToken._();

  static String? value;

  static bool get varMi => (value ?? '').isNotEmpty;
}
