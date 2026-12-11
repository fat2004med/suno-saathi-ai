package com.sunosaathi.app.saathi

import android.Manifest
import android.annotation.SuppressLint
import android.app.AlarmManager
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.provider.Settings
import androidx.core.app.NotificationCompat
import androidx.core.app.NotificationManagerCompat
import androidx.core.content.ContextCompat
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod
import com.sunosaathi.app.MainActivity
import com.sunosaathi.app.R
import org.json.JSONObject
import java.util.Calendar

/**
 * Local reminders that work without internet: AlarmManager + notification.
 * Scheduled reminders are persisted in SharedPreferences and re-scheduled after
 * a reboot (BootReceiver). Recurring reminders schedule their next occurrence
 * when they fire.
 */
object ReminderScheduler {
  private const val PREFS = "saathi_reminders"
  const val CHANNEL = "saathi_reminders"

  fun ensureChannel(ctx: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      val nm = ctx.getSystemService(Context.NOTIFICATION_SERVICE) as NotificationManager
      nm.createNotificationChannel(NotificationChannel(CHANNEL, "Reminders", NotificationManager.IMPORTANCE_HIGH))
    }
  }

  private fun pending(ctx: Context, id: String, json: String?): PendingIntent {
    val i = Intent(ctx, ReminderReceiver::class.java).setAction("com.sunosaathi.app.REMINDER.$id")
    if (json != null) i.putExtra("reminder", json)
    val flags = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    return PendingIntent.getBroadcast(ctx, id.hashCode(), i, flags)
  }

  fun canExact(ctx: Context): Boolean {
    val am = ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager
    return Build.VERSION.SDK_INT < Build.VERSION_CODES.S || am.canScheduleExactAlarms()
  }

  /** Returns true if scheduled as an exact alarm, false if inexact. */
  fun schedule(ctx: Context, r: JSONObject): Boolean {
    val id = r.getString("id")
    val at = r.getLong("triggerAt")
    val am = ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager
    val pi = pending(ctx, id, r.toString())
    val exact = canExact(ctx)
    if (exact) {
      am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi)
    } else {
      am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi)
    }
    ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().putString(id, r.toString()).apply()
    return exact
  }

  fun cancel(ctx: Context, id: String) {
    val am = ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager
    am.cancel(pending(ctx, id, null))
    ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().remove(id).apply()
  }

  fun all(ctx: Context): List<JSONObject> =
    ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).all.values.mapNotNull {
      try {
        JSONObject(it as String)
      } catch (_: Exception) {
        null
      }
    }

  fun remove(ctx: Context, id: String) {
    ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE).edit().remove(id).apply()
  }

  fun nextOccurrence(at: Long, recurrence: String): Long? {
    val c = Calendar.getInstance().apply { timeInMillis = at }
    when (recurrence) {
      "daily" -> c.add(Calendar.DAY_OF_YEAR, 1)
      "weekly" -> c.add(Calendar.WEEK_OF_YEAR, 1)
      "monthly" -> c.add(Calendar.MONTH, 1)
      else -> return null
    }
    // skip forward if the phone was off for a long time
    while (c.timeInMillis < System.currentTimeMillis()) {
      when (recurrence) {
        "daily" -> c.add(Calendar.DAY_OF_YEAR, 1)
        "weekly" -> c.add(Calendar.WEEK_OF_YEAR, 1)
        else -> c.add(Calendar.MONTH, 1)
      }
    }
    return c.timeInMillis
  }
}

class ReminderReceiver : BroadcastReceiver() {
  @SuppressLint("MissingPermission") // checked explicitly below
  override fun onReceive(ctx: Context, intent: Intent) {
    val json = intent.getStringExtra("reminder") ?: return
    val r = JSONObject(json)
    val id = r.getString("id")
    ReminderScheduler.ensureChannel(ctx)
    val open = PendingIntent.getActivity(
      ctx, id.hashCode(),
      Intent(ctx, MainActivity::class.java).putExtra("reminderId", id).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
      PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
    )
    val n = NotificationCompat.Builder(ctx, ReminderScheduler.CHANNEL)
      .setSmallIcon(R.mipmap.ic_launcher)
      .setContentTitle(r.optString("title", "Reminder"))
      .setContentText(r.optString("body", "Suno Saathi reminder"))
      .setPriority(NotificationCompat.PRIORITY_HIGH)
      .setCategory(NotificationCompat.CATEGORY_REMINDER)
      .setAutoCancel(true)
      .setContentIntent(open)
      .build()
    val granted = Build.VERSION.SDK_INT < 33 ||
      ContextCompat.checkSelfPermission(ctx, Manifest.permission.POST_NOTIFICATIONS) == PackageManager.PERMISSION_GRANTED
    if (granted) NotificationManagerCompat.from(ctx).notify(id.hashCode(), n)
    SaathiEvents.emit("SaathiReminderFired", id)
    val next = ReminderScheduler.nextOccurrence(r.getLong("triggerAt"), r.optString("recurrence", "none"))
    if (next != null) {
      r.put("triggerAt", next)
      ReminderScheduler.schedule(ctx, r)
    } else {
      ReminderScheduler.remove(ctx, id)
    }
  }
}

class BootReceiver : BroadcastReceiver() {
  override fun onReceive(ctx: Context, intent: Intent) {
    val action = intent.action ?: return
    if (action != Intent.ACTION_BOOT_COMPLETED && action != "android.intent.action.MY_PACKAGE_REPLACED" &&
      action != "android.app.action.SCHEDULE_EXACT_ALARM_PERMISSION_STATE_CHANGED") return
    val now = System.currentTimeMillis()
    for (r in ReminderScheduler.all(ctx)) {
      var at = r.optLong("triggerAt", 0)
      if (at < now) {
        val next = ReminderScheduler.nextOccurrence(at, r.optString("recurrence", "none"))
        if (next == null) {
          ReminderScheduler.remove(ctx, r.getString("id"))
          continue
        }
        at = next
        r.put("triggerAt", at)
      }
      ReminderScheduler.schedule(ctx, r)
    }
  }
}

class SaathiRemindersModule(private val ctx: ReactApplicationContext) : ReactContextBaseJavaModule(ctx) {
  override fun getName() = "SaathiReminders"

  init {
    SaathiEvents.attach(ctx)
  }

  @ReactMethod
  fun schedule(id: String, title: String, body: String, triggerAtMs: Double, recurrence: String, promise: Promise) {
    try {
      if (triggerAtMs < System.currentTimeMillis() - 60_000 && recurrence == "none") {
        promise.reject("in_past", "That time has already passed.")
        return
      }
      ReminderScheduler.ensureChannel(ctx)
      val r = JSONObject()
        .put("id", id).put("title", title).put("body", body)
        .put("triggerAt", triggerAtMs.toLong()).put("recurrence", recurrence)
      val exact = ReminderScheduler.schedule(ctx, r)
      val m = Arguments.createMap()
      m.putBoolean("scheduled", true)
      m.putBoolean("exact", exact)
      promise.resolve(m)
    } catch (e: Exception) {
      promise.reject("schedule_failed", "Could not schedule the reminder: ${e.message}", e)
    }
  }

  @ReactMethod
  fun cancel(id: String, promise: Promise) {
    ReminderScheduler.cancel(ctx, id)
    promise.resolve(true)
  }

  @ReactMethod
  fun listScheduled(promise: Promise) {
    val arr = Arguments.createArray()
    ReminderScheduler.all(ctx).forEach { arr.pushString(it.toString()) }
    promise.resolve(arr)
  }

  @ReactMethod
  fun canScheduleExact(promise: Promise) {
    promise.resolve(ReminderScheduler.canExact(ctx))
  }

  @ReactMethod
  fun notificationsEnabled(promise: Promise) {
    promise.resolve(NotificationManagerCompat.from(ctx).areNotificationsEnabled())
  }

  @ReactMethod
  fun openExactAlarmSettings(promise: Promise) {
    try {
      val i = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) {
        Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM, Uri.parse("package:${ctx.packageName}"))
      } else {
        Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.parse("package:${ctx.packageName}"))
      }
      i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
      ctx.startActivity(i)
      promise.resolve(true)
    } catch (e: Exception) {
      promise.reject("settings_failed", e.message, e)
    }
  }
}
