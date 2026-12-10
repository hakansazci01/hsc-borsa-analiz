// HSC Borsa Analiz - Biometric Authentication
// Fingerprint/Face ID integration for quick login
import 'package:local_auth/local_auth.dart';
import 'package:shared_preferences/shared_preferences.dart';

class BiometricAuthService {
  static final BiometricAuthService _instance =
      BiometricAuthService._internal();
  factory BiometricAuthService() => _instance;
  BiometricAuthService._internal();

  final LocalAuthentication _localAuth = LocalAuthentication();
  static const String _biometricEnabledKey = 'biometric_enabled';
  static const String _biometricUsernameKey = 'biometric_username';

  bool _isAvailable = false;
  List<BiometricType> _availableBiometrics = [];

  Future<void> initialize() async {
    try {
      _isAvailable = await _localAuth.canCheckBiometrics;
      if (_isAvailable) {
        _availableBiometrics = await _localAuth.getAvailableBiometrics();
      }
    } catch (_) {
      // Biyometri opsiyonel: hata olursa yok sayilir, acilis engellenmez.
      _isAvailable = false;
      _availableBiometrics = [];
    }
  }

  bool get isAvailable => _isAvailable;
  List<BiometricType> get availableBiometrics => _availableBiometrics;

  String get biometricTypeName {
    if (_availableBiometrics.contains(BiometricType.face)) return 'Face ID';
    if (_availableBiometrics.contains(BiometricType.fingerprint)) {
      return 'Parmak İzi';
    }
    if (_availableBiometrics.contains(BiometricType.strong)) {
      return 'Güçlü Biyometrik';
    }
    if (_availableBiometrics.contains(BiometricType.weak)) {
      return 'Zayıf Biyometrik';
    }
    return 'Biyometrik';
  }

  Future<bool> enableBiometric(String username) async {
    if (!_isAvailable) return false;

    final authenticated = await _localAuth.authenticate(
      localizedReason: 'Biyometrik giriş için kimliğinizi doğrulayın',
      options: const AuthenticationOptions(
        biometricOnly: true,
        stickyAuth: true,
        useErrorDialogs: true,
      ),
    );

    if (authenticated) {
      final prefs = await SharedPreferences.getInstance();
      await prefs.setBool(_biometricEnabledKey, true);
      await prefs.setString(_biometricUsernameKey, username);
      return true;
    }
    return false;
  }

  Future<void> disableBiometric() async {
    final prefs = await SharedPreferences.getInstance();
    await prefs.setBool(_biometricEnabledKey, false);
    await prefs.remove(_biometricUsernameKey);
  }

  Future<bool> isBiometricEnabled() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getBool(_biometricEnabledKey) ?? false;
  }

  Future<String?> getBiometricUsername() async {
    final prefs = await SharedPreferences.getInstance();
    return prefs.getString(_biometricUsernameKey);
  }

  Future<bool> authenticateWithBiometric(
      {String reason = 'Giriş için kimliğinizi doğrulayın'}) async {
    if (!_isAvailable) return false;

    try {
      final authenticated = await _localAuth.authenticate(
        localizedReason: reason,
        options: const AuthenticationOptions(
          biometricOnly: true,
          stickyAuth: true,
          useErrorDialogs: true,
        ),
      );
      return authenticated;
    } catch (e) {
      return false;
    }
  }

  Future<Map<String, dynamic>> getBiometricInfo() async {
    return {
      'available': _isAvailable,
      'types': _availableBiometrics.map((e) => e.name).toList(),
      'typeName': biometricTypeName,
      'enabled': await isBiometricEnabled(),
      'username': await getBiometricUsername(),
    };
  }
}
