package com.lightalarm.app

import android.Manifest
import android.content.Intent
import android.content.pm.PackageManager
import android.graphics.Color
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.os.PowerManager
import android.provider.Settings
import android.view.LayoutInflater
import android.view.View
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import androidx.appcompat.app.AlertDialog
import androidx.appcompat.app.AppCompatActivity
import androidx.core.app.ActivityCompat
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import java.io.File
import java.net.HttpURLConnection
import java.net.URL
import org.json.JSONObject
import com.google.android.material.button.MaterialButton
import com.google.android.material.bottomnavigation.BottomNavigationView
import com.google.android.material.switchmaterial.SwitchMaterial
import android.content.res.ColorStateList
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

// AppCompatActivity-ই Material কম্পোনেন্টের (MaterialButton, TextInputLayout,
// BottomNavigationView, SwitchMaterial) আসল হোস্ট — সাধারণ Activity-তে
// কিছু ফোনে বোতাম চাপলেই ক্র্যাশ করত।
class MainActivity : AppCompatActivity() {

    private val presetColors = listOf(
        "#0E7C5B", "#1565C0", "#C62828", "#EF6C00",
        "#6A1B9A", "#00838F", "#AD1457", "#333333"
    )
    private var selectedColor = "#0E7C5B"
    private var selectedTextColor = "auto"

    // লেখার রং — "auto" মানে ব্যাকগ্রাউন্ড দেখে নিজে বেছে নেবে
    private val textColorOptions = listOf(
        "auto", "#FFFFFF", "#000000", "#C9A227",
        "#0E7C5B", "#1565C0", "#C62828",
    )

    private lateinit var etText: EditText
    private lateinit var etMinutes: EditText
    private lateinit var colorRow: LinearLayout
    private lateinit var listContainer: LinearLayout
    private lateinit var historyContainer: LinearLayout
    private lateinit var tvStatus: TextView
    private lateinit var bottomNav: BottomNavigationView
    private val pages = mutableMapOf<String, View>()
    private var navProgrammatic = false

    private fun isAutoUpdateOn(): Boolean =
        getSharedPreferences("light_alarm", MODE_PRIVATE)
            .getBoolean("auto_update", true)

    private fun setAutoUpdateOn(on: Boolean) {
        getSharedPreferences("light_alarm", MODE_PRIVATE)
            .edit().putBoolean("auto_update", on).apply()
    }

    private fun isSoundOn(): Boolean =
        getSharedPreferences("light_alarm", MODE_PRIVATE)
            .getBoolean("sound_on", true)

    private fun setSoundOn(on: Boolean) {
        getSharedPreferences("light_alarm", MODE_PRIVATE)
            .edit().putBoolean("sound_on", on).apply()
    }

    private val handler = Handler(Looper.getMainLooper())
    private val statusTick = object : Runnable {
        override fun run() {
            refreshStatus()
            handler.postDelayed(this, 1000)
        }
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContentView(R.layout.activity_main)

        etText = findViewById(R.id.etText)
        etMinutes = findViewById(R.id.etMinutes)
        colorRow = findViewById(R.id.colorRow)
        listContainer = findViewById(R.id.listContainer)
        historyContainer = findViewById(R.id.historyContainer)
        tvStatus = findViewById(R.id.tvStatus)
        bottomNav = findViewById(R.id.bottomNav)

        // পেইজ: হোম / অ্যালার্ম / নতুন / ইতিহাস / সেটিংস — একবারে একটা
        pages["home"] = findViewById(R.id.pageHome)
        pages["alarms"] = findViewById(R.id.pageAlarms)
        pages["add"] = findViewById(R.id.pageAdd)
        pages["history"] = findViewById(R.id.pageHistory)
        pages["settings"] = findViewById(R.id.pageSettings)
        bottomNav.setOnItemSelectedListener { item ->
            if (navProgrammatic) return@setOnItemSelectedListener true
            when (item.itemId) {
                R.id.nav_home -> showPage("home")
                R.id.nav_alarms -> showPage("alarms")
                R.id.nav_add -> showPage("add")
                R.id.nav_history -> showPage("history")
                R.id.nav_settings -> showPage("settings")
                else -> false
            }
        }
        findViewById<Button>(R.id.btnGoAdd).setOnClickListener { showPage("add") }
        findViewById<Button>(R.id.btnGoAlarms).setOnClickListener { showPage("alarms") }
        findViewById<Button>(R.id.btnClearHistory).setOnClickListener {
            HistoryStore.clear(this)
            refreshHistory()
        }
        val switchAutoUpdate = findViewById<SwitchMaterial>(R.id.switchAutoUpdate)
        switchAutoUpdate.isChecked = isAutoUpdateOn()
        switchAutoUpdate.setOnCheckedChangeListener { _, isChecked ->
            setAutoUpdateOn(isChecked)
            if (isChecked) maybeAutoCheckUpdates()
        }
        val switchSound = findViewById<SwitchMaterial>(R.id.switchSound)
        switchSound.isChecked = isSoundOn()
        switchSound.setOnCheckedChangeListener { _, isChecked ->
            setSoundOn(isChecked)
        }
        findViewById<Button>(R.id.btnCheckUpdate).setOnClickListener {
            checkForUpdates(manual = true)
        }

        buildColorRow()
        buildTextColorRow()

        findViewById<Button>(R.id.btnOverlayPerm).setOnClickListener {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M &&
                !Settings.canDrawOverlays(this)
            ) {
                val intent = Intent(
                    Settings.ACTION_MANAGE_OVERLAY_PERMISSION,
                    Uri.parse("package:$packageName")
                )
                startActivity(intent)
            } else {
                Toast.makeText(this, "ওভারলে অনুমতি দেওয়া আছে", Toast.LENGTH_SHORT).show()
            }
        }

        findViewById<Button>(R.id.btnBattery).setOnClickListener {
            val pm = getSystemService(POWER_SERVICE) as PowerManager
            if (!pm.isIgnoringBatteryOptimizations(packageName)) {
                val intent = Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS)
                intent.data = Uri.parse("package:$packageName")
                try {
                    startActivity(intent)
                } catch (_: Exception) {
                    Toast.makeText(this, "সেটিংস থেকে ব্যাটারি অপটিমাইজেশন বন্ধ করুন", Toast.LENGTH_LONG).show()
                }
            } else {
                Toast.makeText(this, "ব্যাটারি অপটিমাইজেশন থেকে বাদ দেওয়া আছে", Toast.LENGTH_SHORT).show()
            }
        }

        findViewById<Button>(R.id.btnAdd).setOnClickListener { addAlarm() }
        findViewById<Button>(R.id.btnPreview).setOnClickListener {
            val text = etText.text.toString().trim().ifEmpty { "প্রিভিউ" }
            showNow(text, selectedColor, selectedTextColor)
        }
        findViewById<Button>(R.id.btnStartAll).setOnClickListener { startAll() }
        findViewById<Button>(R.id.btnStopAll).setOnClickListener { stopAll() }

        if (Build.VERSION.SDK_INT >= 33) {
            if (ContextCompat.checkSelfPermission(this, Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED
            ) {
                ActivityCompat.requestPermissions(
                    this, arrayOf(Manifest.permission.POST_NOTIFICATIONS), 1
                )
            }
        }

        showPage("home")
        refreshList()
        refreshHistory()
        handler.post(statusTick)
        handler.postDelayed({ maybeAutoCheckUpdates() }, 5000)
        fetchRemoteConfig()
    }

    override fun onResume() {
        super.onResume()
        refreshList()
        refreshHistory()
    }

    private fun showPage(key: String): Boolean {
        for ((k, v) in pages) {
            v.visibility = if (k == key) View.VISIBLE else View.GONE
        }
        val itemId = when (key) {
            "home" -> R.id.nav_home
            "alarms" -> R.id.nav_alarms
            "add" -> R.id.nav_add
            "history" -> R.id.nav_history
            else -> R.id.nav_settings
        }
        if (bottomNav.selectedItemId != itemId) {
            navProgrammatic = true
            bottomNav.selectedItemId = itemId
            navProgrammatic = false
        }
        if (key == "alarms") refreshList()
        if (key == "history") refreshHistory()
        return true
    }

    // সার্ভিস চালু করতে না পারলে অ্যাপ ক্র্যাশ করবে না — টোস্ট দেখাবে
    private fun startServiceSafe(intent: Intent) {
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                startForegroundService(intent)
            } else {
                startService(intent)
            }
        } catch (_: Exception) {
            try {
                startService(intent)
            } catch (_: Exception) {
                Toast.makeText(this, "সার্ভিস চালু করা যায়নি — অ্যাপটি আবার খুলুন", Toast.LENGTH_LONG).show()
            }
        }
    }

    private fun refreshHistory() {
        historyContainer.removeAllViews()
        val list = HistoryStore.load(this)
        if (list.isEmpty()) {
            val tv = TextView(this)
            tv.text = "এখনো কোনো অ্যালার্ম বাজেনি।"
            tv.setTextColor(android.graphics.Color.GRAY)
            tv.textSize = 14f
            historyContainer.addView(tv)
            return
        }
        for (h in list.takeLast(50).reversed()) {
            val tv = TextView(this)
            tv.text = "${h.time}  —  ${h.text}  (${h.minutes} মিনিট)"
            tv.textSize = 14f
            tv.setPadding(0, 12, 0, 12)
            historyContainer.addView(tv)
        }
    }

    override fun onDestroy() {
        handler.removeCallbacks(statusTick)
        super.onDestroy()
    }

    private fun buildTextColorRow() {
        val row = findViewById<LinearLayout>(R.id.textColorRow)
        row.removeAllViews()
        for (hex in textColorOptions) {
            val btn = Button(this).apply {
                layoutParams = LinearLayout.LayoutParams(96, 96).apply {
                    setMargins(8, 0, 8, 0)
                }
                if (hex == "auto") {
                    text = "অটো"
                    setTextColor(getColor(R.color.text))
                    setBackgroundColor(getColor(R.color.card2))
                } else {
                    text = "অ"
                    setTextColor(
                        try { ReminderStore.contrastTextColor(hex) }
                        catch (_: Exception) { Color.WHITE }
                    )
                    setBackgroundColor(Color.parseColor(hex))
                }
                setOnClickListener {
                    selectedTextColor = hex
                    markSelectedTextColor()
                }
            }
            row.addView(btn)
        }
        markSelectedTextColor()
    }

    private fun markSelectedTextColor() {
        val row = findViewById<LinearLayout>(R.id.textColorRow)
        for (i in 0 until row.childCount) {
            val btn = row.getChildAt(i) as? Button ?: continue
            val hex = textColorOptions.getOrNull(i) ?: continue
            val selected = hex == selectedTextColor
            btn.alpha = if (selected) 1.0f else 0.45f
            btn.text = if (hex == "auto") "অটো" else if (selected) "✓" else "অ"
        }
    }

    private fun buildColorRow() {
        colorRow.removeAllViews()
        for (hex in presetColors) {
            val btn = MaterialButton(this)
            val params = LinearLayout.LayoutParams(0, 110, 1f)
            params.marginEnd = 8
            btn.layoutParams = params
            btn.backgroundTintList = ColorStateList.valueOf(Color.parseColor(hex))
            btn.cornerRadius = 28
            btn.strokeWidth = if (hex == selectedColor) 6 else 0
            btn.strokeColor = ColorStateList.valueOf(Color.BLACK)
            btn.text = ""
            btn.setOnClickListener {
                selectedColor = hex
                buildColorRow()
        buildTextColorRow()
            }
            colorRow.addView(btn)
        }
    }

    private fun addAlarm() {
        val text = etText.text.toString().trim()
        if (text.isEmpty()) {
            Toast.makeText(this, getString(R.string.enter_text), Toast.LENGTH_SHORT).show()
            return
        }
        val minutes = etMinutes.text.toString().toIntOrNull()?.coerceIn(1, 1440) ?: 30
        val list = ReminderStore.load(this)
        list.add(
            Reminder(
                id = System.currentTimeMillis(),
                text = text,
                minutes = minutes,
                color = selectedColor,
                enabled = true,
                nextTime = System.currentTimeMillis() + minutes * 60L * 1000,
                textColor = selectedTextColor
            )
        )
        ReminderStore.save(this, list)
        etText.setText("")
        refreshList()
        startServiceIfNeeded()
        showPage("alarms")
    }

    private fun refreshList() {
        listContainer.removeAllViews()
        val list = ReminderStore.load(this)
        val inflater = LayoutInflater.from(this)
        val timeFormat = SimpleDateFormat("HH:mm", Locale.getDefault())
        for (reminder in list) {
            val row = inflater.inflate(R.layout.item_reminder, listContainer, false)
            row.findViewById<View>(R.id.colorDot)
                .setBackgroundColor(Color.parseColor(reminder.color))
            row.findViewById<TextView>(R.id.tvText).text = reminder.text
            val info = if (reminder.enabled) {
                "প্রতি ${reminder.minutes} মিনিট • পরের বার ${timeFormat.format(Date(reminder.nextTime))} • লেখা: ${ReminderStore.textColorName(reminder.textColor)} • ✅ চালু"
            } else {
                "প্রতি ${reminder.minutes} মিনিট • লেখা: ${ReminderStore.textColorName(reminder.textColor)} • ⏸ বন্ধ"
            }
            row.findViewById<TextView>(R.id.tvInfo).text = info
            val switch = row.findViewById<SwitchMaterial>(R.id.switchToggle)
            switch.isChecked = reminder.enabled
            switch.setOnCheckedChangeListener { _, isChecked ->
                reminder.enabled = isChecked
                if (isChecked) {
                    reminder.nextTime = System.currentTimeMillis() + reminder.minutes * 60L * 1000
                }
                ReminderStore.save(this@MainActivity, list)
                refreshList()
                startServiceIfNeeded()
            }
            row.findViewById<Button>(R.id.btnShowNow).setOnClickListener {
                showNow(reminder.text, reminder.color, reminder.textColor)
            }
            row.findViewById<Button>(R.id.btnDelete).setOnClickListener {
                list.remove(reminder)
                ReminderStore.save(this@MainActivity, list)
                refreshList()
            }
            listContainer.addView(row)
        }
    }

    private fun refreshStatus() {
        val list = ReminderStore.load(this).filter { it.enabled }
        if (list.isEmpty()) {
            tvStatus.text = "সব অ্যালার্ম বন্ধ আছে।"
            return
        }
        val next = list.minByOrNull { it.nextTime } ?: return
        val diff = maxOf(0, next.nextTime - System.currentTimeMillis())
        val mins = diff / 60000
        val secs = (diff % 60000) / 1000
        tvStatus.text = "পরের অ্যালার্ম: “${next.text}” — ${mins} মিনিট ${secs} সেকেন্ড পর"
    }

    private fun startServiceIfNeeded() {
        val list = ReminderStore.load(this)
        if (list.any { it.enabled }) {
            startServiceSafe(Intent(this, ReminderService::class.java))
        }
    }

    private fun startAll() {
        val list = ReminderStore.load(this)
        for (r in list) {
            r.enabled = true
            r.nextTime = System.currentTimeMillis() + r.minutes * 60L * 1000
        }
        ReminderStore.save(this, list)
        refreshList()
        startServiceIfNeeded()
    }

    private fun stopAll() {
        val list = ReminderStore.load(this)
        for (r in list) r.enabled = false
        ReminderStore.save(this, list)
        refreshList()
        val intent = Intent(this, ReminderService::class.java)
        intent.action = ReminderService.ACTION_STOP
        startServiceSafe(intent)
    }

    // --- অটো-আপডেট: আর GitHub-এ গিয়ে ইনস্টল করতে হবে না ---
    // অ্যাপ নিজেই নতুন APK ডাউনলোড করে ইনস্টল প্রম্পট খুলে দেয় — এক ট্যাপে
    // "ইনস্টল" চাপলেই আপডেট হয়ে যাবে, অ্যালার্ম মুছবে না। (Android নিজে
    // সাইডলোড করা অ্যাপ চুপচাপ আপডেট করতে দেয় না, তাই একটা ট্যাপ লাগবেই —
    // Play Store-এর অ্যাপ হলে সেটাও লাগত না। একই সাইনিং কি থাকলে পুরনো
    // ভার্সনের উপরে বসে; কি বদলে গেলে আনইনস্টল করে আবার ইনস্টল করতে হয়।)
    private fun currentVersion(): String {
        return try {
            packageManager.getPackageInfo(packageName, 0).versionName ?: "0"
        } catch (_: Exception) {
            "0"
        }
    }

    private fun versionTuple(v: String): List<Int> =
        v.trim().removePrefix("v").split(".")
            .mapNotNull { it.toIntOrNull() }

    // List-এ <= চলে না (Kotlin-এ List Comparable নয়) — v1.5.1-এ এখানেই
    // Build APK ফেইল করেছিল। সংখ্যা ধরে ধরে তুলনা করো।
    private fun isNewerVersion(latest: String, current: String): Boolean {
        val a = versionTuple(latest)
        val b = versionTuple(current)
        val n = maxOf(a.size, b.size)
        for (i in 0 until n) {
            val x = a.getOrElse(i) { 0 }
            val y = b.getOrElse(i) { 0 }
            if (x != y) return x > y
        }
        return false
    }

    private fun maybeAutoCheckUpdates() {
        if (isAutoUpdateOn()) checkForUpdates(manual = false)
    }

    // --- রিমোট কনফিগ: ওয়েবসাইটের মতো ডাটা আপডেট ---
    // রিপোর remote-config.json ফাইলটাই "সার্ভার" — ওটা বদলালেই পরের বার
    // অ্যাপ খুললে নতুন ঘোষণা/সেটিংস চলে আসবে, কোনো ইনস্টল লাগবে না।
    // ইন্টারনেট না থাকলে আগের সেভ করা কপি (cache) ব্যবহার হবে।
    private fun fetchRemoteConfig() {
        Thread {
            try {
                val conn = URL(
                    "https://raw.githubusercontent.com/muhammadmahdi0/reminder-app/main/remote-config.json"
                ).openConnection() as HttpURLConnection
                conn.setRequestProperty("User-Agent", "LightAlarm")
                conn.connectTimeout = 8000
                conn.readTimeout = 8000
                val raw = conn.inputStream.bufferedReader().readText()
                val json = JSONObject(raw)
                getSharedPreferences("light_alarm", MODE_PRIVATE)
                    .edit().putString("remote_config_json", raw).apply()
                runOnUiThread { applyRemoteConfig(json) }
            } catch (_: Exception) {
                // অফলাইন: সেভ করা কপি থাকলে সেটাই দেখাও
                try {
                    val raw = getSharedPreferences("light_alarm", MODE_PRIVATE)
                        .getString("remote_config_json", null) ?: return@Thread
                    val json = JSONObject(raw)
                    runOnUiThread { applyRemoteConfig(json) }
                } catch (_: Exception) {
                }
            }
        }.start()
    }

    private fun applyRemoteConfig(json: JSONObject) {
        val announcement = json.optString("announcement", "")
        val announcementId = json.optString("announcement_id", "")
        val prefs = getSharedPreferences("light_alarm", MODE_PRIVATE)
        val dismissed = prefs.getString("dismissed_announcement", "")
        val card = findViewById<View>(R.id.announcementCard)
        if (announcement.isBlank() || announcementId.isBlank() ||
            announcementId == dismissed
        ) {
            card.visibility = View.GONE
            return
        }
        findViewById<TextView>(R.id.tvAnnouncement).text = announcement
        card.visibility = View.VISIBLE
        findViewById<Button>(R.id.btnDismissAnnouncement).setOnClickListener {
            prefs.edit().putString("dismissed_announcement", announcementId).apply()
            card.visibility = View.GONE
        }
    }

    private fun checkForUpdates(manual: Boolean) {
        Thread {
            try {
                val conn = URL(
                    "https://api.github.com/repos/muhammadmahdi0/reminder-app/releases/latest"
                ).openConnection() as HttpURLConnection
                conn.setRequestProperty("User-Agent", "LightAlarm")
                conn.connectTimeout = 10000
                conn.readTimeout = 10000
                val json = JSONObject(conn.inputStream.bufferedReader().readText())
                val latest = json.optString("tag_name", "").removePrefix("v")
                var apkUrl: String? = null
                val assets = json.optJSONArray("assets")
                if (assets != null) {
                    for (i in 0 until assets.length()) {
                        val a = assets.getJSONObject(i)
                        if (a.optString("name") == "LightAlarm.apk") {
                            apkUrl = a.optString("browser_download_url")
                            break
                        }
                    }
                }
                val current = currentVersion()
                if (latest.isEmpty() || apkUrl.isNullOrEmpty() ||
                    !isNewerVersion(latest, current)
                ) {
                    if (manual) {
                        runOnUiThread {
                            Toast.makeText(
                                this, "সর্বশেষ ভার্সনই আছে (v$current)",
                                Toast.LENGTH_SHORT
                            ).show()
                        }
                    }
                    return@Thread
                }
                runOnUiThread { askUpdate(latest, apkUrl) }
            } catch (_: Exception) {
                if (manual) {
                    runOnUiThread {
                        Toast.makeText(
                            this, "আপডেট চেক করা যায়নি — ইন্টারনেট দেখুন",
                            Toast.LENGTH_LONG
                        ).show()
                    }
                }
            }
        }.start()
    }

    private fun askUpdate(latest: String, apkUrl: String) {
        AlertDialog.Builder(this)
            .setTitle("আপডেট এসেছে")
            .setMessage(
                "নতুন ভার্সন v$latest এসেছে (এখন v${currentVersion()})।\n" +
                    "ডাউনলোড করে ইনস্টল করবেন? ইনস্টল করতে হবে না বলতে " +
                    "GitHub-এ যেতে হবে না — এক ট্যাপে ইনস্টল হবে।"
            )
            .setPositiveButton("ডাউনলোড ও ইনস্টল") { _, _ ->
                downloadAndInstall(apkUrl)
            }
            .setNegativeButton("পরে", null)
            .show()
    }

    private fun downloadAndInstall(apkUrl: String) {
        Toast.makeText(this, "APK ডাউনলোড করা হচ্ছে…", Toast.LENGTH_SHORT).show()
        Thread {
            try {
                val conn = URL(apkUrl).openConnection() as HttpURLConnection
                conn.setRequestProperty("User-Agent", "LightAlarm")
                conn.connectTimeout = 15000
                conn.readTimeout = 120000
                val file = File(cacheDir, "LightAlarm.apk")
                conn.inputStream.use { input ->
                    file.outputStream().use { output ->
                        input.copyTo(output)
                    }
                }
                runOnUiThread { installApk(file) }
            } catch (_: Exception) {
                runOnUiThread {
                    Toast.makeText(
                        this, "APK ডাউনলোড করা যায়নি", Toast.LENGTH_LONG
                    ).show()
                }
            }
        }.start()
    }

    private fun installApk(file: File) {
        try {
            val uri = FileProvider.getUriForFile(
                this, "$packageName.fileprovider", file
            )
            val intent = Intent(Intent.ACTION_VIEW).apply {
                setDataAndType(uri, "application/vnd.android.package-archive")
                addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION)
                addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            }
            startActivity(intent)
        } catch (_: Exception) {
            Toast.makeText(
                this, "ইনস্টল খোলা যায়নি — Releases পেইজ থেকে ডাউনলোড করুন",
                Toast.LENGTH_LONG
            ).show()
        }
    }

    private fun showNow(text: String, color: String, textColor: String = "auto") {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M &&
            !Settings.canDrawOverlays(this)
        ) {
            Toast.makeText(this, getString(R.string.need_overlay_perm), Toast.LENGTH_LONG).show()
            return
        }
        val intent = Intent(this, ReminderService::class.java)
        intent.action = ReminderService.ACTION_SHOW_NOW
        intent.putExtra(ReminderService.EXTRA_TEXT, text)
        intent.putExtra(ReminderService.EXTRA_COLOR, color)
        intent.putExtra(ReminderService.EXTRA_TEXT_COLOR, textColor)
        startServiceSafe(intent)
    }
}
