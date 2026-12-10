package com.hakan.hscborsa

import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.media.RingtoneManager
import android.net.Uri
import android.os.Build
import android.util.Log
import androidx.core.app.NotificationCompat
import com.example.hsc_borsa_analiz.R
import com.google.firebase.messaging.FirebaseMessagingService
import com.google.firebase.messaging.RemoteMessage
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.embedding.engine.dart.DartExecutor
import io.flutter.plugin.common.MethodChannel
import java.util.HashMap

class FCMService : FirebaseMessagingService() {
    private val TAG = "HSC_FCM"
    private val CHANNEL_ID = "hsc_notifications"

    override fun onNewToken(token: String) {
        super.onNewToken(token)
        Log.d(TAG, "FCM Token: $token")
        // Send token to Flutter via MethodChannel
        sendTokenToFlutter(token)
    }

    override fun onMessageReceived(remoteMessage: RemoteMessage) {
        super.onMessageReceived(remoteMessage)
        Log.d(TAG, "FCM Message: ${remoteMessage.data}")

        val title = remoteMessage.notification?.title ?: "HSC Borsa"
        val body = remoteMessage.notification?.body ?: "Yeni bildirim"
        val data = remoteMessage.data

        // Handle different message types
        val messageType = data["type"] ?: "general"
        when (messageType) {
            "price_alert" -> showPriceAlertNotification(title, body, data)
            "connection_lost" -> showConnectionLostNotification(title, body)
            "decision_made" -> showDecisionNotification(title, body, data)
            "risk_alert" -> showRiskAlertNotification(title, body, data)
            else -> showGeneralNotification(title, body, data)
        }
    }

    private fun sendTokenToFlutter(token: String) {
        try {
            val flutterEngine = FlutterEngine(this)
            flutterEngine.dartExecutor.executeDartEntrypoint(
                DartExecutor.DartEntrypoint.createDefault()
            )
            val channel = MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "com.example.hsc_borsa_analiz/fcm")
            channel.invokeMethod("onTokenRefresh", token)
        } catch (e: Exception) {
            Log.e(TAG, "Failed to send token to Flutter: ${e.message}")
        }
    }

    private fun createNotificationChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "HSC Borsa Bildirimleri",
                NotificationManager.IMPORTANCE_HIGH
            ).apply {
                description = "Fiyat alarmları, bağlantı durumu ve risk uyarıları"
                enableVibration(true)
                vibrationPattern = longArrayOf(0, 250, 250, 250)
            }
            val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
            manager.createNotificationChannel(channel)
        }
    }

    private fun showGeneralNotification(title: String, body: String, data: Map<String, String>) {
        createNotificationChannel()
        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
            putExtra("notification_data", HashMap(data))
        }
        val pendingIntent = PendingIntent.getActivity(
            this, 0, intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        val notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_notification)
            .setContentTitle(title)
            .setContentText(body)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION))
            .build()

        val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        manager.notify(System.currentTimeMillis().toInt(), notification)
    }

    private fun showPriceAlertNotification(title: String, body: String, data: Map<String, String>) {
        createNotificationChannel()
        val symbol = data["symbol"] ?: ""
        val price = data["price"] ?: ""
        val change = data["change_pct"] ?: ""

        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
            putExtra("notification_data", HashMap(data))
            putExtra("target_page", "alerts")
        }
        val pendingIntent = PendingIntent.getActivity(
            this, 0, intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        val notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_price_alert)
            .setContentTitle("📈 $symbol Fiyat Alarmı")
            .setContentText("$price ($change%)")
            .setStyle(NotificationCompat.BigTextStyle().bigText("$title\n$body\n\nFiyat: $price\nDeğişim: $change%"))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .setVibrate(longArrayOf(0, 500, 200, 500))
            .setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION))
            .build()

        val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        manager.notify("price_alert".hashCode(), notification)
    }

    private fun showConnectionLostNotification(title: String, body: String) {
        createNotificationChannel()
        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
            putExtra("target_page", "connection")
        }
        val pendingIntent = PendingIntent.getActivity(
            this, 0, intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        val notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_connection_lost)
            .setContentTitle("🔴 Bağlantı Koptu")
            .setContentText("Windows backend ile bağlantı kesildi")
            .setStyle(NotificationCompat.BigTextStyle().bigText("HSC Borsa Analiz backend bağlantısı kesildi.\nLütfen Wi-Fi ve PC durumunu kontrol edin."))
            .setPriority(NotificationCompat.PRIORITY_MAX)
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .setVibrate(longArrayOf(0, 1000, 500, 1000))
            .setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM))
            .build()

        val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        manager.notify("connection_lost".hashCode(), notification)
    }

    private fun showDecisionNotification(title: String, body: String, data: Map<String, String>) {
        createNotificationChannel()
        val symbol = data["symbol"] ?: ""
        val action = data["action"] ?: ""
        val net = data["net"] ?: ""

        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
            putExtra("notification_data", HashMap(data))
            putExtra("target_page", "decisions")
        }
        val pendingIntent = PendingIntent.getActivity(
            this, 0, intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        val iconRes = when (action) {
            "BUY" -> R.drawable.ic_buy_signal
            "SELL" -> R.drawable.ic_sell_signal
            else -> R.drawable.ic_decision
        }

        val notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(iconRes)
            .setContentTitle("🎯 Yeni Karar: $symbol")
            .setContentText("$action - NET: ₺$net")
            .setStyle(NotificationCompat.BigTextStyle().bigText("$title\n$body\n\nSembol: $symbol\nEylem: $action\nNET: ₺$net"))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .setVibrate(longArrayOf(0, 300, 100, 300))
            .setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION))
            .build()

        val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        manager.notify("decision_$symbol".hashCode(), notification)
    }

    private fun showRiskAlertNotification(title: String, body: String, data: Map<String, String>) {
        createNotificationChannel()
        val riskType = data["risk_type"] ?: ""
        val value = data["value"] ?: ""
        val limit = data["limit"] ?: ""

        val intent = Intent(this, MainActivity::class.java).apply {
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_CLEAR_TASK
            putExtra("notification_data", HashMap(data))
            putExtra("target_page", "risk")
        }
        val pendingIntent = PendingIntent.getActivity(
            this, 0, intent, PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )

        val notification = NotificationCompat.Builder(this, CHANNEL_ID)
            .setSmallIcon(R.drawable.ic_risk_alert)
            .setContentTitle("⚠️ Risk Uyarısı: $riskType")
            .setContentText("Değer: $value / Limit: $limit")
            .setStyle(NotificationCompat.BigTextStyle().bigText("$title\n$body\n\nTip: $riskType\nMevcut: $value\nLimit: $limit"))
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .setContentIntent(pendingIntent)
            .setAutoCancel(true)
            .setVibrate(longArrayOf(0, 500, 200, 500, 200, 500))
            .setSound(RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM))
            .setColor(android.graphics.Color.RED)
            .build()

        val manager = getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        manager.notify("risk_$riskType".hashCode(), notification)
    }
}