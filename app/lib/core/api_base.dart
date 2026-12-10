// API taban adresi (tek kaynak).
//
// `host` çoğu yerde "ip:port" biçimindedir (HostConfig'ten). Eski kod her
// çağrıda bir de :8010 eklediği için URL "http://ip:8010:8010/..." oluyor ve
// tüm mobil API çağrıları başarısız oluyordu. HostConfig.parse tek doğru
// yorumu yapar: şema temizlenir, port varsa korunur, yoksa 8010 eklenir.
import 'host_config.dart';

String apiBase(String host) => HostConfig.parse(host).baseUrl;
