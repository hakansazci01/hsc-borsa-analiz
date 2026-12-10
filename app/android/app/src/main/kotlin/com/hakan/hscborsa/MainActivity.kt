package com.hakan.hscborsa

import android.content.Intent
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Telephony
import android.telephony.SmsManager
import android.util.Log
import androidx.annotation.NonNull
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel
import io.flutter.plugins.GeneratedPluginRegistrant

class MainActivity: FlutterActivity() {
    private val CHANNEL = "com.example.hsc_borsa_analiz/sms"
    private val TAG = "HSC_SMS_Handler"

    override fun configureFlutterEngine(@NonNull flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        GeneratedPluginRegistrant.registerWith(flutterEngine)

        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, CHANNEL).setMethodCallHandler { call, result ->
            when (call.method) {
                "openSms" -> {
                    val uriString = call.argument<String>("uri") ?: ""
                    openSmsApp(uriString, result)
                }
                else -> result.notImplemented()
            }
        }
    }

    private fun openSmsApp(uriString: String, result: MethodChannel.Result) {
        try {
            val uri = Uri.parse(uriString)
            val phoneNumber = uri.getSchemeSpecificPart()
            val body = uri.getQueryParameter("body") ?: ""

            if (phoneNumber.isEmpty()) {
                result.success(false)
                return
            }

            val intent = Intent(Intent.ACTION_SENDTO).apply {
                data = Uri.parse("smsto:$phoneNumber")
                putExtra("sms_body", body)
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }

            // Check if there's an SMS app available
            if (intent.resolveActivity(packageManager) != null) {
                startActivity(intent)
                result.success(true)
            } else {
                // Fallback: use SmsManager directly (requires SEND_SMS permission)
                if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
                    val smsManager = SmsManager.getDefault()
                    smsManager.sendTextMessage(phoneNumber, null, body, null, null)
                    result.success(true)
                } else {
                    result.success(false)
                }
            }
        } catch (e: Exception) {
            Log.e(TAG, "Failed to open SMS: ${e.message}")
            result.success(false)
        }
    }
}