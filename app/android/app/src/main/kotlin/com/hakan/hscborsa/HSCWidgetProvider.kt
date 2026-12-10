package com.hakan.hscborsa

import android.app.PendingIntent
import android.appwidget.AppWidgetManager
import android.appwidget.AppWidgetProvider
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.widget.RemoteViews
import androidx.core.content.ContextCompat
import com.example.hsc_borsa_analiz.R
import com.hakan.hscborsa.MainActivity

class HSCWidgetProvider : AppWidgetProvider() {

    override fun onUpdate(
        context: Context,
        appWidgetManager: AppWidgetManager,
        appWidgetIds: IntArray
    ) {
        for (appWidgetId in appWidgetIds) {
            updateWidget(context, appWidgetManager, appWidgetId)
        }
    }

    private fun updateWidget(context: Context, appWidgetManager: AppWidgetManager, appWidgetId: Int) {
        val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
        val netTotal = prefs.getString(KEY_NET_TOTAL, "₺0.00") ?: "₺0.00"
        val connectionStatus = prefs.getString(KEY_CONNECTION_STATUS, "DISCONNECTED") ?: "DISCONNECTED"
        val lastUpdate = prefs.getLong(KEY_LAST_UPDATE, 0)
        val positionsJson = prefs.getString(KEY_POSITIONS, "[]") ?: "[]"

        val views = RemoteViews(context.packageName, R.layout.hsc_widget)

        // Update NET total
        views.setTextViewText(R.id.widget_net_total, netTotal)

        // Update connection status
        views.setTextViewText(R.id.widget_connection_status, connectionStatus)
        val statusColor = when (connectionStatus) {
            "CONNECTED" -> ContextCompat.getColor(context, R.color.widget_connected)
            "CONNECTING" -> ContextCompat.getColor(context, R.color.widget_connecting)
            else -> ContextCompat.getColor(context, R.color.widget_disconnected)
        }
        views.setTextColor(R.id.widget_connection_status, statusColor)

        // Update last update time
        val timeText = if (lastUpdate > 0) {
            android.text.format.DateFormat.format("HH:mm", lastUpdate).toString()
        } else {
            "—"
        }
        views.setTextViewText(R.id.widget_last_update, timeText)

        // Set click intents
        val mainIntent = Intent(context, MainActivity::class.java).apply {
            action = Intent.ACTION_MAIN
            addCategory(Intent.CATEGORY_LAUNCHER)
            flags = Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED
        }
        val mainPendingIntent = PendingIntent.getActivity(
            context, 0, mainIntent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        views.setOnClickPendingIntent(R.id.widget_root, mainPendingIntent)

        // Refresh button
        val refreshIntent = Intent(context, HSCWidgetProvider::class.java).apply {
            action = "com.hakan.hscborsa.WIDGET_REFRESH"
        }
        val refreshPendingIntent = PendingIntent.getBroadcast(
            context, 0, refreshIntent,
            PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
        )
        views.setOnClickPendingIntent(R.id.widget_refresh, refreshPendingIntent)

        appWidgetManager.updateAppWidget(appWidgetId, views)
    }

    companion object {
        private const val PREFS_NAME = "hsc_widget_prefs"
        private const val KEY_NET_TOTAL = "net_total"
        private const val KEY_CONNECTION_STATUS = "connection_status"
        private const val KEY_LAST_UPDATE = "last_update"
        private const val KEY_POSITIONS = "positions_json"

        @JvmStatic
        fun updateWidgetData(
            context: Context,
            netTotal: String,
            connectionStatus: String,
            positionsJson: String = "[]"
        ) {
            val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            prefs.edit().apply {
                putString(KEY_NET_TOTAL, netTotal)
                putString(KEY_CONNECTION_STATUS, connectionStatus)
                putLong(KEY_LAST_UPDATE, System.currentTimeMillis())
                putString(KEY_POSITIONS, positionsJson)
                apply()
            }

            // Trigger widget update
            val appWidgetManager = AppWidgetManager.getInstance(context)
            val componentName = ComponentName(context, HSCWidgetProvider::class.java)
            val ids = appWidgetManager.getAppWidgetIds(componentName)
            if (ids.isNotEmpty()) {
                HSCWidgetProvider().onUpdate(context, appWidgetManager, ids)
            }
        }

        @JvmStatic
        fun updateConnectionStatus(context: Context, status: String) {
            val prefs = context.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
            prefs.edit().putString(KEY_CONNECTION_STATUS, status).apply()

            val appWidgetManager = AppWidgetManager.getInstance(context)
            val componentName = ComponentName(context, HSCWidgetProvider::class.java)
            val ids = appWidgetManager.getAppWidgetIds(componentName)
            if (ids.isNotEmpty()) {
                HSCWidgetProvider().onUpdate(context, appWidgetManager, ids)
            }
        }
    }
}