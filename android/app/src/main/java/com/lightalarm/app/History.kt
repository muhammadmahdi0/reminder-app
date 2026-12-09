package com.lightalarm.app

import android.content.Context
import org.json.JSONArray
import org.json.JSONObject
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

data class HistoryEntry(val time: String, val text: String, val minutes: Int)

object HistoryStore {
    private const val PREFS = "light_alarm"
    private const val KEY = "history"

    fun load(context: Context): MutableList<HistoryEntry> {
        val raw = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .getString(KEY, null) ?: return mutableListOf()
        val list = mutableListOf<HistoryEntry>()
        try {
            val arr = JSONArray(raw)
            for (i in 0 until arr.length()) {
                val o = arr.getJSONObject(i)
                list.add(
                    HistoryEntry(
                        time = o.optString("time", ""),
                        text = o.optString("text", ""),
                        minutes = o.optInt("minutes", 0)
                    )
                )
            }
        } catch (_: Exception) {
        }
        return list
    }

    fun save(context: Context, list: List<HistoryEntry>) {
        val arr = JSONArray()
        for (h in list.takeLast(200)) {
            val o = JSONObject()
            o.put("time", h.time)
            o.put("text", h.text)
            o.put("minutes", h.minutes)
            arr.put(o)
        }
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().putString(KEY, arr.toString()).apply()
    }

    fun log(context: Context, text: String, minutes: Int) {
        val list = load(context)
        val time = SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.getDefault()).format(Date())
        list.add(HistoryEntry(time = time, text = text, minutes = minutes))
        save(context, list.takeLast(200))
    }

    fun clear(context: Context) {
        context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
            .edit().remove(KEY).apply()
    }
}
