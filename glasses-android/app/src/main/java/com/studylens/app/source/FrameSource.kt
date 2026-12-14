package com.studylens.app.source

import androidx.camera.view.PreviewView
import androidx.lifecycle.LifecycleOwner

/**
 * Where the photo of the student's page comes from. The phone camera now; the Ray-Ban Meta
 * glasses later, behind the same interface, so the rest of the app doesn't change.
 */
interface FrameSource {
  val label: String
  /** False when this source can't be used on this build (the glasses, until mwdat is added). */
  val available: Boolean

  fun start(owner: LifecycleOwner, preview: PreviewView)
  fun stop()

  /** One JPEG of what the camera sees now, upright, at most [MAX_SIDE] px on its long side. */
  suspend fun grabJpeg(): ByteArray

  companion object {
    const val MAX_SIDE = 1600
    const val JPEG_QUALITY = 85
  }
}

enum class SourceKind { PHONE, GLASSES }
