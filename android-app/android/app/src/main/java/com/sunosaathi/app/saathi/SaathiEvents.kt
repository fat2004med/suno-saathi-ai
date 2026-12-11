package com.sunosaathi.app.saathi

import com.facebook.react.bridge.ReactApplicationContext
import java.lang.ref.WeakReference

/** Lets services and receivers notify JavaScript when the app is running. */
object SaathiEvents {
  @Volatile private var ref: WeakReference<ReactApplicationContext>? = null

  fun attach(ctx: ReactApplicationContext) {
    ref = WeakReference(ctx)
  }

  fun emit(event: String, value: String) {
    val ctx = ref?.get() ?: return
    if (ctx.hasActiveReactInstance()) ctx.emitDeviceEvent(event, value)
  }
}
