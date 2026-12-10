package com.example.hsc_borsa_analiz

import android.content.Intent
import android.net.Uri
import android.util.Log
import com.hakan.hscborsa.HSCWidgetProvider
import io.flutter.embedding.android.FlutterFragmentActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

// local_auth (parmak izi) FragmentActivity ister; FlutterActivity ile
// "no_fragment_activity" hatası veriyordu (ölçüldü 2026-12-10).
class MainActivity : FlutterFragmentActivity() {
    private val channel = "com.example.hsc_borsa_analiz/sms"
    private val widgetChannel = "com.example.hsc_borsa_analiz/widget"

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, channel)
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "openSms" -> {
                        val uri = call.argument<String>("uri")
                        if (uri == null || !uri.startsWith("sms:")) {
                            result.error("gecersiz_uri", "SMS URI gerekli", null)
                            return@setMethodCallHandler
                        }
                        try {
                            val intent = Intent(Intent.ACTION_SENDTO, Uri.parse(uri))
                            intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
                            startActivity(intent)
                            result.success(true)
                        } catch (e: Exception) {
                            result.error("aciklamadi", e.message, null)
                        }
                    }
                    else -> result.notImplemented()
                }
            }
        // Ana ekran widget'ini gerçek verilerle besle (salt görüntü, emir YOK).
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, widgetChannel)
            .setMethodCallHandler { call, result ->
                if (call.method != "update") {
                    result.notImplemented()
                    return@setMethodCallHandler
                }
                val net = call.argument<String>("net_total") ?: "₺0.00"
                val durum = call.argument<String>("connection_status") ?: "DISCONNECTED"
                try {
                    HSCWidgetProvider.updateWidgetData(applicationContext, net, durum)
                    Log.d("HSC_WIDGET", "update net=$net durum=$durum")
                    result.success(true)
                } catch (e: Exception) {
                    result.error("widget_hata", e.message, null)
                }
            }
    }
}
