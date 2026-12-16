package com.automa.automa_care

import android.Manifest
import android.app.AlarmManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import io.flutter.embedding.android.FlutterActivity
import io.flutter.embedding.engine.FlutterEngine
import io.flutter.plugin.common.MethodChannel

class MainActivity : FlutterActivity() {
    private var permissionResult: MethodChannel.Result? = null

    override fun configureFlutterEngine(flutterEngine: FlutterEngine) {
        super.configureFlutterEngine(flutterEngine)
        MethodChannel(flutterEngine.dartExecutor.binaryMessenger, "automa_care/local_notices")
            .setMethodCallHandler { call, result ->
                when (call.method) {
                    "permission" -> {
                        if (Build.VERSION.SDK_INT < 33 || checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED) {
                            result.success(true)
                        } else if (permissionResult != null) {
                            result.error("busy", "Permission request pending", null)
                        } else {
                            permissionResult = result
                            requestPermissions(arrayOf(Manifest.permission.POST_NOTIFICATIONS), 4201)
                        }
                    }
                    "schedule" -> {
                        val id = call.argument<String>("id")
                        val at = call.argument<Number>("at")?.toLong()
                        if (!validId(id) || at == null || at <= System.currentTimeMillis() ||
                            at > System.currentTimeMillis() + 86400000L ||
                            (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)) {
                            result.error("invalid", "Permission and a valid future time required", null)
                        } else {
                            try {
                                val key = id!!
                                val alarm = getSystemService(Context.ALARM_SERVICE) as AlarmManager
                                alarm.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, noticeIntent(this, key))
                                val prefs = noticePrefs(this)
                                prefs.edit().putStringSet("ids", (prefs.getStringSet("ids", emptySet())!!.toSet() + key)).commit()
                                result.success(true)
                            } catch (_: Exception) { result.error("schedule", "Scheduling unavailable", null) }
                        }
                    }
                    "cancel" -> {
                        val id = call.argument<String>("id")
                        if (!validId(id)) result.error("invalid", "Invalid identifier", null)
                        else { cancelNotice(this, id!!); result.success(true) }
                    }
                    "clear" -> {
                        noticePrefs(this).getStringSet("ids", emptySet())!!.toSet().forEach { cancelNotice(this, it) }
                        result.success(true)
                    }
                    else -> result.notImplemented()
                }
            }
    }

    override fun onRequestPermissionsResult(requestCode: Int, permissions: Array<String>, grantResults: IntArray) {
        super.onRequestPermissionsResult(requestCode, permissions, grantResults)
        if (requestCode == 4201) {
            permissionResult?.success(grantResults.isNotEmpty() && grantResults[0] == PackageManager.PERMISSION_GRANTED)
            permissionResult = null
        }
    }
}

internal fun validId(id: String?) = id != null && Regex("^[a-f0-9-]{32,36}$").matches(id)
internal fun noticePrefs(context: Context) = context.getSharedPreferences("local_notice_ids", Context.MODE_PRIVATE)
internal fun noticeIntent(context: Context, id: String): PendingIntent {
    val intent = Intent(context, LocalNoticeReceiver::class.java).setData(Uri.parse("automa-notice://local/$id"))
    return PendingIntent.getBroadcast(context, 0, intent, PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE)
}
internal fun cancelNotice(context: Context, id: String) {
    val pending = noticeIntent(context, id)
    (context.getSystemService(Context.ALARM_SERVICE) as AlarmManager).cancel(pending)
    pending.cancel()
    val prefs = noticePrefs(context)
    prefs.edit().putStringSet("ids", prefs.getStringSet("ids", emptySet())!!.toSet() - id).commit()
    (context.getSystemService(Context.NOTIFICATION_SERVICE) as android.app.NotificationManager).cancel(id, 0)
}
