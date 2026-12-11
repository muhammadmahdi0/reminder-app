package com.lightalarm.app

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.Service
import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.graphics.Color
import android.graphics.PixelFormat
import android.media.AudioManager
import android.media.ToneGenerator
import android.os.Build
import android.os.Handler
import android.os.IBinder
import android.os.Looper
import android.provider.Settings
import android.view.Gravity
import android.view.View
import android.view.WindowManager
import android.widget.FrameLayout
import android.widget.TextView

class ReminderService : Service() {

    companion object {
        const val ACTION_START = "START"
        const val ACTION_STOP = "STOP"
        const val ACTION_SHOW_NOW = "SHOW_NOW"
        const val EXTRA_TEXT = "text"
        const val EXTRA_COLOR = "color"
        const val EXTRA_TEXT_COLOR = "textColor"
        private const val CHANNEL_ID = "light_alarm_channel"
    }

    private val handler = Handler(Looper.getMainLooper())
    private var windowManager: WindowManager? = null
    private var overlayView: View? = null
    private val overlayQueue = ArrayDeque<Triple<String, String, Int>>()
    private var running = false

    private val tick = object : Runnable {
        override fun run() {
            if (!running) return
            checkDue()
            handler.postDelayed(this, 1000)
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        windowManager = getSystemService(Context.WINDOW_SERVICE) as WindowManager
        createChannel()
        val notification = Notification.Builder(this, CHANNEL_ID)
            .setContentTitle("Light Alarm চলছে")
            .setContentText(getString(R.string.service_running))
            .setSmallIcon(android.R.drawable.ic_lock_idle_alarm)
            .build()
        // টাইপ স্পষ্ট করে দেওয়া — Android 14-এ টাইপ না মিললে সার্ভিস
        // চালুর সময়েই ক্র্যাশ (MissingForegroundServiceTypeException) হতো
        try {
            if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
                startForeground(
                    1, notification,
                    ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE
                )
            } else {
                startForeground(1, notification)
            }
        } catch (_: Exception) {
            // startForeground ব্যর্থ হলেও সার্ভিস যাতে না মরে
            try {
                startForeground(1, notification)
            } catch (_: Exception) {
            }
        }
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        when (intent?.action) {
            ACTION_STOP -> {
                running = false
                handler.removeCallbacks(tick)
                dismissOverlay()
                stopForeground(STOP_FOREGROUND_REMOVE)
                stopSelf()
                return START_NOT_STICKY
            }
            ACTION_SHOW_NOW -> {
                val text = intent.getStringExtra(EXTRA_TEXT) ?: "সময় হয়েছে"
                val color = intent.getStringExtra(EXTRA_COLOR) ?: "#0E7C5B"
                val tc = intent.getStringExtra(EXTRA_TEXT_COLOR)
                val textColor = if (tc.isNullOrBlank() || tc == "auto") {
                    ReminderStore.contrastTextColor(color)
                } else {
                    try { Color.parseColor(tc) }
                    catch (_: Exception) { ReminderStore.contrastTextColor(color) }
                }
                showOverlay(text, color, textColor)
                return START_STICKY
            }
            else -> {
                if (!running) {
                    running = true
                    handler.post(tick)
                }
                return START_STICKY
            }
        }
    }

    override fun onDestroy() {
        running = false
        handler.removeCallbacks(tick)
        dismissOverlay()
        super.onDestroy()
    }

    private fun createChannel() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            val channel = NotificationChannel(
                CHANNEL_ID,
                "Light Alarm",
                NotificationManager.IMPORTANCE_LOW
            )
            val manager = getSystemService(NotificationManager::class.java)
            manager?.createNotificationChannel(channel)
        }
    }

    private fun checkDue() {
        val now = System.currentTimeMillis()
        val list = ReminderStore.load(this)
        var changed = false
        for (r in list) {
            if (r.enabled && now >= r.nextTime) {
                showOverlay(r.text, r.color, ReminderStore.textColorFor(r))
                HistoryStore.log(this, r.text, r.minutes)
                r.nextTime = now + r.minutes * 60L * 1000
                changed = true
            }
        }
        if (changed) ReminderStore.save(this, list)
    }

    // মৃদু বিপ — ভলিউম কম (ToneGenerator-এ 25/100), 880 Hz-এর মতো ছোট বিপ x 2
    private fun playSoftBeep() {
        if (!getSharedPreferences("light_alarm", MODE_PRIVATE)
                .getBoolean("sound_on", true)
        ) return
        Thread {
            try {
                val tone = ToneGenerator(AudioManager.STREAM_ALARM, 25)
                repeat(2) {
                    tone.startTone(ToneGenerator.TONE_PROP_BEEP, 180)
                    Thread.sleep(300)
                }
                tone.release()
            } catch (_: Exception) {
            }
        }.start()
    }

    fun showOverlay(text: String, colorHex: String, textColor: Int? = null) {
        if (overlayView != null) {
            overlayQueue.addLast(
                Triple(text, colorHex, textColor ?: ReminderStore.contrastTextColor(colorHex))
            )
            return
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M &&
            !Settings.canDrawOverlays(this)
        ) {
            return
        }
        playSoftBeep()
        val wm = windowManager ?: return
        val bgColor = try {
            Color.parseColor(colorHex)
        } catch (_: Exception) {
            Color.parseColor("#0E7C5B")
        }

        val root = FrameLayout(this)
        val bg = View(this)
        bg.setBackgroundColor(bgColor)
        bg.alpha = 0.5f // ৫০% ট্রান্সপারেন্ট
        root.addView(
            bg,
            FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT
            )
        )
        val label = TextView(this)
        label.text = text
        label.setTextColor(textColor ?: ReminderStore.contrastTextColor(colorHex))
        label.textSize = 48f
        label.setTypeface(null, android.graphics.Typeface.BOLD)
        label.gravity = Gravity.CENTER
        label.setPadding(48, 48, 48, 48)
        root.addView(
            label,
            FrameLayout.LayoutParams(
                FrameLayout.LayoutParams.MATCH_PARENT,
                FrameLayout.LayoutParams.MATCH_PARENT,
                Gravity.CENTER
            )
        )
        // যেকোনো টাচেই চলে যাবে
        root.setOnTouchListener { _, _ ->
            dismissOverlay()
            true
        }
        root.setOnClickListener { dismissOverlay() }

        val type = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY
        } else {
            @Suppress("DEPRECATION")
            WindowManager.LayoutParams.TYPE_SYSTEM_ALERT
        }
        val params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.MATCH_PARENT,
            WindowManager.LayoutParams.MATCH_PARENT,
            type,
            WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN,
            PixelFormat.TRANSLUCENT
        )
        try {
            wm.addView(root, params)
            overlayView = root
        } catch (_: Exception) {
        }
    }

    private fun dismissOverlay() {
        val view = overlayView ?: return
        overlayView = null
        try {
            windowManager?.removeView(view)
        } catch (_: Exception) {
        }
        val next = overlayQueue.removeFirstOrNull()
        if (next != null) showOverlay(next.first, next.second, next.third)
    }
}
