package com.sunosaathi.app.saathi

import android.media.AudioAttributes
import android.media.MediaPlayer
import android.media.MediaRecorder
import android.os.Build
import android.os.SystemClock
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod
import java.io.File
import java.io.FileOutputStream
import java.net.HttpURLConnection
import java.net.URL
import java.util.concurrent.Executors

/**
 * Microphone recording (AAC/M4A), audio playback (local files or signed HTTPS/HTTP
 * links) and private file downloads for offline playback of original recordings.
 * Recording only happens while the user is on a recording screen; nothing is
 * recorded in the background by this module.
 */
class SaathiAudioModule(private val ctx: ReactApplicationContext) : ReactContextBaseJavaModule(ctx) {
  private var recorder: MediaRecorder? = null
  private var recordFile: File? = null
  private var recordStartedAt = 0L
  private var player: MediaPlayer? = null
  private val io = Executors.newSingleThreadExecutor()

  override fun getName() = "SaathiAudio"

  private fun recordingsDir(): File = File(ctx.filesDir, "recordings").apply { mkdirs() }

  private fun memoriesDir(): File = File(ctx.filesDir, "memories").apply { mkdirs() }

  private fun safeName(name: String): String = name.replace(Regex("[^A-Za-z0-9._-]"), "_").take(80)

  // ------------------------------------------------------------------ recording
  @ReactMethod
  fun startRecording(fileName: String, promise: Promise) {
    try {
      stopRecorderQuietly()
      val file = File(recordingsDir(), safeName(fileName.ifBlank { "rec_${System.currentTimeMillis()}.m4a" }))
      @Suppress("DEPRECATION")
      val r = if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.S) MediaRecorder(ctx) else MediaRecorder()
      r.setAudioSource(MediaRecorder.AudioSource.MIC)
      r.setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
      r.setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
      r.setAudioChannels(1)
      r.setAudioSamplingRate(44100)
      r.setAudioEncodingBitRate(128000)
      r.setOutputFile(file.absolutePath)
      r.prepare()
      r.start()
      recorder = r
      recordFile = file
      recordStartedAt = SystemClock.elapsedRealtime()
      promise.resolve(file.absolutePath)
    } catch (e: SecurityException) {
      promise.reject("mic_permission", "Microphone permission is required.", e)
    } catch (e: Exception) {
      stopRecorderQuietly()
      promise.reject("record_failed", "Could not start recording: ${e.message}", e)
    }
  }

  @ReactMethod
  fun getAmplitude(promise: Promise) {
    val r = recorder
    if (r == null) {
      promise.resolve(0.0)
      return
    }
    try {
      promise.resolve((r.maxAmplitude / 32767.0).coerceIn(0.0, 1.0))
    } catch (e: Exception) {
      promise.resolve(0.0)
    }
  }

  @ReactMethod
  fun stopRecording(promise: Promise) {
    val r = recorder
    val f = recordFile
    if (r == null || f == null) {
      promise.reject("not_recording", "No recording in progress.")
      return
    }
    val duration = SystemClock.elapsedRealtime() - recordStartedAt
    try {
      r.stop()
    } catch (e: RuntimeException) {
      // stop() throws if nothing was captured (e.g. stopped immediately)
      r.release()
      recorder = null
      f.delete()
      promise.reject("empty_recording", "The recording was too short. Please try again.", e)
      return
    }
    r.release()
    recorder = null
    val map = Arguments.createMap()
    map.putString("path", f.absolutePath)
    map.putString("uri", "file://${f.absolutePath}")
    map.putDouble("durationMs", duration.toDouble())
    map.putDouble("sizeBytes", f.length().toDouble())
    promise.resolve(map)
  }

  @ReactMethod
  fun cancelRecording(promise: Promise) {
    stopRecorderQuietly()
    recordFile?.delete()
    recordFile = null
    promise.resolve(true)
  }

  private fun stopRecorderQuietly() {
    try {
      recorder?.stop()
    } catch (_: Exception) {
    }
    try {
      recorder?.release()
    } catch (_: Exception) {
    }
    recorder = null
  }

  // ------------------------------------------------------------------ playback
  @ReactMethod
  fun play(source: String, promise: Promise) {
    try {
      stopPlayerQuietly()
      val mp = MediaPlayer()
      mp.setAudioAttributes(
        AudioAttributes.Builder()
          .setUsage(AudioAttributes.USAGE_MEDIA)
          .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
          .build()
      )
      val path = if (source.startsWith("file://")) source.removePrefix("file://") else source
      mp.setDataSource(path)
      mp.setOnCompletionListener {
        emit("SaathiPlaybackEnded", "completed")
        stopPlayerQuietly()
      }
      mp.setOnErrorListener { _, what, extra ->
        emit("SaathiPlaybackEnded", "error:$what:$extra")
        stopPlayerQuietly()
        true
      }
      mp.setOnPreparedListener {
        it.start()
        val m = Arguments.createMap()
        m.putDouble("durationMs", it.duration.toDouble())
        promise.resolve(m)
      }
      player = mp
      mp.prepareAsync()
    } catch (e: Exception) {
      stopPlayerQuietly()
      promise.reject("play_failed", "Could not play audio: ${e.message}", e)
    }
  }

  @ReactMethod
  fun stopPlayback(promise: Promise) {
    val wasPlaying = player != null
    stopPlayerQuietly()
    if (wasPlaying) emit("SaathiPlaybackEnded", "stopped")
    promise.resolve(true)
  }

  @ReactMethod
  fun getPlaybackPosition(promise: Promise) {
    val m = Arguments.createMap()
    val p = player
    try {
      m.putDouble("positionMs", (p?.currentPosition ?: 0).toDouble())
      m.putDouble("durationMs", (p?.duration ?: 0).toDouble())
      m.putBoolean("playing", p?.isPlaying ?: false)
    } catch (_: Exception) {
      m.putBoolean("playing", false)
    }
    promise.resolve(m)
  }

  private fun stopPlayerQuietly() {
    try {
      player?.stop()
    } catch (_: Exception) {
    }
    try {
      player?.release()
    } catch (_: Exception) {
    }
    player = null
  }

  // ------------------------------------------------------------------ files
  /** Downloads a private signed link into app-private storage for offline playback. */
  @ReactMethod
  fun downloadFile(url: String, fileName: String, promise: Promise) {
    io.execute {
      var conn: HttpURLConnection? = null
      try {
        val dest = File(memoriesDir(), safeName(fileName))
        val tmp = File(dest.absolutePath + ".part")
        conn = (URL(url).openConnection() as HttpURLConnection).apply {
          connectTimeout = 15000
          readTimeout = 60000
        }
        if (conn.responseCode !in 200..299) {
          promise.reject("download_failed", "Server returned ${conn.responseCode}")
          return@execute
        }
        conn.inputStream.use { input -> FileOutputStream(tmp).use { input.copyTo(it) } }
        if (!tmp.renameTo(dest)) {
          tmp.copyTo(dest, overwrite = true)
          tmp.delete()
        }
        promise.resolve(dest.absolutePath)
      } catch (e: Exception) {
        promise.reject("download_failed", "Download failed: ${e.message}", e)
      } finally {
        conn?.disconnect()
      }
    }
  }

  @ReactMethod
  fun deleteFile(path: String, promise: Promise) {
    val f = File(path.removePrefix("file://"))
    // only allow deleting inside the app's private storage
    val ok = f.canonicalPath.startsWith(ctx.filesDir.canonicalPath) || f.canonicalPath.startsWith(ctx.cacheDir.canonicalPath)
    promise.resolve(ok && f.exists() && f.delete())
  }

  @ReactMethod
  fun fileExists(path: String, promise: Promise) {
    promise.resolve(File(path.removePrefix("file://")).exists())
  }

  @ReactMethod
  fun getStorageInfo(promise: Promise) {
    val m = Arguments.createMap()
    m.putDouble("freeBytes", ctx.filesDir.usableSpace.toDouble())
    m.putDouble("appBytes", (dirSize(ctx.filesDir) + dirSize(ctx.cacheDir)).toDouble())
    promise.resolve(m)
  }

  @ReactMethod
  fun clearTempRecordings(promise: Promise) {
    val cutoff = System.currentTimeMillis() - 24L * 3600 * 1000
    recordingsDir().listFiles()?.filter { it.lastModified() < cutoff }?.forEach { it.delete() }
    promise.resolve(true)
  }

  private fun dirSize(dir: File): Long = dir.walkTopDown().filter { it.isFile }.map { it.length() }.sum()

  private fun emit(event: String, value: String) {
    if (ctx.hasActiveReactInstance()) ctx.emitDeviceEvent(event, value)
  }

  override fun invalidate() {
    stopRecorderQuietly()
    stopPlayerQuietly()
    io.shutdown()
    super.invalidate()
  }
}
