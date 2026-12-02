package com.example.hsc_borsa_analiz

import android.content.Intent
import android.net.Uri
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private val channel = "com.example.hsc_borsa_analiz/sms"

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
    }
}
