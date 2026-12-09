package com.lightalarm.app

import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent?) {
        if (intent?.action == Intent.ACTION_BOOT_COMPLETED) {
            val list = ReminderStore.load(context)
            if (list.any { it.enabled }) {
                val serviceIntent = Intent(context, ReminderService::class.java)
                try {
                    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
                        context.startForegroundService(serviceIntent)
                    } else {
                        context.startService(serviceIntent)
                    }
                } catch (_: Exception) {
                    // ব্যাকগ্রাউন্ড থেকে চালু করতে না পারলে চুপচাপ ছেড়ে দাও —
                    // অ্যাপ খুললেই সার্ভিস চালু হবে
                }
            }
        }
    }
}
