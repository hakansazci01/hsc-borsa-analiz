package com.hakan.hscborsa

import android.app.Activity
import android.appwidget.AppWidgetManager
import android.content.Intent
import android.content.SharedPreferences
import android.os.Bundle
import android.widget.Button
import android.widget.EditText
import android.widget.RadioGroup
import androidx.appcompat.app.AppCompatActivity
import com.example.hsc_borsa_analiz.R
import com.hakan.hscborsa.HSCWidgetProvider

class WidgetConfigureActivity : AppCompatActivity() {

    private val PREFS_NAME = "hsc_widget_prefs"
    private val KEY_HOST = "widget_host"
    private val KEY_PORT = "widget_port"
    private val KEY_AUTO_REFRESH = "widget_auto_refresh"

    private var appWidgetId = AppWidgetManager.INVALID_APPWIDGET_ID
    private lateinit var hostEditText: EditText
    private lateinit var portEditText: EditText
    private lateinit var autoRefreshRadioGroup: RadioGroup

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.widget_configure)

        // Get widget ID from intent
        val widgetIntent = intent
        val extras = widgetIntent.extras
        if (extras != null) {
            appWidgetId = extras.getInt(AppWidgetManager.EXTRA_APPWIDGET_ID, AppWidgetManager.INVALID_APPWIDGET_ID)
        }

        // If invalid widget ID, finish
        if (appWidgetId == AppWidgetManager.INVALID_APPWIDGET_ID) {
            finish()
            return
        }

        hostEditText = findViewById(R.id.widget_config_host)
        portEditText = findViewById(R.id.widget_config_port)
        autoRefreshRadioGroup = findViewById(R.id.widget_config_auto_refresh)

        val saveButton = findViewById<Button>(R.id.widget_config_save)
        saveButton.setOnClickListener { saveConfiguration() }

        loadSavedConfig()
    }

    private fun loadSavedConfig() {
        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        hostEditText.setText(prefs.getString(KEY_HOST, ""))
        portEditText.setText(prefs.getString(KEY_PORT, "8010"))
        val autoRefresh = prefs.getBoolean(KEY_AUTO_REFRESH, true)
        autoRefreshRadioGroup.check(if (autoRefresh) R.id.widget_config_auto_yes else R.id.widget_config_auto_no)
    }

    private fun saveConfiguration() {
        val host = hostEditText.text.toString().trim()
        val port = portEditText.text.toString().trim()
        val autoRefresh = autoRefreshRadioGroup.checkedRadioButtonId == R.id.widget_config_auto_yes

        if (host.isEmpty()) {
            hostEditText.error = "PC IP adresi gerekli"
            return
        }

        if (port.isEmpty() || port.toIntOrNull() == null || port.toInt() !in 1..65535) {
            portEditText.error = "Geçerli port (1-65535) girin"
            return
        }

        val prefs = getSharedPreferences(PREFS_NAME, MODE_PRIVATE)
        prefs.edit().apply {
            putString(KEY_HOST, host)
            putString(KEY_PORT, port)
            putBoolean(KEY_AUTO_REFRESH, autoRefresh)
            apply()
        }

        // Update widget data
        HSCWidgetProvider.updateWidgetData(
            this,
            netTotal = "₺0.00",
            connectionStatus = "CONFIGURED",
            positionsJson = "[]"
        )

        // Return result
        val resultValue = Intent().apply {
            putExtra(AppWidgetManager.EXTRA_APPWIDGET_ID, appWidgetId)
        }
        setResult(Activity.RESULT_OK, resultValue)
        finish()
    }
}