package com.sunosaathi.app.saathi

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.IBinder
import androidx.core.app.NotificationCompat
import com.sunosaathi.app.MainActivity
import com.sunosaathi.app.R

/**
 * Visible foreground service used while hands-free (wake phrase) mode is on.
 * Android requires a persistent notification for microphone use outside the
 * visible screen. The notification always offers a "Stop listening" action.
 * Audio is processed on the phone; nothing is uploaded in the background.
 */
class ListeningService : Service() {
  companion object {
    const val CHANNEL = "saathi_listening"
    const val ACTION_STOP = "com.sunosaathi.app.STOP_LISTENING"
    const val NOTIFICATION_ID = 4101
  }

  override fun onBind(intent: Intent?): IBinder? = null

  override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
    if (intent?.action == ACTION_STOP) {
      stopSelf()
      return START_NOT_STICKY
    }
    val nm = getSystemService(NOTIFICATION_SERVICE) as NotificationManager
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
      nm.createNotificationChannel(NotificationChannel(CHANNEL, "Hands-free listening", NotificationManager.IMPORTANCE_LOW))
    }
    val flagsPi = PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE
    val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), flagsPi)
    val stop = PendingIntent.getService(this, 1, Intent(this, ListeningService::class.java).setAction(ACTION_STOP), flagsPi)
    val n: Notification = NotificationCompat.Builder(this, CHANNEL)
      .setSmallIcon(R.mipmap.ic_launcher)
      .setContentTitle("Suno Saathi is listening")
      .setContentText("Say \"Suno Saathi\". Tap Stop to turn the microphone off.")
      .setOngoing(true)
      .setContentIntent(open)
      .addAction(0, "Stop listening", stop)
      .build()
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
      startForeground(NOTIFICATION_ID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MICROPHONE)
    } else {
      startForeground(NOTIFICATION_ID, n)
    }
    return START_NOT_STICKY
  }

  override fun onDestroy() {
    SaathiEvents.emit("SaathiHandsFreeStopped", "stopped")
    super.onDestroy()
  }
}
