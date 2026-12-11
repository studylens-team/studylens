package com.studylens.app.audio

import android.content.Context
import android.media.MediaRecorder
import android.os.SystemClock
import java.io.File

/** Records the spoken question while the button is held: AAC in an .m4a file, as /ask expects. */
class PushToTalkRecorder(private val context: Context) {
  private var recorder: MediaRecorder? = null
  private var startedAt = 0L
  private val file = File(context.cacheDir, "question.m4a")

  val isRecording get() = recorder != null

  fun start() {
    if (recorder != null) return
    file.delete()
    recorder = MediaRecorder(context).apply {
      setAudioSource(MediaRecorder.AudioSource.MIC)
      setOutputFormat(MediaRecorder.OutputFormat.MPEG_4)
      setAudioEncoder(MediaRecorder.AudioEncoder.AAC)
      setAudioChannels(1)
      setAudioSamplingRate(44_100)
      setAudioEncodingBitRate(96_000)
      setOutputFile(file.absolutePath)
      prepare()
      start()
    }
    startedAt = SystemClock.elapsedRealtime()
  }

  /** The recording, or null when it was too short to hold a question. */
  fun stop(): ByteArray? {
    val r = recorder ?: return null
    recorder = null
    val heldMs = SystemClock.elapsedRealtime() - startedAt
    val ok = try {
      r.stop()
      true
    } catch (e: RuntimeException) {
      false // stop() throws when nothing was recorded yet
    } finally {
      r.release()
    }
    if (!ok || heldMs < MIN_HOLD_MS || !file.exists()) return null
    return file.readBytes()
  }

  fun release() {
    recorder?.release()
    recorder = null
  }

  companion object {
    const val MIN_HOLD_MS = 500L
  }
}
