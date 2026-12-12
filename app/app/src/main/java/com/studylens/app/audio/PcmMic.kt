package com.studylens.app.audio

import android.annotation.SuppressLint
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder

/**
 * DRAFT. Open microphone for live mode: PCM 16-bit, 24 kHz, mono, in 100 ms chunks.
 * The RECORD_AUDIO permission is asked by MainActivity before the app starts.
 */
class PcmMic(private val onChunk: (ByteArray) -> Unit) {
  private var record: AudioRecord? = null
  private var thread: Thread? = null
  @Volatile private var running = false

  val isRunning: Boolean get() = running

  @SuppressLint("MissingPermission")
  fun start() {
    if (running) return
    val chunk = SAMPLE_RATE * 2 / 10  // 100 ms of 16-bit mono
    val min = AudioRecord.getMinBufferSize(SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT)
    val rec = AudioRecord(
      MediaRecorder.AudioSource.VOICE_COMMUNICATION,  // echo cancellation, so the tutor's voice isn't heard as the student
      SAMPLE_RATE, AudioFormat.CHANNEL_IN_MONO, AudioFormat.ENCODING_PCM_16BIT, maxOf(min, chunk * 4),
    )
    record = rec
    running = true
    rec.startRecording()
    thread = Thread {
      val buf = ByteArray(chunk)
      while (running) {
        val n = rec.read(buf, 0, buf.size)
        if (n > 0) onChunk(buf.copyOf(n))
      }
    }.apply { start() }
  }

  fun stop() {
    running = false
    thread?.join(500)
    thread = null
    record?.run { runCatching { stop() }; release() }
    record = null
  }

  companion object { const val SAMPLE_RATE = 24000 }
}
