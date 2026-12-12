package com.studylens.app.source

import androidx.camera.view.PreviewView
import androidx.lifecycle.LifecycleOwner

/**
 * Ray-Ban Meta glasses, not wired in yet.
 *
 * To add them: accept the Meta Wearables Developer Terms (Adam or Mouad), add the mwdat
 * repository and a GitHub token to local.properties, add mwdat-core and mwdat-camera, then
 * fill in start/stop/grabJpeg here with the glasses' photo capture. Nothing else changes.
 */
class GlassesSource : FrameSource {
  override val label = "Glasses"
  override val available = false

  override fun start(owner: LifecycleOwner, preview: PreviewView) = Unit
  override fun stop() = Unit
  override suspend fun grabJpeg(maxSide: Int, quality: Int): ByteArray = error("Glasses aren't connected in this build")
}
