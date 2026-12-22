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

  /**
   * One JPEG of what the camera sees now, upright, at most [maxSide] px on its long side.
   * Live frames use [LIVE_SIDE]; the sharp photo asked for in live mode uses [PHOTO_SIDE].
   */
  suspend fun grabJpeg(maxSide: Int = MAX_SIDE, quality: Int = JPEG_QUALITY): ByteArray

  companion object {
    const val MAX_SIDE = 1600
    const val JPEG_QUALITY = 85
    const val LIVE_SIDE = 960
    const val LIVE_QUALITY = 70
    const val PHOTO_SIDE = 3000  // stays well under the server's 8 MB limit for `photo`
    const val PHOTO_QUALITY = 92
  }
}

enum class SourceKind { PHONE, GLASSES }
