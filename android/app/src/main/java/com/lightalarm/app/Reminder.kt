package com.lightalarm.app

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject

data class Reminder(
    val id: Long,
    var text: String,
    var minutes: Int,
    var color: String,
    var enabled: Boolean,
    var nextTime: Long,
    var textColor: String = "auto"
)

object ReminderStore {
    private const val PREFS = "light_alarm"
    private const val KEY = "reminders"

    fun load(context: Context): MutableList<Reminder> {
        val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
        val raw = prefs.getString(KEY, null) ?: return mutableListOf(
            Reminder(
                id = 1L,
                text = "পানি খান",
                minutes = 30,
                color = "#0E7C5B",
                enabled = true,
                nextTime = System.currentTimeMillis() + 30L * 60 * 1000
            )
        )
        val list = mutableListOf<Reminder>()
        try {
            val arr = JSONArray(raw)
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                val minutes = o.optInt("minutes", 30)
                list.add(
                    Reminder(
                        id = o.optLong("id", System.currentTimeMillis() + i),
                        text = o.optString("text", "সময় হয়েছে"),
                        minutes = minutes,
                        color = o.optString("color", "#0E7C5B"),
                        enabled = o.optBoolean("enabled", true),
                        nextTime = o.optLong(
                            "nextTime",
                            System.currentTimeMillis() + minutes * 60L * 1000
                        ),
                        textColor = o.optString("textColor", "auto")
                    )
                )
            }
        } catch (_: Exception) {
        }
        return list
    }

    fun save(context: Context, list: List<Reminder>) {
        val arr = JSONArray()
        for (r in list) {
            val o = JSONObject()
            o.put("id", r.id)
            o.put("text", r.text)
            o.put("minutes", r.minutes)
            o.put("color", r.color)
            o.put("enabled", r.enabled)
            o.put("nextTime", r.nextTime)
            o.put("textColor", r.textColor)
            arr.put(o)
        }
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putString(KEY, arr.toString()).apply()
    }

    /** অ্যালার্মের লেখার রং — "auto" হলে ব্যাকগ্রাউন্ড দেখে নিজে বেছে নেয়। */
    fun textColorFor(reminder: Reminder): Int {
        val chosen = reminder.textColor.ifBlank { "auto" }
        if (chosen == "auto") return contrastTextColor(reminder.color)
        return try {
            android.graphics.Color.parseColor(chosen)
        } catch (_: Exception) {
            contrastTextColor(reminder.color)
        }
    }

    fun textColorName(value: String): String = when (value) {
        "auto" -> "অটো"
        "#FFFFFF" -> "সাদা"
        "#000000" -> "কালো"
        "#C9A227" -> "সোনালি"
        "#0E7C5B" -> "সবুজ"
        "#1565C0" -> "নীল"
        "#C62828" -> "লাল"
        else -> value
    }

    fun contrastTextColor(hex: String): Int {
        return try {
            val c = android.graphics.Color.parseColor(hex)
            val r = android.graphics.Color.red(c)
            val g = android.graphics.Color.green(c)
            val b = android.graphics.Color.blue(c)
            val lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
            if (lum < 0.6) android.graphics.Color.WHITE else android.graphics.Color.BLACK
        } catch (_: Exception) {
            android.graphics.Color.WHITE
        }
    }
}
