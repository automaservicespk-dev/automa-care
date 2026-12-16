package com.automa.automa_care

import android.Manifest
import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.app.PendingIntent
import android.content.pm.PackageManager
import android.os.Build

class LocalNoticeReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val id = intent.data?.lastPathSegment ?: return
        if (!validId(id) || !noticePrefs(context).getStringSet("ids", emptySet())!!.contains(id)) return
        val manager = context.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
        if (Build.VERSION.SDK_INT >= 33 && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            cancelNotice(context, id)
            return
        }
        val builder = if (Build.VERSION.SDK_INT >= 26) {
            manager.createNotificationChannel(NotificationChannel("local_reminders", "Local reminders", NotificationManager.IMPORTANCE_DEFAULT))
            Notification.Builder(context, "local_reminders")
        } else {
            @Suppress("DEPRECATION")
            Notification.Builder(context)
        }
        val launch = context.packageManager.getLaunchIntentForPackage(context.packageName)
        if (launch != null) builder.setContentIntent(PendingIntent.getActivity(context, 0, launch,
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE))
        val notification = builder.setSmallIcon(android.R.drawable.ic_dialog_info)
            .setContentTitle("Automa Care")
            .setContentText("A local reminder is due. Open the app to review it.")
            .setAutoCancel(true).build()
        try { manager.notify(id, 0, notification) } catch (_: SecurityException) { return }
        // Keep the opaque ID so that revocation can also remove the displayed notice.
    }
}
