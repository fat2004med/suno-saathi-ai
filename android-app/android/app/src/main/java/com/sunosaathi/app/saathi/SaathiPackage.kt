package com.sunosaathi.app.saathi

import com.facebook.react.BaseReactPackage
import com.facebook.react.bridge.NativeModule
import com.facebook.react.bridge.ReactApplicationContext
import com.facebook.react.module.model.ReactModuleInfo
import com.facebook.react.module.model.ReactModuleInfoProvider

/**
 * Registers the app's own Kotlin native modules (added in MainApplication.kt).
 * They are classic @ReactMethod modules served through React Native's
 * new-architecture interop layer (isTurboModule = false).
 */
class SaathiPackage : BaseReactPackage() {
  override fun getModule(name: String, reactContext: ReactApplicationContext): NativeModule? =
    when (name) {
      "SaathiAudio" -> SaathiAudioModule(reactContext)
      "SaathiSpeech" -> SaathiSpeechModule(reactContext)
      "SaathiReminders" -> SaathiRemindersModule(reactContext)
      else -> null
    }

  override fun getReactModuleInfoProvider(): ReactModuleInfoProvider = ReactModuleInfoProvider {
    mapOf(
      "SaathiAudio" to info("SaathiAudio", SaathiAudioModule::class.java.name),
      "SaathiSpeech" to info("SaathiSpeech", SaathiSpeechModule::class.java.name),
      "SaathiReminders" to info("SaathiReminders", SaathiRemindersModule::class.java.name),
    )
  }

  private fun info(name: String, cls: String) = ReactModuleInfo(name, cls, false, false, false, false)
}
