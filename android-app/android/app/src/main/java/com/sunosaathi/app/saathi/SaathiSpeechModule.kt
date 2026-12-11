package com.sunosaathi.app.saathi

import android.content.Intent
import android.os.Build
import android.os.Bundle
import android.os.Handler
import android.os.Looper
import android.speech.RecognitionListener
import android.speech.RecognizerIntent
import android.speech.SpeechRecognizer
import android.speech.tts.TextToSpeech
import android.speech.tts.UtteranceProgressListener
import androidx.core.content.ContextCompat
import com.facebook.react.bridge.Arguments
import com.facebook.react.bridge.Promise
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.bridge.ReactContextBaseJavaModule
import com.facebook.react.bridge.ReactMethod
import java.util.Locale

/**
 * On-device speech: Android TextToSpeech (offline assistant voice) and
 * SpeechRecognizer (voice input; works offline when the phone has the language
 * pack installed). Also starts/stops the visible hands-free foreground service.
 */
class SaathiSpeechModule(private val ctx: ReactApplicationContext) : ReactContextBaseJavaModule(ctx), TextToSpeech.OnInitListener {
  private val main = Handler(Looper.getMainLooper())
  private var tts: TextToSpeech? = null
  private var ttsReady = false
  private var recognizer: SpeechRecognizer? = null

  override fun getName() = "SaathiSpeech"

  init {
    SaathiEvents.attach(ctx)
    main.post { tts = TextToSpeech(ctx, this) }
  }

  override fun onInit(status: Int) {
    ttsReady = status == TextToSpeech.SUCCESS
    tts?.setOnUtteranceProgressListener(object : UtteranceProgressListener() {
      override fun onStart(utteranceId: String?) = emit("SaathiTtsEvent", "start")
      override fun onDone(utteranceId: String?) = emit("SaathiTtsEvent", "done")
      @Deprecated("Deprecated in Java")
      override fun onError(utteranceId: String?) = emit("SaathiTtsEvent", "error")
    })
  }

  private fun locale(lang: String): Locale = when (lang) {
    "ur", "roman_ur" -> Locale.forLanguageTag("ur-PK")
    "pa" -> Locale.forLanguageTag("pa-PK")
    else -> Locale.forLanguageTag("en-US")
  }

  // ------------------------------------------------------------------ TTS
  @ReactMethod
  fun speak(text: String, lang: String, rate: Double, pitch: Double, promise: Promise) {
    val t = tts
    if (t == null || !ttsReady) {
      promise.reject("tts_unavailable", "The phone's text-to-speech engine is not ready.")
      return
    }
    // Roman Urdu is written in Latin letters: an English voice reads it more naturally.
    var loc = if (lang == "roman_ur") Locale.forLanguageTag("en-IN") else locale(lang)
    var res = t.setLanguage(loc)
    if (res == TextToSpeech.LANG_MISSING_DATA || res == TextToSpeech.LANG_NOT_SUPPORTED) {
      loc = Locale.forLanguageTag("en-US")
      res = t.setLanguage(loc)
    }
    t.setSpeechRate(rate.toFloat().coerceIn(0.5f, 2.0f))
    t.setPitch(pitch.toFloat().coerceIn(0.5f, 2.0f))
    val r = t.speak(text, TextToSpeech.QUEUE_FLUSH, Bundle(), "saathi-${System.currentTimeMillis()}")
    if (r == TextToSpeech.SUCCESS) promise.resolve(loc.toLanguageTag()) else promise.reject("tts_failed", "Speech output failed.")
  }

  @ReactMethod
  fun stopSpeaking(promise: Promise) {
    tts?.stop()
    promise.resolve(true)
  }

  @ReactMethod
  fun isLanguageAvailable(lang: String, promise: Promise) {
    val t = tts
    if (t == null || !ttsReady) {
      promise.resolve(false)
      return
    }
    val r = t.isLanguageAvailable(locale(lang))
    promise.resolve(r >= TextToSpeech.LANG_AVAILABLE)
  }

  // ------------------------------------------------------------------ recognition
  @ReactMethod
  fun isRecognitionAvailable(promise: Promise) {
    promise.resolve(SpeechRecognizer.isRecognitionAvailable(ctx))
  }

  @ReactMethod
  fun startListening(lang: String, preferOffline: Boolean, promise: Promise) {
    main.post {
      try {
        if (!SpeechRecognizer.isRecognitionAvailable(ctx)) {
          promise.reject("stt_unavailable", "Speech recognition is not available on this phone. Install/enable Google speech services or type instead.")
          return@post
        }
        recognizer?.destroy()
        val rec = SpeechRecognizer.createSpeechRecognizer(ctx)
        rec.setRecognitionListener(listener)
        val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
          putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
          putExtra(RecognizerIntent.EXTRA_LANGUAGE, locale(lang).toLanguageTag())
          putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true)
          putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1)
          putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, preferOffline)
        }
        recognizer = rec
        rec.startListening(intent)
        promise.resolve(true)
      } catch (e: Exception) {
        promise.reject("stt_failed", "Could not start listening: ${e.message}", e)
      }
    }
  }

  @ReactMethod
  fun stopListening(promise: Promise) {
    main.post {
      recognizer?.stopListening()
      promise.resolve(true)
    }
  }

  @ReactMethod
  fun cancelListening(promise: Promise) {
    main.post {
      recognizer?.cancel()
      recognizer?.destroy()
      recognizer = null
      promise.resolve(true)
    }
  }

  private val listener = object : RecognitionListener {
    override fun onReadyForSpeech(params: Bundle?) = emit("SaathiSpeechEvent", mapOf("type" to "ready"))
    override fun onBeginningOfSpeech() = emit("SaathiSpeechEvent", mapOf("type" to "begin"))
    override fun onRmsChanged(rmsdB: Float) {
      val level = ((rmsdB + 2f) / 12f).coerceIn(0f, 1f)
      emit("SaathiSpeechEvent", mapOf("type" to "level", "value" to level.toString()))
    }
    override fun onBufferReceived(buffer: ByteArray?) {}
    override fun onEndOfSpeech() = emit("SaathiSpeechEvent", mapOf("type" to "end"))
    override fun onError(error: Int) {
      val msg = when (error) {
        SpeechRecognizer.ERROR_NO_MATCH, SpeechRecognizer.ERROR_SPEECH_TIMEOUT -> "no_speech"
        SpeechRecognizer.ERROR_NETWORK, SpeechRecognizer.ERROR_NETWORK_TIMEOUT -> "network"
        SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS -> "permission"
        SpeechRecognizer.ERROR_RECOGNIZER_BUSY -> "busy"
        SpeechRecognizer.ERROR_LANGUAGE_NOT_SUPPORTED, SpeechRecognizer.ERROR_LANGUAGE_UNAVAILABLE -> "language"
        else -> "error_$error"
      }
      emit("SaathiSpeechEvent", mapOf("type" to "error", "value" to msg))
    }
    override fun onResults(results: Bundle?) {
      val text = results?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull() ?: ""
      emit("SaathiSpeechEvent", mapOf("type" to "result", "value" to text))
    }
    override fun onPartialResults(partialResults: Bundle?) {
      val text = partialResults?.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION)?.firstOrNull() ?: ""
      if (text.isNotEmpty()) emit("SaathiSpeechEvent", mapOf("type" to "partial", "value" to text))
    }
    override fun onEvent(eventType: Int, params: Bundle?) {}
  }

  // ------------------------------------------------------------------ hands-free service
  @ReactMethod
  fun startHandsFreeService(promise: Promise) {
    try {
      val i = Intent(ctx, ListeningService::class.java)
      if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) ContextCompat.startForegroundService(ctx, i) else ctx.startService(i)
      promise.resolve(true)
    } catch (e: Exception) {
      promise.reject("service_failed", "Could not start hands-free mode: ${e.message}", e)
    }
  }

  @ReactMethod
  fun stopHandsFreeService(promise: Promise) {
    ctx.stopService(Intent(ctx, ListeningService::class.java))
    promise.resolve(true)
  }

  private fun emit(event: String, value: Any) {
    if (!ctx.hasActiveReactInstance()) return
    when (value) {
      is Map<*, *> -> {
        val m = Arguments.createMap()
        value.forEach { (k, v) -> m.putString(k.toString(), v?.toString()) }
        ctx.emitDeviceEvent(event, m)
      }
      else -> ctx.emitDeviceEvent(event, value.toString())
    }
  }

  override fun invalidate() {
    main.post {
      recognizer?.destroy()
      recognizer = null
      tts?.shutdown()
      tts = null
    }
    super.invalidate()
  }
}
